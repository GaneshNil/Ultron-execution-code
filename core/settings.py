"""Validated runtime view over the existing preferences file."""
from dataclasses import dataclass

from memory.config_manager import load_api_keys


@dataclass(frozen=True)
class DesktopSettings:
    assistant_name: str = "ULTRON"
    user_name: str = ""
    briefing: bool = True

    @classmethod
    def from_preferences(cls, prefs):
        assistant = prefs.get("assistant_name")
        assistant = assistant.strip() if isinstance(assistant, str) else ""
        if assistant.casefold() in {"jarvis", "hunny", "ultron"}:
            assistant = "ULTRON"
        user = prefs.get("user_name")
        briefing = prefs.get("morning_brief_enabled")
        return cls(assistant or "ULTRON", user.strip() if isinstance(user, str) else "",
                   briefing if isinstance(briefing, bool) else True)


def load_desktop_settings():
    return DesktopSettings.from_preferences(load_api_keys())
