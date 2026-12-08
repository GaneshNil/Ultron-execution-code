import platform
import sys
from functools import lru_cache
from pathlib import Path

from memory.config_manager import get_secret, load_api_keys, save_preferences

load_config = load_api_keys

def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent

@lru_cache(maxsize=1)
def get_os() -> str:
    return platform.system()

def is_windows() -> bool:
    return get_os() == "Windows"

def is_mac() -> bool:
    return get_os() == "Darwin"

def is_linux() -> bool:
    return get_os() == "Linux"

def get_api_key(service_name):
    return get_secret(service_name) or ""


def save_config_key(key, value):
    save_preferences(**{key: value})
