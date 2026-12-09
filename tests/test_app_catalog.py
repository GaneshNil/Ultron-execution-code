from dataclasses import replace
from unittest.mock import Mock

import pytest

from core import app_catalog as cat

CALC = cat.App("Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", "Calculator",
               "calculator", "packaged app", ("launch",), package="Microsoft.WindowsCalculator_1_x64__8wekyb3d8bbwe")


@pytest.fixture
def windows(monkeypatch):
    monkeypatch.setattr(cat.sys, "platform", "win32")


def test_unknown_apps_are_discoverable_without_trusting_their_shortcuts():
    row = cat._app("Fixture Utility", r"C:\Users\fixture\Start Menu\utility.lnk", "cmd.exe")
    assert row.interface == "inventory"
    assert row.id.startswith("shell-") and "fixture" not in row.id
    assert cat._app("Invalid\nname", "fixture", "") is None
    assert cat._app("OK", None, "") is None
    assert cat._app("Calculator", CALC.id, "", CALC.package) == CALC
    assert cat._app("Calculator", CALC.id, "").capabilities == ()
    assert cat._app("Calculator", CALC.id, "", CALC.package + "other").capabilities == ()
    assert cat._app("Antigravity", "Google.AntigravityIDE", "cmd.exe").interface == "inventory"
    with pytest.raises(ValueError, match="no verified adapter"):
        cat.resolve_app([row], row.id)


def test_duplicate_ids_downgrade_and_disappearing_apps_do_not_survive_refresh(windows, monkeypatch):
    rows = [CALC, CALC]
    monkeypatch.setattr(cat, "_shell_apps", lambda: list(rows))
    monkeypatch.setattr(cat, "_cli_apps", lambda records: [])
    assert cat.discover_apps() == (CALC,)
    rows.append(replace(CALC, name="Different registration"))
    assert cat.discover_apps()[0].capabilities == ()
    rows.clear()
    assert cat.discover_apps() == ()


def test_unsupported_platform(monkeypatch):
    monkeypatch.setattr(cat.sys, "platform", "linux")
    assert cat.discover_apps() == ()
    with pytest.raises(ValueError, match="approved Windows launch"):
        cat.launch_app(CALC, lambda: None)


def test_choose_app_by_capability_and_exact_name():
    vscode = cat.App("Microsoft.VisualStudioCode", "Visual Studio Code", "coding_editor",
                     "registered executable", ("launch",))
    alt = replace(vscode, id="Google.AntigravityIDE", name="Antigravity IDE")
    rows = [CALC, vscode, alt]
    assert cat.route_app(rows, "calculator") == CALC
    assert cat.route_app(rows, "coding_editor", preferred="VS Code") == vscode
    assert cat.resolve_app(rows, " Calculator ") == CALC
    with pytest.raises(ValueError, match="Choose a capable"):
        cat.route_app(rows, "coding_editor")
    with pytest.raises(ValueError, match="task category"):
        cat.route_app(rows, "coding_editor", preferred="Calculator")
    with pytest.raises(ValueError, match="no verified adapter"):
        cat.resolve_app(rows, "VS Code", "delegate")
    with pytest.raises(ValueError, match="missing or ambiguous"):
        cat.resolve_app([CALC, replace(CALC, id="second")], "Calculator")
    assert cat.resolve_app(rows, "Calc") == CALC
    for bad in ("calc.exe --switch", r"C:\Windows\cmd.exe"):
        with pytest.raises(ValueError):
            cat.resolve_app(rows, bad)


