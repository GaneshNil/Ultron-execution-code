"""ULTRON desktop composition and compatibility entry point."""
import asyncio
import socket
import sys
import threading
from contextlib import ExitStack

from core.live import UltronLive

JarvisLive = UltronLive


def _acquire_instance():
    if sys.platform == "win32":
        from core.instance import acquire

        handle = acquire()
        if handle is None:
            raise SystemExit("ULTRON already running.")
        return handle
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind(("127.0.0.1", 39152))
    except OSError:
        listener.close()
        raise SystemExit("ULTRON already running.") from None
    return listener


def main():
    from core.policy import audit, configure_audit
    from core.workspace import Workspace, private_root
    from ui import UltronUI

    with ExitStack() as cleanup:
        instance = _acquire_instance()
        cleanup.callback(instance.Close if sys.platform == "win32" else instance.close)
        try:
            if sys.platform == "win32":
                configure_audit(private_root())
        except Exception:
            raise SystemExit("Protected audit storage unavailable. Start ULTRON as a standard user.") from None

        try:
            ui = UltronUI("face.png")
        except OSError:
            raise SystemExit("Protected HUD storage unavailable. See docs/WINDOWS_SETUP.md.") from None
        try:
            workspace = Workspace.for_user()
        except Exception:
            workspace = None
            ui.write_log("SYS: Protected workspace unavailable. File actions are disabled.")

        runtime = UltronLive(ui, workspace=workspace, wake_word="--wake-word" in sys.argv)

        def runner():
            try:
                ui.wait_for_api_key()
                asyncio.run(runtime.run())
            except asyncio.CancelledError:
                pass
            except Exception:
                audit("failed", "desktop", "runtime", 0)
                ui.write_log("ERR: ULTRON engine stopped. Check the local audit log.")
            finally:
                if workspace:
                    workspace.close()

        ui._app.aboutToQuit.connect(runtime.emergency_stop)
        worker = threading.Thread(target=runner, daemon=True, name="ultron-engine")
        worker.start()
        try:
            ui.root.mainloop()
        finally:
            runtime.emergency_stop()
            worker.join(timeout=4)
            if worker.is_alive():
                audit("timeout", "desktop", "runtime_shutdown", 0)
            else:
                ui.dispose()


if __name__ == "__main__":
    main()
