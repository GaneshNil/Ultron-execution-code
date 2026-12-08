"""Explicit Windows x64 installation using the reviewed, project-local wheel lock."""
import json
import platform
import subprocess
import sys
import tempfile
import venv
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

from core.workspace import ordinary_path

ROOT = Path(__file__).resolve().parent
LOCK = "requirements-win.lock"
MARKER = ".ultron_setup_complete"
SETUP_LOCK = ".ultron_setup.lock"


class SetupInProgress(ValueError):
    pass


@contextmanager
def _setup_lock(root):
    path = ordinary_path(root / SETUP_LOCK, file=True)
    with path.open("a+b") as handle:
        try:
            if sys.platform == "win32":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SetupInProgress("Another ULTRON setup or launch check is running. Retry when it finishes.") from None
        yield


def supported_runtime():
    return (sys.platform == "win32" and sys.version_info[:2] == (3, 11)
            and sys.implementation.name == "cpython" and sys.maxsize > 2**32
            and platform.machine().lower() in {"amd64", "x86_64"})


def _state(lock_bytes):
    return {"python": "Windows x64 CPython 3.11", "requirements_sha256": sha256(lock_bytes).hexdigest()}


def _environment(root):
    env = ordinary_path(root / ".venv")
    if env.exists():
        config = ordinary_path(env / "pyvenv.cfg", file=True)
        if not config.is_file():
            raise ValueError("Existing .venv is incomplete. Move it aside before retrying.")
        values = {k.strip().lower(): v.strip().lower() for line in config.read_text().splitlines()
                  if "=" in line for k, v in [line.split("=", 1)]}
        if values.get("include-system-site-packages") != "false" or not values.get("version", "").startswith("3.11."):
            raise ValueError("Existing .venv must use isolated CPython 3.11. Move it aside and retry.")
    return env


def install(root, *, build=venv.EnvBuilder, run=subprocess.run):
    with _setup_lock(root):
        _install_locked(root, build, run)


def _install_locked(root, build, run):
    env = _environment(root)
    marker = ordinary_path(root / MARKER, file=True)
    execut = ordinary_path(env / "Scripts" / "python.exe", file=True)
    lock_bytes = ordinary_path(root / LOCK, file=True).read_bytes()
    state = _state(lock_bytes)
    # During repair or a failed install, normal launch must stay disabled.
    marker.unlink(missing_ok=True)
    if not execut.is_file():
        build(with_pip=True).create(env)
        ordinary_path(execut, file=True)
    pip = [str(execut), "-I", "-m", "pip", "--isolated"]
    with tempfile.TemporaryDirectory(prefix="ultron-requirements-") as directory:
        snapshot = Path(directory) / LOCK
        snapshot.write_bytes(lock_bytes)
        run([*pip, "install", "--require-hashes", "--only-binary=:all:", "--index-url",
             "https://pypi.org/simple", "-r", str(snapshot)], check=True, cwd=root, timeout=1200)
    run([*pip, "check"], check=True, cwd=root, timeout=60)
    if lock_bytes != ordinary_path(root / LOCK, file=True).read_bytes():
        raise ValueError("The requirements changed during installation. Rerun setup.")
    with tempfile.NamedTemporaryFile(dir=root, mode="w", encoding="utf-8", delete=False) as file:
        tmp = Path(file.name)
        try:
            json.dump(state, file)
        except Exception:
            file.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(marker)
    finally:
        tmp.unlink(missing_ok=True)


def check_setup(root):
    with _setup_lock(root):
        marker = ordinary_path(root / MARKER, file=True)
        lock_bytes = ordinary_path(root / LOCK, file=True).read_bytes()
        return (json.loads(marker.read_text(encoding="utf-8")) == _state(lock_bytes)
                and Path(sys.prefix) == _environment(root))


def main():
    if not supported_runtime():
        raise SystemExit("Use 64-bit CPython 3.11 on Windows for this dependency lock.")
    try:
        if sys.argv[1:] == ["--check"]:
            if check_setup(ROOT):
                return
            raise ValueError("Run SETUP.bat to verify the local environment.")
        if sys.argv[1:]:
            raise SystemExit("Usage: python ULTRON_SETUP.py [--check]")
        for name in ("main.py", "ui.py", LOCK, "dashboard/server.py"):
            if not ordinary_path(ROOT / name, file=True).is_file():
                raise ValueError("Incomplete installation. Restore from a reviewed checkout.")
        print("Install the packages in requirements-win.lock into this checkout's .venv from PyPI?")
        if input("Type INSTALL to proceed: ").strip() != "INSTALL":
            raise SystemExit("Installation cancelled.")
        install(ROOT)
    except SetupInProgress as error:
        raise SystemExit(str(error)) from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Local environment setup or verification failed. See docs/WINDOWS_SETUP.md.") from None
    print("Start with START_ULTRON.bat. Enter your Gemini key in the desktop dialog.")


if __name__ == "__main__":
    main()
