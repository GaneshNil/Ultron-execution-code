"""
Wake Word Service for HUNNY (ULTRON AI Engine)
==========================================
A lightweight background listener that waits for the phrase "wake up ultron"
and automatically launches ULTRON (main.py) if it is not already running.

Usage:
    python wake_service.py
    
Use the console launcher to consent to this listening session.
"""

import subprocess
import sys
import time
from pathlib import Path

from core.instance import microphone_slot

# ── Configuration ─────────────────────────────────────────────────────────────
WAKE_PHRASES = [
    "wake up ultron",
    "ultron wake up",
    "hey ultron",
    "ultron",
    "wake up",
    "wakey wakey",
    "weak up ultron",
    "weak up",
]

# How many seconds of audio to capture per recognition attempt
LISTEN_TIMEOUT  = 3
PHRASE_TIMEOUT   = 5
CHECK_INTERVAL   = 1.0     # seconds between listen cycles
COOLDOWN_AFTER_LAUNCH = 15  # seconds to wait after launching before listening again

BASE_DIR = Path(__file__).resolve().parent
MAIN_SCRIPT = BASE_DIR / "main.py"

# ── Helpers ───────────────────────────────────────────────────────────────────

def _is_ultron_running() -> bool:
    """Check if main.py is already running via socket probe to port 39152."""
    if sys.platform == "win32":
        from core.instance import acquire
        handle = acquire()
        if handle is None:
            return True
        handle.Close()
        return False
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(("127.0.0.1", 39152))
        except OSError:
            return True
    return False


def _launch_ultron() -> bool:
    """Launch ULTRON main.py in a new detached process."""
    python = sys.executable
    # On Windows, use pythonw.exe to avoid console window
    pythonw = Path(python).parent / "pythonw.exe"
    if pythonw.exists():
        exe = str(pythonw)
    else:
        exe = python

    try:
        if sys.platform == "win32":
            # DETACHED_PROCESS = 0x00000008
            # CREATE_NEW_PROCESS_GROUP = 0x00000200
            subprocess.Popen(
                [exe, str(MAIN_SCRIPT), "--wake-word"],
                cwd=str(BASE_DIR),
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                close_fds=True,
            )
        else:
            subprocess.Popen(
                [exe, str(MAIN_SCRIPT), "--wake-word"],
                cwd=str(BASE_DIR),
                start_new_session=True,
                close_fds=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return True
    except Exception as e:
        print(f"[WakeService] ❌ Failed to launch ULTRON: {e}")
        return False


def _log(msg: str):
    ts = time.strftime("%H:%M:%S")
    print(f"[WakeService {ts}] {msg}")


# ── Main Listener Loop ───────────────────────────────────────────────────────

def main():
    """
    Continuously listens for the wake phrase using SpeechRecognition
    with the Google Web Speech API (free, no key required).
    Falls back to offline Vosk if available.
    """
    if sys.stdin is None or not sys.stdin.isatty():
        return
    try:
        import speech_recognition as sr
    except ImportError:
        print("=" * 60)
        print("  SpeechRecognition is required for the wake service.")
        print("  Install it with:  pip install SpeechRecognition PyAudio")
        print("=" * 60)
        sys.exit(1)

    if input("Send wake-listener microphone samples to Google Speech until stopped? Type LISTEN: ").strip() != "LISTEN":
        return
    if _is_ultron_running():
        _log("ULTRON is already running. Use the desktop microphone control.")
        return
    with microphone_slot() as available:
        if not available:
            _log("The microphone is already managed by another ULTRON session.")
            return
        _listen_for_wake_word(sr)


def _listen_for_wake_word(sr):
    recognizer = sr.Recognizer()
    recognizer.operation_timeout = 5
    recognizer.energy_threshold = 300       # sensitivity (lower = more sensitive)
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.8

    # Try to find a microphone
    try:
        mic = sr.Microphone()
    except Exception as e:
        print(f"[WakeService] ❌ No microphone found: {e}")
        print("[WakeService] Make sure PyAudio is installed: pip install PyAudio")
        sys.exit(1)

    _log("🎙️  Wake word service started")
    _log(f"🔑 Wake phrases: {', '.join(WAKE_PHRASES)}")
    _log("👂 Listening...")

    # Initial calibration for ambient noise
    with mic as source:
        _log("🔧 Calibrating for ambient noise (2 seconds)...")
        recognizer.adjust_for_ambient_noise(source, duration=2)
        _log("✅ Calibration complete. Listening for wake word...")

    while True:
        try:
            if _is_ultron_running():
                return
            with mic as source:
                try:
                    audio = recognizer.listen(
                        source,
                        timeout=LISTEN_TIMEOUT,
                        phrase_time_limit=PHRASE_TIMEOUT,
                    )
                except sr.WaitTimeoutError:
                    # No speech detected in this window — loop again
                    continue

            # Optional VAD pre-filter
            try:
                import audioop
                rms = audioop.rms(audio.frame_data, audio.sample_width)
                if rms < recognizer.energy_threshold:
                    continue
            except Exception:
                pass

            if _is_ultron_running():
                return

            # Try to recognize speech
            text = ""
            try:
                # Google Web Speech API (free, no API key)
                text = recognizer.recognize_google(audio, language="en-US")
            except sr.UnknownValueError:
                # Could not understand audio
                continue
            except sr.RequestError:
                # API error — try offline Vosk if available
                try:
                    text = recognizer.recognize_vosk(audio)
                except Exception:
                    _log("⚠️  Speech API unavailable and no offline fallback")
                    time.sleep(5)
                    continue

            if not text:
                continue

            text_lower = text.lower().strip()


            # Check if any wake phrase is in the recognized text
            wake_detected = any(phrase in text_lower for phrase in WAKE_PHRASES)

            if wake_detected:
                _log("🚀 Wake word detected!")

                if _is_ultron_running():
                    _log("✅ ULTRON is already running — no action needed.")
                else:
                    _log("🔄 ULTRON is not running — launching now...")
                    success = _launch_ultron()
                    if success:
                        _log("✅ ULTRON launched successfully!")
                        _log("Wake listener stopped. Desktop microphone control is now active.")
                        return
                    else:
                        _log("❌ Failed to launch ULTRON.")

        except KeyboardInterrupt:
            _log("🛑 Wake service stopped by user.")
            break
        except Exception as e:
            _log(f"⚠️  Error: {e}")
            time.sleep(2)


if __name__ == "__main__":
    main()
