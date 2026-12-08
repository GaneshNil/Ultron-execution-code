"""Contracts for the Phase 2 module boundaries. All effects use synthetic data."""
import asyncio
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlsplit

import ULTRON_SETUP as setup
from core.audio import SessionAudio
from core.live import UltronLive
from core.live_provider import LIVE_MODEL, GeminiLiveProvider
from core.policy import Denied, Policy
from core.settings import DesktopSettings
from core.tool_declarations import declarations
from core.tool_dispatch import dispatch_tool
from core.tools import OPERATIONS, Operation
from core.windows_actions import WindowsDesktop
from core.workspace import Workspace


class RegistryTests(IsolatedAsyncioTestCase):
    async def test_example_static_tool_cannot_bypass_policy(self):
        def echo(workspace, request, args, native, before_effect):
            return args["text"]

        registry = dict(OPERATIONS)
        registry["fixture_echo"] = Operation(1, ("text",), "Echo a fixture string.", echo, "none")
        authority = object()
        policy = Policy(hud=authority, registry=registry)
        args = {"text": "sample"}
        session = object()
        fc = SimpleNamespace(id="fixture", name="fixture_echo", args=args)
        with self.assertRaises(Denied):
            policy.prepare(fc.name, args, source="remote")
        with self.assertRaises(Denied):
            Policy().prepare(fc.name, args)
        spec = next(d for d in declarations(policy.operations) if d["name"] == fc.name)
        self.assertEqual(spec["parameters"]["required"], ["text"])

        async def review(preview, request):
            self.assertIn("sample", preview)
            return policy.confirm_from_hud(request, authority)

        denied = await dispatch_tool(fc, policy=policy, workspace=None, review=AsyncMock(return_value=True),
                                     session=lambda: session)
        self.assertEqual(denied.response["code"], "denied")
        success = await dispatch_tool(fc, policy=policy, workspace=None, review=review, session=lambda: session)
        self.assertEqual(success.response, {"status": "ok", "code": "completed", "result": "sample",
                                            "request_id": success.response["request_id"]})

    async def test_windows_adapter_receives_only_fixed_destinations_after_review(self):
        native = MagicMock()
        native.supports.return_value = True
        identity = object()
        policy = Policy(hud=identity, platform=native)
        query = "fixture&test=yes"
        req = policy.prepare("web_search", {"query": query})
        with self.assertRaises(Denied):
            policy.execute(req, {"query": query}, None)
        native.open_approved_link.assert_not_called()

        req = policy.prepare("web_search", {"query": query})
        policy.confirm_from_hud(req, identity)
        policy.execute(req, {"query": query}, None)
        url, _ = native.open_approved_link.call_args.args
        self.assertEqual(urlsplit(url).hostname, "www.google.com")
        self.assertEqual(parse_qs(urlsplit(url).query), {"q": [query]})
        native.supports.return_value = False
        req = policy.prepare("open_app", {"app_name": "calculator"})
        policy.confirm_from_hud(req, identity)
        with self.assertRaises(Denied):
            policy.execute(req, {"app_name": "calculator"}, None)
        native.launch_app.assert_not_called()
        with self.assertRaises(Denied):
            WindowsDesktop().launch_app("calculator")


class ProviderTests(IsolatedAsyncioTestCase):
    async def test_gemini_adapter_separates_phone_from_desktop_and_closes_clients(self):
        snapshots = []
        client = MagicMock()
        session = AsyncMock()

        @asynccontextmanager
        async def connect(*, model, config: dict):
            self.assertEqual(model, LIVE_MODEL)
            snapshots.append(config)
            yield session

        client.aio.live.connect = connect
        client.aio.aclose = AsyncMock()
        sdk = ModuleType("google.genai")
        sdk.Client = MagicMock(return_value=client)
        sdk.types = SimpleNamespace(FunctionResponse=SimpleNamespace)
        google = ModuleType("google")
        google.genai = sdk
        provider = GeminiLiveProvider(key=lambda: "synthetic")
        with patch.dict(sys.modules, {"google": google, "google.genai": sdk}):
            async with provider.desktop("desktop-only marker", declarations()) as desktop:
                response = SimpleNamespace(id="fixture", name="system_status", response={"result": "ok"})
                await desktop.send_tool_response(function_responses=[response])
                pcm = {"mime_type": "audio/pcm;rate=16000", "data": b"\x00\x00"}
                frame = {"mime_type": "image/jpeg", "data": b"fixture"}
                await desktop.send_realtime_input(media=pcm)
                await desktop.send_realtime_input(media=frame)
            with self.assertRaisesRegex(RuntimeError, "fixture"):
                async with provider.phone() as phone:
                    await phone.end_audio()
                    raise RuntimeError("fixture")
        self.assertIn("tools", snapshots[0])
        self.assertNotIn("tools", snapshots[1])
        self.assertNotIn("desktop-only marker", str(snapshots[1]))
        self.assertEqual(client.aio.aclose.await_count, 2)
        self.assertEqual(session.send_tool_response.await_args.kwargs["function_responses"][0].id, "fixture")
        self.assertEqual([item.kwargs for item in session.send_realtime_input.await_args_list],
                         [{"audio": pcm}, {"video": frame}, {"audio_stream_end": True}])


