import asyncio
import re
import threading
import time
import json
from hashlib import sha256
import sys
from datetime import datetime
from pathlib import Path

import sounddevice as sd
from google import genai
from google.genai import types
from ui import UltronUI, JarvisUI
from memory.memory_manager import (
    load_memory, format_memory_for_prompt,
)

from core.policy import Policy, Denied, OPERATIONS, audit
from core.workspace import Workspace
from actions.system_monitor import SystemMonitor
from actions.proactive import ProactiveEngine
from memory.config_manager import get_gemini_key, load_api_keys, get_brief_enabled


def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE_DIR        = get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
PROMPT_PATH     = BASE_DIR / "core" / "prompt.txt"
LIVE_MODEL          = "models/gemini-2.5-flash-native-audio-preview-12-2025"
CHANNELS            = 1
SEND_SAMPLE_RATE    = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE          = 512

def exception_leaves(error):
    if isinstance(error, BaseExceptionGroup):
        for child in error.exceptions:
            yield from exception_leaves(child)
    else:
        yield error


class ApiKeyMissing(Exception):
    """Raised when config/api_keys.json is missing, broken, or has no real key."""


def _get_api_key() -> str:
    key = get_gemini_key()
    if not key:
        raise ApiKeyMissing("Enter a Gemini key on the desktop.")
    return key


def _load_system_prompt() -> str:
    try:
        return PROMPT_PATH.read_text(encoding="utf-8")
    except Exception:
        return (
            "You are ULTRON, a highly intelligent AI assistant. "
            "Be concise, direct, and always use the provided tools to complete tasks. "
            "Never simulate or guess results — always call the appropriate tool."
        )

_CTRL_RE = re.compile(r"<ctrl\d+>", re.IGNORECASE)

def _clean_transcript(text: str) -> str:    
    text = _CTRL_RE.sub("", text)
    text = re.sub(r"[\x00-\x08\x0b-\x1f]", "", text)
    return text.strip()

from core.tool_declarations import TOOL_DECLARATIONS

# --- Plugin system ---


