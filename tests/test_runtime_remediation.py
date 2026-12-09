"""Regression coverage for native app discovery, scoped browsing and live desktop dispatch."""
import asyncio
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from core import app_catalog as apps
from core import filesystem as files
from core.errors import Denied
from core.live import UltronLive
from core.policy import Policy
from core.tool_dispatch import dispatch_tool

WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="Windows API")


@WINDOWS
def test_real_win32_callback_continues_after_hidden_and_last_error():
    import ctypes

    import pywintypes
    import win32con
    import win32gui
    import win32process

    handles = []
    seen = []
    try:
        for style in (win32con.WS_VISIBLE, 0, win32con.WS_VISIBLE):
            handles.append(win32gui.CreateWindowEx(win32con.WS_EX_TOOLWINDOW | win32con.WS_EX_NOACTIVATE,
                           "Static", "Ultron fixture", win32con.WS_POPUP | style, -100, -100, 5, 5, 0, 0, 0, None))
        def inspect(hwnd):
            seen.append(hwnd)
            ctypes.windll.kernel32.SetLastError(2)
            return False
        result = apps._window_pids(win32gui, win32process, False, inspect, pywintypes.error)
        assert os.getpid() in result
        assert handles[0] in seen and handles[2] in seen and handles[1] not in seen
    finally:
        for hwnd in handles:
            win32gui.DestroyWindow(hwnd)


@pytest.mark.parametrize("name,family,publisher", [
    ("WhatsApp", "5319275A.WhatsAppDesktop", "cv1g1gvanyjgm"),
    ("ChatGPT", "OpenAI.Codex", "2p2nqsd0c76g0"),
])
def test_dynamic_package_requires_matching_publisher(name, family, publisher):
    identifier = f"{family}_{publisher}!App"
    full = f"{family}_1.0.0.0_x64__{publisher}"
    assert apps._app(name, identifier, None, full).capabilities == ("launch",)
    assert not apps._app(name, identifier, None, full + "evil").capabilities


def test_dynamic_executable_is_ordinary_and_excludes_script_hosts(tmp_path, monkeypatch):
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    for name in ("cmd", "powershell", "pwsh", "wscript", "cscript", "mshta", "regedit", "rundll32", "uninstall"):
        exe = tmp_path / (name + ".exe")
        exe.touch()
        assert not apps._app("Utility", "utility", str(exe)).capabilities
    brave = tmp_path / "brave.exe"
    brave.touch()
    row = apps._app("Brave", "Brave", str(brave))
    assert apps.resolve_app([row], "brave browser") == row
    assert not apps._app("Brave", "Brave", str(brave) + " --run").capabilities
    monkeypatch.setenv("SystemRoot", str(tmp_path))
    (tmp_path / "explorer.exe").touch()
    assert apps._app("File Explorer", "Microsoft.Windows.Explorer", "").capabilities


@WINDOWS
def test_windows_known_folder_matches_shell():
    from win32com.shell import shell, shellcon
    assert files.known_folder("documents") == Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PERSONAL, 0, 0)).resolve()


def test_root_enumeration_is_bounded_and_session_references_expire(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "known_folder", lambda location: tmp_path)
    for name in ("alpha", "beta"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "pyproject.toml").touch()
        (folder / "api_keys.json").touch()
    (tmp_path / ".ssh").mkdir()
    (tmp_path / ".env").touch()
    (tmp_path / "private.pem").touch()
    (tmp_path / "private.key").touch()
    host = files.HostFiles()
    rows = host.browse("find_projects", {}, lambda: None)
    assert {x["name"] for x in rows} == {"alpha", "beta"}
    assert host.project(rows[0]["reference"]).parent == tmp_path
    assert len(host.browse("search_files", {"query": "*"}, lambda: None)) == 4
    for sub in ("../", "C:/Windows", ".ssh", r"\\server\share", "a:stream", "alpha/../beta"):
        with pytest.raises(Denied):
            host.browse("list_directory", {"subpath": sub}, lambda: None)
    host.clear()
    with pytest.raises(Denied):
        host.project(rows[0]["reference"])


def test_inner_link_never_escapes_authorized_root(tmp_path):
    root = tmp_path / "Documents"
    root.mkdir()
    outside = tmp_path / "unapproved"
    outside.mkdir()
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except OSError:
        if sys.platform != "win32":
            raise
        import _winapi
        _winapi.CreateJunction(str(outside), str(root / "link"))
    with pytest.raises(Denied):
        files._within(root, "link")