class LifecycleTests(IsolatedAsyncioTestCase):
    async def test_partial_dashboard_start_and_idempotent_stop(self):
        ui = MagicMock()
        shelf = Workspace(":memory:")
        self.addCleanup(shelf.close)
        runtime = UltronLive(ui, workspace=shelf, provider=MagicMock())
        entered = asyncio.Event()
        cancelled = asyncio.Event()
        owned = asyncio.Event()
        wait = asyncio.Event()

        async def mimic_live():
            entered.set()
            await wait.wait()

        async def ui_task():
            owned.set()
            try:
                await wait.wait()
            finally:
                cancelled.set()

        with patch.object(runtime._services, "switch", AsyncMock(side_effect=OSError)) as start, patch.object(
                runtime._services, "close", AsyncMock()) as close, patch.object(runtime, "_live_loop", mimic_live):
            run = asyncio.create_task(runtime.run())
            await asyncio.wait_for(entered.wait(), 1)
            await runtime.run()  # An active instance has one owner only.
            submitted = runtime.submit(ui_task)
            await asyncio.wait_for(owned.wait(), 1)
            runtime.emergency_stop()
            runtime.emergency_stop()
            with self.assertRaises(asyncio.CancelledError):
                await run
            await asyncio.gather(asyncio.wrap_future(submitted), return_exceptions=True)
            self.assertTrue(cancelled.is_set())
            await runtime.run()  # A stopped instance cannot resurrect its resources.
            start.assert_awaited_once()
            close.assert_awaited_once()
        with self.assertRaises(RuntimeError):
            runtime.submit(ui_task)

    async def test_desktop_session_returns_tool_reply_and_tears_down_on_eof(self):
        ui = MagicMock()
        ui.muted = True
        ui.review = AsyncMock()
        provider = MagicMock()
        driver = MagicMock()
        workspace = Workspace(":memory:")
        self.addCleanup(workspace.close)
        workspace.add("memory", "inert", b"fixture")
        context = MagicMock()
        context.snapshot.return_value = {}
        runtime = UltronLive(ui, provider=provider, memory=context, workspace=workspace,
                             audio_device=driver, settings=lambda: DesktopSettings(briefing=False))
        session = AsyncMock()
        call = SimpleNamespace(id="synthetic", name="system_status", args={})
        messages = [SimpleNamespace(data=b"\x00\x00", server_content=SimpleNamespace(
            output_transcription=SimpleNamespace(text="Fixture <ctrl1> answer"), input_transcription=None,
            turn_complete=True), tool_call=SimpleNamespace(function_calls=[call]))]

        async def receive():
            while messages:
                yield messages.pop()

        session.receive = receive
        closed = asyncio.Event()

        @asynccontextmanager
        async def desktop(instruction, tools):
            self.assertIn("fixture", instruction)
            self.assertIn("system_status", {tool["name"] for tool in tools})
            try:
                yield session
            finally:
                closed.set()

        provider.desktop = desktop
        with self.assertRaises(ExceptionGroup) as raised:
            await asyncio.wait_for(runtime._desktop_session(), 3)
        self.assertTrue(any(isinstance(exc, ConnectionError) for exc in raised.exception.exceptions))
        self.assertTrue(closed.is_set())
        self.assertIsNone(runtime.session)
        self.assertIsNone(runtime._audio)
        ui.show_content.assert_called_once_with("ULTRON", "Fixture  answer")
        ui.review.assert_not_awaited()
        reply = session.send_tool_response.await_args.kwargs["function_responses"][0]
        self.assertEqual(reply.response["status"], "ok")

    async def test_listener_swap_revokes_and_retires_old_devices(self):
        from dashboard.server import DashboardServer

        ui = MagicMock()
        runtime = UltronLive(ui, provider=MagicMock())
        services = runtime._services
        seen = []
        closed = []

        async def synthetic_serve(server):
            seen.append(server)
            server.server = SimpleNamespace(started=True, should_exit=False)
            try:
                while not server.server.should_exit:
                    await asyncio.sleep(.005)
            finally:
                closed.append(server.host)

        with patch.object(DashboardServer, "serve", synthetic_serve):
            await services.switch()
            loopback = services.dashboard
            caps = ("status",)
            token = loopback._pair(loopback.new_key(caps, authority=ui.authority))
            await runtime.manage("network", "192.168.1.2", "192.168.1.3", authority=ui.authority)
            self.assertIsNotNone(services.dashboard)
            self.assertNotIn(token, loopback.devices)
            self.assertEqual(closed, ["127.0.0.1"])
            await runtime.manage("network", "192.168.1.2", "192.168.1.4", authority=ui.authority)
            self.assertEqual(services.dashboard.peer, "192.168.1.4")
            await services.close()
            await services.close()
        self.assertEqual(len(seen), 2)
        self.assertEqual(closed, ["127.0.0.1", "192.168.1.2"])

    async def test_audio_bounds_and_interrupt(self):
        for action in ("interrupt", "disable_playback"):
            with self.subTest(action=action):
                audio = SessionAudio(muted=lambda: True, stopped=lambda: False, state=lambda _: None)
                producer = asyncio.create_task(audio.add_playback(bytes(200000)))
                await asyncio.sleep(0)
                self.assertEqual(audio.playback.qsize(), audio.playback.maxsize)
                self.assertFalse(producer.done())
                getattr(audio, action)()
                await audio.add_playback(bytes(2))
                if action == "interrupt":
                    audio.finish_turn()
                    await audio.add_playback(b"\x01\x02")
                await asyncio.wait_for(producer, 1)
                if action == "interrupt":
                    self.assertEqual(audio.playback.get_nowait(), b"\x01\x02")
                self.assertTrue(audio.playback.empty())

    async def test_failed_playback_does_not_misreport_or_leak_stream(self):
        driver = MagicMock()
        stream = driver.RawOutputStream.return_value
        stream.__enter__.return_value.write.side_effect = RuntimeError("synthetic stream failure")
        states = []
        audio = SessionAudio(muted=lambda: False, stopped=lambda: False, state=states.append, device=driver)
        await audio.add_playback(b"\x00\x00")
        with self.assertRaises(RuntimeError):
            await audio.play()
        stream.__exit__.assert_called_once()
        self.assertEqual(states, ["SPEAKING", "LISTENING"])