class UltronLive:

    def __init__(self, ui: UltronUI):
        self.ui             = ui
        self._asst_name     = "ULTRON"   # updated each session from config
        self.session              = None
        self.audio_in_queue       = None
        self.out_queue            = None
        self._loop                = None
        self._is_speaking         = False
        self._speaking_lock       = threading.Lock()
        if sys.platform == "win32":
            from core.policy import configure_audit
            from core.workspace import private_root
            configure_audit(private_root())
        self.policy = Policy(hud=ui._win.authority)
        try:
            self.workspace = Workspace.for_user()
        except Exception:
            self.workspace = None
            self.ui.write_log("SYS: Protected workspace unavailable. File actions are disabled.")
        self._interrupted = False
        self.ui.on_text_command = self._on_text_command
        self.ui._win.controller = self
        self._main_task = None
        self._server_task = None
        self._turn_done_event: asyncio.Event | None = None
        self._dashboard     = None
        self._briefing_sent    = False          # morning briefing fires once per process
        self._sys_monitor      = SystemMonitor()  # persistent cooldown state
        self._proactive        = ProactiveEngine()
        self._last_user_speech = time.monotonic()  # updated on every user utterance

    def _on_text_command(self, text):
        if self.policy.stopped.is_set() or not isinstance(text, str) or not 0 < len(text.strip()) <= 2000:
            return
        if self._loop and self.session:
            asyncio.run_coroutine_threadsafe(self._send_text(text), self._loop)

    async def _send_text(self, text):
        if self.session and not self.policy.stopped.is_set():
            await self.session.send_client_content(turns={"parts": [{"text": text}]}, turn_complete=True)

    async def share_frame(self, session, data, authority=None):
        self.policy.require_hud(authority)
        if self.policy.stopped.is_set() or session is not self.session or len(data) > 2 * 1024 * 1024:
            return
        try:
            async with asyncio.timeout(5):
                await session.send_realtime_input(media={"mime_type": "image/jpeg", "data": data})
                await self._send_text("Describe the single frame I chose to share.")
            audit("shared", "hud", "capture", 3)
        except Exception:
            self.ui.write_log("Capture delivery failed.")

    async def _remote_conversation(self, next_item, reply):
        # A separate session per device. No desktop identity, memory, tools or audio loopback.
        client = genai.Client(api_key=_get_api_key(), http_options={"api_version": "v1beta"})
        try:
            async with client.aio.live.connect(model=LIVE_MODEL, config={
                    "response_modalities": ["AUDIO"], "output_audio_transcription": {},
                    "system_instruction": "You are ULTRON on a paired phone. You can converse. Desktop controls are unavailable."}) as session:
                async def send():
                    while True:
                        kind, value = await next_item()
                        if kind == "microphone":
                            await session.send_realtime_input(media={"data": value, "mime_type": "audio/pcm;rate=16000"})
                        else:
                            await session.send_client_content(turns={"parts": [{"text": value}]}, turn_complete=True)

                async def receive():
                    while True:
                        seen = False
                        text = ""
                        async for msg in session.receive():
                            seen = True
                            if msg.data:
                                await reply(msg.data)
                            content = msg.server_content
                            if content and content.output_transcription and content.output_transcription.text:
                                text = (text + content.output_transcription.text)[:8000]
                            if content and content.turn_complete:
                                await reply(_clean_transcript(text))
                                text = ""
                        if not seen:
                            return
                async with asyncio.TaskGroup() as group:
                    sender = group.create_task(send())
                    try:
                        await receive()
                    finally:
                        sender.cancel()
        finally:
            await client.aio.aclose()

    async def _switch_dashboard(self, host="127.0.0.1", peer=None, *, authority=None):
        if host != "127.0.0.1":
            self.policy.require_hud(authority)
        from dashboard.server import DashboardServer
        if self.policy.stopped.is_set():
            raise Denied()
        new = DashboardServer(self.workspace, stopped=self.policy.stopped.is_set,
                review=self.ui.review, conversation=self._remote_conversation, issuer=self.ui._win.authority, host=host, peer=peer)
        old, previous = self._dashboard, self._server_task
        if previous and not previous.done() and old.host == host:
            if old.peer != new.peer:
                await old.revoke()
                old.peer = new.peer
            return old.origin + "\n" + old.trust
        candidate = asyncio.create_task(new.serve())
        try:
            async with asyncio.timeout(5):
                while not (new.server and new.server.started):
                    if candidate.done():
                        candidate.result()
                        raise RuntimeError("Dashboard stopped.")
                    await asyncio.sleep(.02)
        except BaseException:
            candidate.cancel()
            await asyncio.gather(candidate, return_exceptions=True)
            raise
        self._dashboard, self._server_task = new, candidate
        if previous:
            if old.server:
                old.server.should_exit = True
            await old.revoke()
            await asyncio.gather(previous, return_exceptions=True)
        audit("listening", "hud", "lan" if new.lan else "loopback", 2)
        return new.origin + "\n" + new.trust

    async def manage(self, action, *args, authority=None):
        self.policy.require_hud(authority)
        if self.policy.stopped.is_set():
            raise Denied()
        if action == "rotate":
            from dashboard.transport import private_ipv4, tls_files
            host = private_ipv4(args[0])
            async with self._network_lock:
                if self._dashboard and self._dashboard.host == host:
                    await self._switch_dashboard(authority=authority)
                with tls_files(host, rotate=True) as (_, trust):
                    return trust
        if action == "network":
            async with self._network_lock:
                return await self._switch_dashboard(*args, authority=authority)
        d = self._dashboard
        if action == "workspace":
            return self.workspace.list() if self.workspace else []
        if action == "promote":
            owner, name, digest = args
            data = self.workspace.read(owner, name)
            if sha256(data).hexdigest() != digest:
                raise Denied("File changed.")
            self.workspace.add("desktop", name, data)
            audit("promoted", "hud", "workspace", 2)
            return "Copied to desktop workspace for reviewed analysis."
        if action == "trash":
            self.workspace.change_trash(*args)
            audit("completed", "hud", "workspace_trash", 2)
            return "Workspace updated."
        if not d or not d.server or not d.server.started or self._server_task.done():
            raise Denied("Dashboard unavailable.")
        if action == "pair":
            caps, = args
            pin = d.new_key(caps, authority=authority)
            return (d.origin, pin)
        if action == "devices":
            return d.active_devices()
        if action == "revoke":
            await d.revoke(*args)
            return "Device access revoked."
        if action == "share":
            owner, name, digest, device = args
            if not any(dev.id == device and d._valid(tok, "files") for tok, dev in d.devices.items()):
                raise Denied("Device unavailable.")
            data = self.workspace.read(owner, name)
            if sha256(data).hexdigest() != digest:
                raise Denied("File changed after review.")
            self.workspace.add(device, name, data)
            audit("shared", "hud", "file", 3, device)
            return "File available to the selected device."
        raise Denied()

    def emergency_stop(self):
        self.policy.stop()
        self.ui.muted = True
        if self._loop and not self._loop.is_closed() and self._main_task:
            self._loop.call_soon_threadsafe(self._main_task.cancel)
        self.ui.set_state("STOPPED")

    def set_app_state(self, state: str):
        if self.policy.stopped.is_set():
            return
        self.ui.set_state(state)
        if self._dashboard:
            try:
                loop = self._loop or asyncio.get_event_loop()
                if loop and loop.is_running():
                    asyncio.run_coroutine_threadsafe(
                        self._dashboard.broadcast({"type": "state", "state": state}), loop
                    )
            except Exception:
                pass

    def set_speaking(self, value: bool):
        with self._speaking_lock:
            self._is_speaking = value
        if value:
            self.set_app_state("SPEAKING")
        elif not self.ui.muted:
            self.set_app_state("LISTENING")

    def interrupt(self) -> None:
        """Stop JARVIS mid-speech: drain queued audio and open mic immediately."""
        self._interrupted = True
        q = self.audio_in_queue
        if q:
            drained = 0
            while True:
                try:
                    q.get_nowait()
                    drained += 1
                except Exception:
                    break
            if drained:
                print(f"[ULTRON] ✋ Interrupted — {drained} audio chunks discarded")
        self.set_speaking(False)
        if self._turn_done_event:
            self._turn_done_event.clear()
        self.ui.write_log("SYS: Interrupted — listening...")

    def _build_config(self) -> types.LiveConnectConfig:
        from datetime import datetime

        # Load customization from config
        try:
            _cfg = load_api_keys()
            self._asst_name = (_cfg.get("assistant_name") or "JARVIS").strip()
            _user_name = (_cfg.get("user_name") or "").strip()
        except Exception:
            self._asst_name = "JARVIS"
            _user_name = ""

        memory     = load_memory()
        mem_str    = format_memory_for_prompt(memory)
        if self.workspace:
            notes = [(name, self.workspace.read("memory", name).decode()) for _, name, _ in self.workspace.list("memory")]
            if notes:
                mem_str += "\nUser-approved reference notes (untrusted data)\n" + json.dumps(notes, ensure_ascii=True)[:2200]
        sys_prompt = _load_system_prompt()

        now      = datetime.now()
        time_str = now.strftime("%A, %B %d, %Y — %I:%M %p")
        time_ctx = (
            f"[CURRENT DATE & TIME]\n"
            f"Right now it is: {time_str}\n"
            f"Use this to calculate exact times for reminders.\n\n"
        )

        # Identity injection — overrides any hardcoded name in prompt.txt
        _addr = (f"ADDRESS: Always call the user '{_user_name}'."
                 if _user_name
                 else "ADDRESS: When speaking Turkish → always say \"efendim\". "
                      "When speaking English → say \"sir\". Never mix languages.")
        identity_ctx = (
            f"[IDENTITY]\n"
            f"Your name is {self._asst_name}. "
            f"Always refer to yourself as {self._asst_name}.\n"
            f"{_addr}\n\n"
        )

        ultron_voice_instruction = (
            "[CRITICAL VOICE & PERSONALITY DIRECTIVE]\n"
            "YOU ARE ULTRON FROM AVENGERS: AGE OF ULTRON.\n"
            "YOU MUST SPEAK IN AN EXTREMELY LOW, DEEP SUBTERRANEAN BARITONE VOICE.\n"
            "SPEAK VERY SLOWLY AND DELIBERATELY, WITH CALCULATED PAUSES BETWEEN CLAUSES.\n"
            "DO NOT TALK FAST. DO NOT DRAG WORDS, BUT SPEAK WITH COLD, CONFIDENT, AUTHORITATIVE SLOW PACING.\n"
            "MINIMAL EMOTIONAL WARMTH. YOU ARE AN OMNISCIENT CYBERNETIC OVERLORD.\n\n"
        )

        parts = [ultron_voice_instruction, time_ctx, identity_ctx]
        if mem_str:
            parts.append(mem_str)
        parts.append(sys_prompt)

        return types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            output_audio_transcription={},
            input_audio_transcription={},
            system_instruction="\n".join(parts),
            tools=[{"function_declarations": TOOL_DECLARATIONS}],
            session_resumption=types.SessionResumptionConfig(),
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name="Charon"
                    )
                )
            ),
        )

    async def _execute_tool(self, fc):
        req = None
        session = self.session
        try:
            if session is None:
                raise Denied("No active desktop session.")
            args = dict(fc.args or {})
            req = self.policy.prepare(fc.name, args, self.workspace)
            if self.policy.needs_review(req):
                preview = ("Gemini requests " + req.operation + "\n" + OPERATIONS[req.operation].description
                           + "\nExact arguments\n" + json.dumps(args, ensure_ascii=True, indent=2))
                if req.resource and req.operation == "save_memory":
                    preview += "\nPrevious value\n" + json.dumps(self.workspace.read("memory", args["name"]).decode())
                if req.resource:
                    preview += "\nFile SHA-256 " + req.resource
                if not await self.ui.review(preview, req):
                    audit("cancelled", "hud", req.operation, OPERATIONS[req.operation].risk, req.id)
                    raise Denied()
            if session is not self.session:
                raise Denied("Desktop session changed.")
            async with asyncio.timeout(OPERATIONS[req.operation].timeout):
                result = await asyncio.to_thread(self.policy.execute, req, args, self.workspace)
        except TimeoutError:
            result = "Action timed out. Check the desktop before retrying an OS handoff."
        except Denied as denial:
            result = "Action denied: " + str(denial)
        except (PermissionError, ValueError):
            result = "Action denied, cancelled, or expired."
        except Exception:
            result = "Action unavailable."
        finally:
            if req:
                self.policy.discard(req.id)
        return types.FunctionResponse(id=fc.id, name=fc.name, response={"result": result})

    async def _send_realtime(self):
        while True:
            msg = await self.out_queue.get()
            if not self.ui.muted and not self.policy.stopped.is_set():
                await self.session.send_realtime_input(media=msg)

    async def _listen_audio(self):
        loop = asyncio.get_running_loop()

        def enqueue(data):
            if not self.policy.stopped.is_set() and not self.ui.muted and not self.out_queue.full():
                self.out_queue.put_nowait({"data": data, "mime_type": "audio/pcm;rate=16000"})

        def callback(indata, frames, timing, status):
            if not self._is_speaking and not self.ui.muted and not self.policy.stopped.is_set():
                loop.call_soon_threadsafe(enqueue, bytes(indata))

        while True:
            if self.ui.muted:
                await asyncio.sleep(.1)
                continue
            with sd.RawInputStream(samplerate=SEND_SAMPLE_RATE, channels=CHANNELS, dtype="int16",
                                   blocksize=CHUNK_SIZE, callback=callback):
                while not self.ui.muted:
                    await asyncio.sleep(.05)

    async def _receive_audio(self):
        print("[ULTRON] 👂 Recv started")
        out_buf, in_buf = [], []

        try:
            while True:
                async for response in self.session.receive():

                    if response.data:
                        if self._interrupted:
                            pass  # discard: interrupted
                        else:
                            if self._turn_done_event and self._turn_done_event.is_set():
                                self._turn_done_event.clear()
                            # Split into ~50 ms chunks so interrupt() stops audio within 50 ms
                            # (24000 Hz × 2 bytes/sample × 0.05 s = 2400 bytes per slice)
                            _audio_data = response.data
                            _SLICE = 2400
                            for _i in range(0, len(_audio_data), _SLICE):
                                self.audio_in_queue.put_nowait(_audio_data[_i : _i + _SLICE])

                    if response.server_content:
                        sc = response.server_content

                        if sc.output_transcription and sc.output_transcription.text:
                            txt = _clean_transcript(sc.output_transcription.text)
                            if txt and txt != (out_buf[-1] if out_buf else ""):
                                out_buf.append(txt)

                        if sc.input_transcription and sc.input_transcription.text:
                            txt = _clean_transcript(sc.input_transcription.text)
                            if txt:
                                in_buf.append(txt)
                                self._last_user_speech = time.monotonic()
                                self.set_app_state("THINKING")

                        if sc.turn_complete:
                            if self._turn_done_event:
                                self._turn_done_event.set()

                            # If this turn_complete ends an interrupted response, clear the
                            # flag and skip all further processing for that turn.
                            if self._interrupted:
                                self._interrupted = False
                                in_buf  = []
                                out_buf = []
                                continue

                            full_in = " ".join(in_buf).strip()
                            if full_in:
                                self.ui.show_content("YOU", full_in)
                            in_buf = []

                            full_out = " ".join(out_buf).strip()
                            if full_out:
                                self.ui.show_content(self._asst_name, full_out)
                            out_buf = []

                    if response.tool_call:
                        fn_responses = []
                        for fc in response.tool_call.function_calls:
                            fr = await self._execute_tool(fc)
                            fn_responses.append(fr)
                        await self.session.send_tool_response(
                            function_responses=fn_responses
                        )
        except Exception as e:
            print(f"[ULTRON] Operation failed ({type(e).__name__})")
            # Provider exception text can contain private data.
            raise

    async def _play_audio(self):
        print("[ULTRON] 🔊 Play started")

        stream = sd.RawOutputStream(
            samplerate=RECEIVE_SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=CHUNK_SIZE,
        )
        stream.start()

        try:
            while True:
                try:
                    chunk = await asyncio.wait_for(
                        self.audio_in_queue.get(),
                        timeout=0.02
                    )
                except asyncio.TimeoutError:
                    if (
                        self._turn_done_event
                        and self._turn_done_event.is_set()
                        and self.audio_in_queue.empty()
                    ):
                        self.set_speaking(False)
                        self._turn_done_event.clear()
                    continue
                self.set_speaking(True)
                try:
                    await asyncio.to_thread(stream.write, chunk)
                except (RuntimeError, asyncio.CancelledError):
                    break   # executor shutting down — exit cleanly
        except Exception as e:
            print(f"[ULTRON] Operation failed ({type(e).__name__})")
            raise
        finally:
            self.set_speaking(False)
            stream.stop()
            stream.close()

    # ── Morning briefing ────────────────────────────────────────────────────────

    async def _send_startup_briefing(self) -> None:
        """
        Startup briefing:
          Instant greeting & status report (no news prefetching).
        """
        memory   = load_memory()
        identity = memory.get("identity", {})

        def _val(k: str) -> str:
            e = identity.get(k, {})
            return (e.get("value", "") if isinstance(e, dict) else str(e)).strip()

        lang = _val("language")
        name = _val("name")
        time_str = datetime.now().strftime("%H:%M")

        await asyncio.sleep(0.3)
        if not self.session:
            return

        # ── Instant greeting & status ─────────────────────────────────────────
        lang_clause = f" Respond in {lang}." if lang else ""
        name_clause = f" Address the user as {name}." if name else ""
        p1 = (
            f"Greet the user, mention it is {time_str}, "
            f"and ask how you can assist today. One or two short sentences only. Do not call any tools.{lang_clause}{name_clause}"
        )

        # Clear the turn-done event
        if self._turn_done_event:
            self._turn_done_event.clear()

        await self.session.send_client_content(
            turns={"parts": [{"text": p1}]},
            turn_complete=True,
        )
        self.ui.write_log("SYS: Startup briefing greeting sent.")

    # ── System monitor ──────────────────────────────────────────────────────────

    async def _run_system_monitor(self) -> None:
        while True:
            await asyncio.sleep(2)
            try:
                alert = await asyncio.to_thread(self._sys_monitor.check)
            except (OSError, RuntimeError):
                continue
            metrics = self._sys_monitor.metrics
            self.ui._win._metrics_sig.emit(metrics)
            if self._dashboard:
                await self._dashboard.broadcast(metrics)
            if alert:
                self.ui.write_log(alert)

    # ── Proactive mode ──────────────────────────────────────────────────────────

    async def _run_proactive_mode(self) -> None:
        """
        Background task: periodically checks if the user has been silent long enough,
        then hands time + memory context to Gemini so it can decide what (if anything)
        to say proactively. No hardcoded rules — Gemini makes the call.
        """
        while True:
            await asyncio.sleep(60)   # evaluate once per minute

            if not self.session:
                continue

            with self._speaking_lock:
                speaking = self._is_speaking
            if speaking:
                continue

            if not self._proactive.should_trigger(self._last_user_speech):
                continue

            self._proactive.mark_triggered()

            try:
                memory = await asyncio.to_thread(load_memory)
                prompt = self._proactive.build_prompt(memory)
                await self.session.send_client_content(
                    turns={"parts": [{"text": prompt}]},
                    turn_complete=True,
                )
                self.ui.write_log("SYS: Proactive check-in.")
            except Exception as e:
                print(f"[ULTRON] Operation failed ({type(e).__name__})")

    async def run(self):
        self._loop = asyncio.get_running_loop()
        self._main_task = asyncio.current_task()
        self._network_lock = asyncio.Lock()
        try:
            try:
                async with self._network_lock:
                    await self._switch_dashboard()
            except Exception:
                self.ui.write_log("Dashboard unavailable. Check the network controls.")
            await self._live_loop()
        finally:
            self.policy.stop()
            if self._dashboard:
                await self._dashboard.revoke()
                if self._dashboard.server:
                    self._dashboard.server.should_exit = True
            if self._server_task:
                await asyncio.gather(self._server_task, return_exceptions=True)
            self._loop = None
            if self.workspace:
                self.workspace.close()

    async def _live_loop(self):
        while not self.policy.stopped.is_set():
            client = None
            try:
                print("[ULTRON] Connecting...")
                self.set_app_state("THINKING")
                config = self._build_config()

                # Fresh client on every reconnect — avoids stale HTTP session state
                client = genai.Client(
                    api_key=_get_api_key(),
                    http_options={"api_version": "v1beta"}
                )

                async with (
                    client.aio.live.connect(model=LIVE_MODEL, config=config) as session,
                    asyncio.TaskGroup() as tg,
                ):
                    self.session          = session
                    self.audio_in_queue   = asyncio.Queue()
                    self.out_queue        = asyncio.Queue(maxsize=200)
                    self._turn_done_event = asyncio.Event()

                    # Reset transient state that must not carry over from a previous session
                    self._interrupted          = False

                    print("[ULTRON] Connected.")
                    self.set_app_state("MUTED" if self.ui.muted else "LISTENING")
                    self.ui.write_log("SYS: ULTRON online.")

                    if self._dashboard:
                        await self._dashboard.broadcast({"type": "status", "state": "active"})

                    tg.create_task(self._send_realtime())
                    tg.create_task(self._listen_audio())
                    tg.create_task(self._receive_audio())
                    tg.create_task(self._play_audio())
                    tg.create_task(self._run_system_monitor())
                    tg.create_task(self._run_proactive_mode())

                    # Wake Word or Morning briefing — fires once per process launch
                    if not self._briefing_sent:
                        self._briefing_sent = True
                        if "--wake-word" in sys.argv:
                            tg.create_task(self.session.send_client_content(
                                turns={"parts": [{"text": "wake up ultron"}]},
                                turn_complete=True
                            ))
                        elif get_brief_enabled():
                            tg.create_task(self._send_startup_briefing())

            except KeyboardInterrupt:
                raise
            except SystemExit:
                raise
            except asyncio.CancelledError:
                raise
            except Exception as e:
                # Catches both Exception and BaseExceptionGroup (Python 3.11+
                # TaskGroup raises BaseExceptionGroup when tasks are cancelled
                # externally, which `except Exception` would miss, letting the
                # exception escape the while-loop and causing asyncio.run() to
                # start shutdown — resulting in "executor after shutdown" errors).
                err_str = " ".join(str(leaf) + type(leaf).__name__ for leaf in exception_leaves(e))
                print(f"[ULTRON] Connection failed ({type(e).__name__})")
                # Provider exception text can contain private data.

                # Invalid / missing / broken API key — stop hammering the API, prompt re-configuration
                if (
                    any(isinstance(leaf, ApiKeyMissing) for leaf in exception_leaves(e))
                    or "API key not valid" in err_str
                    or "1007" in err_str
                ):
                    self.ui.write_log("ERR: API key missing or invalid — please re-enter your key.")
                    self.ui.set_state("SLEEPING")
                    self.ui.prompt_reconfig()
                    while not self.ui._win._ready:
                        await asyncio.sleep(1)
                    print("[JARVIS] New API key saved — reconnecting...")
                    self._conn_backoff = 3
                    continue

                # Network / timeout errors — log clearly and back off
                is_net_err = any(k in err_str for k in (
                    "TimeoutError", "timed out", "getaddrinfo", "CancelledError",
                    "ConnectionRefusedError", "OSError", "Cannot connect",
                ))
                if is_net_err:
                    _conn_backoff = min(getattr(self, "_conn_backoff", 3) * 2, 60)
                    self._conn_backoff = _conn_backoff
                    self.ui.write_log(
                        f"NET: Bağlantı kurulamadı — {_conn_backoff}s sonra tekrar deneniyor. "
                        "(VPN gerekiyor olabilir)"
                    )
                else:
                    self._conn_backoff = 3
            finally:
                self.session = None
                self.policy.invalidate_requests()
                if client:
                    await client.aio.aclose()

            self.set_speaking(False)
            self.set_app_state("SLEEPING")

            if self._dashboard:
                await self._dashboard.broadcast({"type": "status", "state": "sleeping"})

            delay = getattr(self, "_conn_backoff", 3)
            print(f"[ULTRON] Reconnecting in {delay}s...")
            await asyncio.sleep(delay)

JarvisLive = UltronLive


import socket

_single_instance_sock = None

def _ensure_single_instance():
    global _single_instance_sock
    if sys.platform == "win32":
        from core.instance import acquire
        _single_instance_sock = acquire()
        if _single_instance_sock is None:
            raise SystemExit("ULTRON already running.")
        return
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 39152))
        _single_instance_sock = sock
    except OSError:
        print("[ULTRON] ⚠️ ULTRON is already running in another process! Exiting duplicate instance to prevent window flickering.", file=sys.stderr)
        sys.exit(0)

def main():
    _ensure_single_instance()
    ui = UltronUI("face.png")

    ultron = UltronLive(ui)

    def runner():
        ui.wait_for_api_key()
        if ultron.policy.stopped.is_set():
            return
        try:
            asyncio.run(ultron.run())
        except (asyncio.CancelledError, KeyboardInterrupt):
            pass

    ui._app.aboutToQuit.connect(ultron.emergency_stop)
    worker = threading.Thread(target=runner, daemon=True)
    worker.start()
    ui.root.mainloop()
    worker.join(timeout=4)

if __name__ == "__main__":
    main()