def test_cli_discovery_handles_invalid_override_and_changed_path(tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    exe = first / "codex.exe"
    exe.touch()
    monkeypatch.delenv("ULTRON_CODEX_EXE", raising=False)
    monkeypatch.setattr(cat.os, "get_exec_path", lambda: [str(first), str(second)])
    assert [app.id for app in cat._cli_apps()] == ["cli.codex"]
    exe.rename(second / exe.name)
    assert len(cat._cli_apps()) == 1
    monkeypatch.setenv("ULTRON_CODEX_EXE", str(tmp_path / "missing.exe"))
    assert cat._cli_apps() == []
    monkeypatch.setenv("ULTRON_CODEX_EXE", str(second / exe.name))
    assert cat._cli_apps()[0].capabilities == ()
    (second / exe.name).unlink()
    assert cat._cli_apps() == []


def mock_launch(monkeypatch, rows, visibles):
    activate = Mock()
    monkeypatch.setattr(cat, "discover_apps", lambda: rows)
    monkeypatch.setattr(cat, "_visible_window", Mock(side_effect=visibles))
    monkeypatch.setattr(cat, "_activate", activate)
    return activate


def test_open_existing_window_is_idempotent(windows, monkeypatch):
    activate = mock_launch(monkeypatch, [CALC], [True])
    assert "already" in cat.launch_app(CALC, lambda: None)
    activate.assert_not_called()


@pytest.mark.parametrize("rows", [[], [replace(CALC, name="New name")],
                                  [replace(CALC, target="new.exe")], [replace(CALC, fingerprint=(7,))]])
def test_removed_changed_or_replaced_registration_never_launches(windows, monkeypatch, rows):
    activate = mock_launch(monkeypatch, rows, [])
    with pytest.raises(ValueError):
        cat.launch_app(CALC, lambda: None)
    activate.assert_not_called()


def test_revocation_before_handoff(windows, monkeypatch):
    activate = mock_launch(monkeypatch, [CALC], [False])
    with pytest.raises(PermissionError):
        cat.launch_app(CALC, Mock(side_effect=[None, PermissionError("stopped")]))
    activate.assert_not_called()


def test_verify_window_before_reporting_success(windows, monkeypatch):
    activate = mock_launch(monkeypatch, [CALC], [False, False, True])
    monkeypatch.setattr(cat.time, "sleep", Mock())
    assert "Verified" in cat.launch_app(CALC, lambda: None)
    activate.assert_called_once_with(CALC)


def test_unverified_handoff_stops_after_one_effect(windows, monkeypatch):
    activate = mock_launch(monkeypatch, [CALC], [False, False])
    monkeypatch.setattr(cat.time, "monotonic", Mock(side_effect=[10, 16]))
    with pytest.raises(cat.LaunchUnverified, match="Windows received the launch"):
        cat.launch_app(CALC, lambda: None)
    activate.assert_called_once()


def test_classic_adapter_ignores_path_override(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    valid = tmp_path / "Programs" / cat._CLASSIC["Google.AntigravityIDE"][1]
    valid.parent.mkdir(parents=True)
    valid.touch()
    row = cat._app("Antigravity", "Google.AntigravityIDE", str(valid))
    assert row.capabilities == ("launch",) and row.fingerprint
    assert cat._app("Antigravity", row.id, str(tmp_path / "shell.exe")).capabilities == ()
    valid.unlink()
    assert cat._app("Antigravity", row.id, str(valid)).capabilities == ()


def test_ignore_cloaked_splash_and_follow_packaged_host_window():
    gui, processes = Mock(), Mock()
    gui.EnumWindows.side_effect = lambda cb, child: [cb(hwnd, child) for hwnd in (1, 2, 3, 4)]
    gui.EnumChildWindows.side_effect = lambda hwnd, cb, child: cb(5, child)
    gui.IsWindowVisible.side_effect = lambda hwnd: hwnd != 2
    gui.GetClassName.side_effect = lambda hwnd: "ApplicationFrameWindow" if hwnd == 4 else "OrdinaryWindow"
    processes.GetWindowThreadProcessId.side_effect = lambda hwnd: (100, 1000 + hwnd)
    assert cat._window_pids(gui, processes, True, lambda hwnd: hwnd == 1, RuntimeError) == {1003, 1004, 1005}
    gui.EnumChildWindows.assert_called_once()
    assert cat._window_pids(gui, processes, False, lambda hwnd: hwnd == 1, RuntimeError) == {1003, 1004}


def test_no_activation_if_no_live_approval_callback(windows, monkeypatch):
    activate = mock_launch(monkeypatch, [CALC], [])
    with pytest.raises(ValueError, match="cancellation check"):
        cat.launch_app(CALC, None)
    activate.assert_not_called()


def test_classic_exact_launch_has_no_shortcut_arguments(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    exe = tmp_path / "Programs" / cat._CLASSIC["Microsoft.VisualStudioCode"][1]
    exe.parent.mkdir(parents=True)
    exe.touch()
    app = cat._app("VS Code", "Microsoft.VisualStudioCode", str(exe))
    popen = Mock()
    monkeypatch.setattr(cat.subprocess, "Popen", popen)
    cat._activate(app)
    assert popen.call_args.args == ([str(exe)],)
    assert "shell" not in popen.call_args.kwargs
    with pytest.raises(ValueError):
        cat._activate(replace(app, id="unknown.registered.shortcut"))
    exe.write_bytes(b"fixture replacement")
    with pytest.raises(ValueError):
        cat._activate(app)
    popen.assert_called_once()