class SetupTests(TestCase):
    @staticmethod
    def _make_existing_environment(root):
        env = root / ".venv"
        (env / "Scripts").mkdir(parents=True)
        (env / "Scripts" / "python.exe").touch()
        (env / "pyvenv.cfg").write_text("include-system-site-packages = false\nversion = 3.11.18\n")

    def test_competing_setup_cannot_start_a_second_install(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / setup.LOCK).write_text("# synthetic lock", encoding="utf-8")
            self._make_existing_environment(root)
            started = MagicMock()

            def run(args, **kwargs):
                if "install" in args:
                    with self.assertRaises(ValueError):
                        setup.install(root, run=started)

            setup.install(root, run=run)
            started.assert_not_called()
            self.assertTrue((root / setup.MARKER).is_file())

    def test_installer_uses_one_snapshot_of_the_lock(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            requirements = root / setup.LOCK
            requirements.write_bytes(b"# first version")
            self._make_existing_environment(root)

            def run(args, **kwargs):
                if "install" in args:
                    requirements.write_bytes(b"# edited during setup")
                    effective_lock = Path(args[args.index("-r") + 1])
                    self.assertEqual(effective_lock.read_bytes(), b"# first version")

            with self.assertRaisesRegex(ValueError, "requirements changed"):
                setup.install(root, run=run)
            self.assertFalse((root / setup.MARKER).exists())

    def test_marker_written_only_after_hashed_install_and_environment_check(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / setup.LOCK).write_text("# synthetic lock", encoding="utf-8")
            fake = MagicMock()

            def make_environment(env):
                (env / "Scripts").mkdir(parents=True)
                (env / "Scripts" / "python.exe").touch()
                (env / "pyvenv.cfg").write_text("include-system-site-packages = false\nversion = 3.11.18\n")

            fake.return_value.create.side_effect = make_environment
            run = MagicMock()
            setup.install(root, build=fake, run=run)
            args = run.call_args_list[0].args[0]
            self.assertIn("--require-hashes", args)
            self.assertIn("--only-binary=:all:", args)
            self.assertEqual(run.call_args.args[0][-1], "check")
            with patch.object(sys, "prefix", str(root / ".venv")):
                self.assertTrue(setup.check_setup(root))
                (root / setup.LOCK).write_text("# changed", encoding="utf-8")
                self.assertFalse(setup.check_setup(root))
            run.side_effect = subprocess.CalledProcessError(1, "mock")
            with self.assertRaises(subprocess.CalledProcessError):
                setup.install(root, build=fake, run=run)
            self.assertFalse((root / setup.MARKER).exists())
            fake.assert_called_once()

    def test_settings_keep_custom_names_and_normalize_legacy_identity_on_read(self):
        prefs = {"assistant_name": " JARVIS ", "user_name": " Example ", "morning_brief_enabled": False}
        self.assertEqual(DesktopSettings.from_preferences(prefs), DesktopSettings("ULTRON", "Example", False))
        self.assertEqual(prefs["assistant_name"], " JARVIS ")
        self.assertEqual(DesktopSettings.from_preferences({"assistant_name": "Custom"}).assistant_name, "Custom")
