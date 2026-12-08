"""Explicit, project-local Windows installation. Startup never installs software."""
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent


def main():
    if sys.platform != "win32" or sys.version_info < (3, 11):
        raise SystemExit("Setup requires Windows and Python 3.11 or newer.")
    for name in ("main.py", "ui.py", "requirements-win.lock", "dashboard/server.py"):
        if not (ROOT / name).is_file():
            raise SystemExit("Incomplete installation. Restore from your reviewed checkout.")
    print("Install the packages in requirements-win.lock into this checkout's .venv from PyPI?")
    if input("Type INSTALL to proceed: ").strip() != "INSTALL":
        raise SystemExit("Installation cancelled.")
    env = ROOT / ".venv"
    if env.exists() and not (env / "pyvenv.cfg").is_file():
        raise SystemExit("Existing .venv is not a virtual environment.")
    venv.EnvBuilder(with_pip=True).create(env)
    subprocess.run([str(env / "Scripts/python.exe"), "-m", "pip", "--isolated", "install",
                    "--require-hashes", "--only-binary=:all:", "--index-url", "https://pypi.org/simple", "-r", str(ROOT / "requirements-win.lock")],
                   check=True, cwd=ROOT, timeout=1200)
    print("Start with START_ULTRON.bat. Enter your Gemini key in the desktop dialog.")


if __name__ == "__main__":
    main()
