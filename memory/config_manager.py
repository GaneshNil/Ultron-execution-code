"""Preferences and per-user DPAPI credentials. No plaintext credential backups."""
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
import threading

from core.workspace import ordinary_path

BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
CONFIG_FILE = BASE_DIR / "config" / "api_keys.json"
_SECRET_FIELDS = {"gemini_api_key", "elevenlabs_api_key"}
_PLACEHOLDER = "YOUR_GEMINI_API_KEY_HERE"
_lock = threading.RLock()
_transaction_state = threading.local()


class CredentialError(RuntimeError):
    pass


def _protect(value):
    if sys.platform != "win32":
        raise CredentialError("Saving credentials requires Windows DPAPI. CI can supply GEMINI_API_KEY.")
    import win32crypt
    blob = win32crypt.CryptProtectData(value.encode(), "ULTRON", None, None, None, 1)
    encoded = base64.b64encode(blob).decode("ascii")
    if _unprotect(encoded) != value:
        raise CredentialError("Credential verification failed.")
    return encoded


def _unprotect(encoded):
    if sys.platform != "win32":
        raise CredentialError("Use the original Windows user account to unlock credentials.")
    import win32crypt
    return win32crypt.CryptUnprotectData(base64.b64decode(encoded, validate=True), None,
                                         None, None, 1)[1].decode()


@contextmanager
def _transaction():
    if getattr(_transaction_state, "active", False):
        yield
        return
    with _lock:
        ordinary_path(CONFIG_FILE, file=True)
        ordinary_path(CONFIG_FILE.with_suffix(".lock"), file=True)
        CONFIG_FILE.parent.mkdir(exist_ok=True, parents=True)
        with CONFIG_FILE.with_suffix(".lock").open("a+b") as lock:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX)
            _transaction_state.active = True
            try:
                yield
            finally:
                _transaction_state.active = False


def _write(data):
    with tempfile.NamedTemporaryFile(dir=CONFIG_FILE.parent, mode="w", encoding="utf-8",
                                     delete=False) as tmp:
        path = Path(tmp.name)
        try:
            json.dump(data, tmp, indent=2, ensure_ascii=False)
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp.close()
            path.unlink(missing_ok=True)
            raise
    try:
        os.replace(path, CONFIG_FILE)
    finally:
        path.unlink(missing_ok=True)


def _load():
    data = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig")) if CONFIG_FILE.exists() else {}
    if not isinstance(data, dict) or not isinstance(data.get("dpapi", {}), dict):
        raise CredentialError("Invalid preferences. Repair the existing file before continuing.")
    if _SECRET_FIELDS.intersection(data):
        protected = dict(data.get("dpapi", {}))
        for field in _SECRET_FIELDS.intersection(data):
            value = data.pop(field)
            if value and value != _PLACEHOLDER:
                if not isinstance(value, str) or field in protected and _unprotect(protected[field]) != value:
                    raise CredentialError("Conflicting credential entries. Migration stopped.")
                protected[field] = _protect(value)
        data["dpapi"] = protected
        _write(data)
    return data


def load_api_keys():
    with _transaction():
        return {k: v for k, v in _load().items() if k != "dpapi"}


def get_secret(name):
    if name not in _SECRET_FIELDS:
        raise CredentialError("Unsupported credential.")
    with _transaction():
        data = _load()
        value = os.environ.get(name.upper())
        if value:
            return value
        blob = data.get("dpapi", {}).get(name)
        return _unprotect(blob) if blob else None


def save_api_keys(gemini_api_key):
    value = gemini_api_key.strip()
    if not value or value == _PLACEHOLDER:
        raise CredentialError("Enter a valid credential.")
    with _transaction():
        data = _load()
        data.setdefault("dpapi", {})["gemini_api_key"] = _protect(value)
        _write(data)


def save_preferences(**changes):
    if changes.keys() - {"assistant_name", "user_name", "morning_brief_enabled", "os_system", "ui_color"}:
        raise ValueError("Unsupported preference.")
    with _transaction():
        data = _load()
        data.update(changes)
        _write(data)


def get_gemini_key():
    return get_secret("gemini_api_key")


def get_assistant_name():
    return load_api_keys().get("assistant_name") or "ULTRON"


def get_user_name():
    return load_api_keys().get("user_name", "")


def get_brief_enabled():
    return load_api_keys().get("morning_brief_enabled", True)


def save_assistant_config(assistant_name, user_name):
    save_preferences(assistant_name=assistant_name.strip() or "ULTRON", user_name=user_name.strip())


def save_brief_enabled(enabled):
    save_preferences(morning_brief_enabled=bool(enabled))


def is_configured():
    return bool(get_gemini_key())


def config_exists():
    return CONFIG_FILE.exists()