@pytest.mark.anyio
async def test_production_dispatch_checks_exact_file_preview_digest_and_cancellation(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "known_folder", lambda location: tmp_path)
    target = tmp_path / "readme.txt"
    target.write_text("safe fixture")
    hud, session = object(), object()
    policy = Policy(hud=hud)
    async def call(name, args, review):
        return (await dispatch_tool(SimpleNamespace(name=name, args=args, id=name), policy=policy,
                                    workspace=None, review=review, session=lambda: session)).response
    rows = await call("search_files", {"query": "readme"}, AsyncMock())
    args = {"reference": rows["result"][0]["reference"]}
    cancelled = await call(files.READ, args, AsyncMock(return_value=False))
    assert "Cancelled by user" in cancelled["result"]
    async def approve(preview, request):
        assert "SHA-256" in preview and "safe fixture" in preview
        return policy.confirm_from_hud(request, hud)
    result = await call(files.READ, args, approve)
    assert result["result"] == {"untrusted_document": "safe fixture"}
    async def mutate(preview, request):
        target.write_text("different text")
        return await approve(preview, request)
    assert (await call(files.READ, args, mutate))["code"] == "denied"
    target.write_text("password = confidential")
    assert (await call(files.READ, args, approve))["code"] == "denied"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_long_approval_does_not_block_interruption_or_session_close():
    entered, cancelled = asyncio.Event(), asyncio.Event()
    async def review(*_):
        entered.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
    live = UltronLive(MagicMock(review=review))
    call = SimpleNamespace(id="first", name="web_search", args={"query": "fixture"})
    async def receive():
        yield SimpleNamespace(server_content=None, data=None, tool_call=SimpleNamespace(function_calls=[call]))
        await entered.wait()
        content = SimpleNamespace(interrupted=True, output_transcription=None, input_transcription=None, turn_complete=False)
        yield SimpleNamespace(server_content=content, data=None, tool_call=None)
        yield SimpleNamespace(go_away=True)
    audio = MagicMock()
    live.session = SimpleNamespace(receive=receive)
    with pytest.raises(ConnectionError):
        await asyncio.wait_for(live._receive_desktop(live.session, audio), 2)
    audio.interrupt.assert_called_once()
    assert cancelled.is_set() and not live.policy._pending


@pytest.mark.anyio
async def test_failed_text_and_offline_hud_recover_state():
    ui = MagicMock(muted=True)
    live = UltronLive(ui)
    live._last_user_speech = 0
    live._on_text_command("fixture")
    assert live._last_user_speech > 0
    ui.set_state.assert_called_with("MUTED")
    live.session = SimpleNamespace(send_client_content=AsyncMock(side_effect=ConnectionError))
    ui.muted = False
    await live._send_bound_text(live.session, "fixture")
    ui.set_state.assert_called_with("LISTENING")


@pytest.mark.anyio
@pytest.mark.parametrize("name", ["Brave", "WhatsApp", "ChatGPT", "Antigravity IDE", "File Explorer", "Calculator"])
async def test_requested_launch_phrases_route_to_exact_tool(name):
    runtime = UltronLive(MagicMock())
    runtime.session = object()
    runtime._run_typed_command = AsyncMock()
    await runtime._send_bound_text(runtime.session, "Launch " + name)
    runtime._run_typed_command.assert_awaited_once_with(runtime.session, "open_app", {"app_name": name})


@pytest.mark.anyio
async def test_policy_rechecks_dynamic_launch_on_approval_and_audits_once(monkeypatch, caplog):
    from unittest.mock import patch

    from core import policy as policy_module
    row = apps.App("Brave", "Brave", capabilities=("launch",), target="fixture.exe")
    monkeypatch.setattr(apps, "discover_apps", lambda: (row,))
    ui = MagicMock()
    runtime = UltronLive(ui)
    runtime.session = object()
    runtime.policy.configure_low_risk(True, ui.authority)
    async def reject(preview, request):
        assert "fixture.exe" in preview and request.risk == 2
        return False
    ui.review = reject
    reply = await runtime._execute_tool(SimpleNamespace(id="first", name="open_app", args={"app_name": "Brave"}))
    assert reply.response["code"] == "denied"
    with patch.object(policy_module.LOG, "info") as audit:
        await runtime._execute_tool(SimpleNamespace(id="bad", name="read_draft", args={"name": "../bad"}))
    assert audit.call_count == 1


@WINDOWS
def test_desktop_discovery_contract(monkeypatch):
    from google.genai import types

    from core.workspace import Workspace

    monkeypatch.delenv("ULTRON_DISABLE_WORKFLOWS", raising=False)
    workspace = Workspace(":memory:")
    try:
        runtime = UltronLive(MagicMock(), workspace=workspace)
        declared = runtime._desktop_tools()
        tools = {item["name"]: item for item in declared}
        assert len(tools) == len(declared)
        for item in declared:
            assert types.FunctionDeclaration.model_validate(item).name == item["name"]
    finally:
        workspace.close()
    assert {"discover_apps", "list_directory", "search_files", "find_projects", "open_path",
            "open_in_ide", "read_authorized_file"} <= tools.keys()
    assert "Calculator or Notepad" not in tools["open_app"]["description"]
    prompt = Path("core/prompt.txt").read_text("utf8")
    assert all(name in prompt for name in ("discover_apps", "find_projects", "open_app", "read_authorized_file"))
    assert set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", prompt)) <= tools.keys()
    assert "enum" not in tools["open_app"]["parameters"]["properties"]["app_name"]


