"""Desktop orchestration. All Live, audio and dashboard tasks belong to one event loop."""
import asyncio
import threading
import time
from concurrent.futures import Future

from actions.proactive import ProactiveEngine
from actions.system_monitor import SystemMonitor
from core.audio import SessionAudio
from core.conversation import clean_transcript, phone_conversation, send_text
from core.desktop_context import desktop_instruction, startup_greeting
from core.desktop_services import DesktopServices
from core.live_provider import GeminiLiveProvider, LiveProvider, classify_failure
from core.policy import Policy, audit
from core.settings import load_desktop_settings
from core.tool_declarations import declarations
from core.tool_dispatch import dispatch_tool
from memory.contracts import LocalMemory, MemoryReader


class UltronLive:
    def __init__(self, ui, *, workspace=None, provider: LiveProvider | None = None,
                 memory: MemoryReader | None = None, settings=load_desktop_settings,
                 audio_device=None, wake_word=False):
        self.ui = ui
        self.workspace = workspace
        self.policy = Policy(hud=ui._win.authority)
        self._provider = provider if provider is not None else GeminiLiveProvider()
        self._memory = memory if memory is not None else LocalMemory()
        self._settings = settings
        self._audio_device = audio_device
        self._wake_word = wake_word
        self._services = DesktopServices(self.policy, workspace, review=ui.review,
                                         conversation=self._remote_conversation, authority=ui._win.authority)
        self._loop = None
        self._main_task = None
        self._start_lock = threading.Lock()
        self._submissions = set()
        self._conn_backoff = 3
        self._briefing_sent = False
        self._sys_monitor = SystemMonitor()
        self._proactive = ProactiveEngine()
        self._last_user_speech = time.monotonic()
        self._asst_name = "ULTRON"
        self._audio = None
        self.session = None
        ui.on_text_command = self._on_text_command
        ui.on_interrupt = self.interrupt
        ui._win.controller = self

    def submit(self, operation, *args, **kwargs) -> Future:
        """Bridge native UI actions to the owning loop and include them in shutdown."""
        async def owned():
            task = asyncio.current_task()
            self._submissions.add(task)
            try:
                if self.policy.stopped.is_set():
                    raise RuntimeError("Engine stopped.")
                return await operation(*args, **kwargs)
            finally:
                self._submissions.discard(task)

        with self._start_lock:
            loop = self._loop
            if loop is None or self.policy.stopped.is_set():
                raise RuntimeError("Engine unavailable.")
            future = owned()
            try:
                return asyncio.run_coroutine_threadsafe(future, loop)
            except RuntimeError:
                future.close()
                raise

    def _on_text_command(self, text):
        if isinstance(text, str) and 0 < len(text.strip()) <= 2000:
            session = self.session
            if session:
                try:
                    self.submit(self._send_bound_text, session, text)
                except RuntimeError:
                    pass

    async def _send_bound_text(self, session, text):
        if session is self.session and not self.policy.stopped.is_set():
            try:
                async with asyncio.timeout(5):
                    await send_text(session, text)
            except Exception:
                audit("failed", "hud", "desktop_text", 0)

    def set_app_state(self, state):
        if not self.policy.stopped.is_set():
            self.ui.set_state(state)
            try:
                self.submit(self._services.broadcast, {"type": "state", "state": state})
            except RuntimeError:
                pass

    async def share_frame(self, session, data, authority=None):
        self.policy.require_hud(authority)
        if session is None or session is not self.session or len(data) > 2 * 1024 * 1024:
            return
        try:
            async with asyncio.timeout(5):
                await session.send_realtime_input(media={"mime_type": "image/jpeg", "data": data})
                if session is self.session and not self.policy.stopped.is_set():
                    await send_text(session, "Describe the single frame I chose to share.")
            audit("shared", "hud", "capture", 3)
        except Exception:
            audit("failed", "hud", "capture", 3)
            self.ui.write_log("Capture delivery failed.")

    async def _remote_conversation(self, next_item, reply):
        await phone_conversation(self._provider, next_item, reply)

    async def manage(self, action, *args, authority=None):
        return await self._services.manage(action, *args, authority=authority)

    async def _execute_tool(self, call):
        return await dispatch_tool(call, policy=self.policy, workspace=self.workspace,
                                   review=self.ui.review, session=lambda: self.session)

    def interrupt(self):
        audio = self._audio
        if audio:
            try:
                self.submit(self._interrupt_session, audio)
            except RuntimeError:
                pass

    async def _interrupt_session(self, audio):
        if audio is self._audio:
            audio.interrupt()
            self.ui.write_log("SYS: Interrupted — listening...")

    def emergency_stop(self):
        if self.policy.stopped.is_set():
            return
        self.policy.stop()
        self.ui.muted = True
        with self._start_lock:
            if self._loop and self._main_task:
                self._loop.call_soon_threadsafe(self._main_task.cancel)
        self.ui.set_state("STOPPED")

    async def _receive_desktop(self, session, audio):
        output, user = "", ""
        while True:
            seen = False
            async for message in session.receive():
                seen = True
                if message.data:
                    audio.add_playback(message.data)
                content = message.server_content
                if content:
                    if content.output_transcription and content.output_transcription.text:
                        output = (output + content.output_transcription.text)[:8000]
                    if content.input_transcription and content.input_transcription.text:
                        user = (user + content.input_transcription.text)[:8000]
                        self._last_user_speech = time.monotonic()
                        self.set_app_state("THINKING")
                    if content.turn_complete:
                        if not audio.interrupted:
                            for speaker, text in (("YOU", user), (self._asst_name, output)):
                                if cleaned := clean_transcript(text):
                                    self.ui.show_content(speaker, cleaned)
                        audio.finish_turn()
                        output, user = "", ""
                if message.tool_call:
                    replies = [await self._execute_tool(call) for call in message.tool_call.function_calls]
                    if not self.policy.stopped.is_set() and session is self.session:
                        await session.send_tool_response(function_responses=replies)
            if not seen:
                raise ConnectionError("Desktop Live stream ended.")

    async def _run_system_monitor(self):
        while True:
            await asyncio.sleep(2)
            try:
                alert = await asyncio.to_thread(self._sys_monitor.check)
            except (OSError, RuntimeError):
                audit("failed", "background", "monitor", 0)
                continue
            metrics = self._sys_monitor.metrics
            self.ui._win._metrics_sig.emit(metrics)
            await self._services.broadcast(metrics)
            if alert:
                self.ui.write_log(alert)

    async def _run_proactive_mode(self, session, audio):
        while True:
            await asyncio.sleep(60)
            if audio.speaking or not self._proactive.should_trigger(self._last_user_speech):
                continue
            self._proactive.mark_triggered()
            try:
                memory = await asyncio.to_thread(self._memory.snapshot)
                await send_text(session, self._proactive.build_prompt(memory))
                self.ui.write_log("SYS: Proactive check-in.")
            except Exception:
                audit("failed", "background", "proactive", 0)

    async def _startup_greeting(self, session):
        await asyncio.sleep(.3)
        memory = await asyncio.to_thread(self._memory.snapshot)
        await send_text(session, startup_greeting(memory))
        self.ui.write_log("SYS: Startup briefing greeting sent.")

    def _build_config(self):
        settings = self._settings()
        notes = self.workspace.snapshot("memory") if self.workspace else ()
        return settings, desktop_instruction(settings, self._memory.snapshot(), notes)

    async def _desktop_session(self):
        settings, instructions = await asyncio.to_thread(self._build_config)
        self._asst_name = settings.assistant_name
        audio = SessionAudio(muted=lambda: self.ui.muted, stopped=self.policy.stopped.is_set,
                             state=self.set_app_state, device=self._audio_device)
        started = None
        try:
            async with self._provider.desktop(instructions, declarations(self.policy.operations)) as session:
                self.session, self._audio = session, audio
                started = time.monotonic()
                self.set_app_state("MUTED" if self.ui.muted else "LISTENING")
                self.ui.write_log("SYS: ULTRON online.")
                await self._services.broadcast({"type": "status", "state": "active"})
                async with asyncio.TaskGroup() as group:
                    group.create_task(audio.send(session))
                    group.create_task(audio.listen())
                    group.create_task(audio.play())
                    group.create_task(self._receive_desktop(session, audio))
                    group.create_task(self._run_proactive_mode(session, audio))
                    if not self._briefing_sent:
                        self._briefing_sent = True
                        if self._wake_word:
                            group.create_task(send_text(session, "wake up ultron"))
                        elif settings.briefing:
                            group.create_task(self._startup_greeting(session))
        finally:
            if started is not None and time.monotonic() - started >= 30:
                self._conn_backoff = 3
            self.session, self._audio = None, None
            self.policy.invalidate_requests()

    async def _live_loop(self):
        while not self.policy.stopped.is_set():
            self.set_app_state("THINKING")
            audit("connecting", "desktop", "gemini_live", 0)
            try:
                await self._desktop_session()
            except Exception as error:
                kind = classify_failure(error)
                audit(kind, "desktop", "gemini_live", 0)
                if kind == "credential":
                    self.ui.write_log("ERR: API key missing or invalid — please re-enter your key.")
                    self.set_app_state("SLEEPING")
                    self.ui.prompt_reconfig()
                    while not self.ui._win._ready and not self.policy.stopped.is_set():
                        await asyncio.sleep(.1)
                    self._conn_backoff = 3
                    continue
            self.set_app_state("SLEEPING")
            self.ui.write_log(f"NET: Reconnecting in {self._conn_backoff}s.")
            await asyncio.sleep(self._conn_backoff)
            self._conn_backoff = min(self._conn_backoff * 2, 60)

    async def run(self):
        with self._start_lock:
            if self._main_task or self.policy.stopped.is_set():
                return
            self._loop = asyncio.get_running_loop()
            self._main_task = asyncio.current_task()
        try:
            try:
                await self._services.switch()
            except Exception:
                audit("failed", "desktop", "dashboard_start", 0)
                self.ui.write_log("Dashboard unavailable. Check the network controls.")
            async with asyncio.TaskGroup() as group:
                monitor = group.create_task(self._run_system_monitor())
                try:
                    await self._live_loop()
                finally:
                    monitor.cancel()
        finally:
            if not self.policy.stopped.is_set():
                self.policy.stop()
            with self._start_lock:
                self._loop = None
                self._main_task = None
            pending = tuple(self._submissions)
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            await self._services.close()
            audit("stopped", "desktop", "runtime", 0)
