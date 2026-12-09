"""Launch the Windows desktop app without a console."""
import ctypes
import os
import sys
from contextlib import ExitStack, redirect_stderr, redirect_stdout


def launch():
    from ULTRON_SETUP import ROOT, SetupInProgress, check_setup, supported_runtime

    try:
        ready = supported_runtime() and check_setup(ROOT)
    except SetupInProgress as error:
        raise SystemExit(str(error)) from None
    except (OSError, ValueError):
        ready = False
    if not ready:
        raise SystemExit("Run SETUP.bat to prepare Ultron, then open the app again.")

    from main import main

    main()


if __name__ == "__main__":
    with ExitStack() as streams:
        # Libraries such as Uvicorn expect writable streams even in a GUI process.
        if sys.stdout is None:
            streams.enter_context(redirect_stdout(streams.enter_context(open(os.devnull, "w"))))
        if sys.stderr is None:
            streams.enter_context(redirect_stderr(streams.enter_context(open(os.devnull, "w"))))
        try:
            launch()
        except SystemExit as error:
            if error.code:
                ctypes.windll.user32.MessageBoxW(None, str(error.code), "Ultron", 0x10)
        except Exception:
            ctypes.windll.user32.MessageBoxW(None, "Ultron could not start. Run START_ULTRON.bat "
                                             "from the project folder to see the error.", "Ultron", 0x10)