@WINDOWS
@pytest.mark.anyio
async def test_documents_utterance_through_live_stream(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "known_folder", lambda location: tmp_path)
    for name in ("first", "second"):
        (tmp_path / name / ".git").mkdir(parents=True)
    live = UltronLive(MagicMock())
    sent = asyncio.Event()
    utterance = "Can you open my project files in document folder?"
    call = SimpleNamespace(name="find_projects", args={"location": "documents"}, id="documents")
    async def receive():
        content = SimpleNamespace(input_transcription=SimpleNamespace(text=utterance),
                                  output_transcription=None, interrupted=False, turn_complete=True)
        yield SimpleNamespace(data=None, server_content=content, tool_call=SimpleNamespace(function_calls=[call]))
        await sent.wait()
        yield SimpleNamespace(go_away=True)

    async def send(function_responses):
        result = function_responses[0].response
        assert result["status"] == "ok"
        assert {row["name"] for row in result["result"]} == {"first", "second"}
        sent.set()

    live.session = SimpleNamespace(receive=receive, send_tool_response=send)
    with pytest.raises(ConnectionError):
        await asyncio.wait_for(live._receive_desktop(live.session, MagicMock(interrupted=False)), 3)
    assert sent.is_set()
    live.ui.review.assert_not_called()


@WINDOWS
@pytest.mark.anyio
async def test_window_metadata_requires_local_consent(monkeypatch):
    from core import window_observation as observation

    data = {"application": "fixture.exe", "title": "Visible example"}
    monkeypatch.setattr(observation, "active_window", lambda: data)
    live = UltronLive(MagicMock(review=AsyncMock(side_effect=[False, True])))
    live.session = object()
    call = SimpleNamespace(name="inspect_active_window", args={}, id="window")
    rejected = await live._execute_tool(call)
    assert rejected.response["status"] == "denied" and "Visible example" not in str(rejected.response)
    approved = await live._execute_tool(call)
    assert approved.response["untrusted_window"] == data


@WINDOWS
def test_blank_document_frame_reconstructs_only_checked_text(monkeypatch):
    import win32gui

    from core import window_observation as observation

    hwnd = win32gui.CreateWindowEx(0, "Static", "fixture", 0, 0, 0, 300, 200, 0, 0, 0, None)
    try:
        snapshot = SimpleNamespace(control=hwnd, text="Private fixture")
        verify = MagicMock()
        monkeypatch.setattr(observation, "verify", verify)
        monkeypatch.setattr(observation, "_message", lambda *_: None)
        image = observation.document_frame(snapshot)
        assert image.width == 1024 and image.getextrema()[0] == (0, 255)
        assert verify.call_count >= 3
    finally:
        win32gui.DestroyWindow(hwnd)


def test_stdlib_regressions_distinguish_same_named_functions(tmp_path):
    import json
    import subprocess

    from core.coding_tasks import _PYTEST_RUNNER

    suite = tmp_path / "tests"
    suite.mkdir()
    for module, result in (("a", "True"), ("b", "False")):
        (suite / f"test_{module}.py").write_text(f"def test_number(): assert {result}")
    outcome = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", _PYTEST_RUNNER], cwd=tmp_path,
                             capture_output=True, text=True, timeout=10)
    assert outcome.returncode == 1, outcome.stderr
    passed, failed = json.loads(outcome.stdout.split("ULTRON_TESTS ")[-1])
    assert len(passed) == len(failed) == 1 and passed != failed


@WINDOWS
@pytest.mark.anyio
async def test_two_native_review_requests_are_ordered():
    from ui import UltronUI

    events = []
    entered, release = asyncio.Event(), asyncio.Event()
    async def serial(preview, request):
        events.append(preview)
        if preview == "first":
            entered.set()
            await release.wait()
        return True
    ui = SimpleNamespace(_review_serial=serial)
    first = asyncio.create_task(UltronUI.review(ui, "first"))
    await entered.wait()
    second = asyncio.create_task(UltronUI.review(ui, "second"))
    await asyncio.sleep(0)
    assert events == ["first"]
    release.set()
    assert await asyncio.gather(first, second) == [True, True]
    assert events == ["first", "second"]


def test_proactive_silence_reflects_actual_last_user_activity(monkeypatch):
    from actions import proactive

    monkeypatch.setattr(proactive.time, "monotonic", lambda: 7200)
    engine = proactive.ProactiveEngine()
    engine.mark_triggered()
    assert "30+ minutes" in engine.build_prompt({}, 5400)
