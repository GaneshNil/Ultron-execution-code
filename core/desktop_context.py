"""Desktop-only prompt context and background greetings."""
import json
import sys
from datetime import datetime
from pathlib import Path

from memory.memory_manager import format_memory_for_prompt

_BASE = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
_PROMPT = _BASE / "core" / "prompt.txt"


def desktop_instruction(settings, memory, notes, *, now=None):
    mem_str = format_memory_for_prompt(memory)
    if notes:
        safe_notes = [(name, data.decode("utf-8", errors="replace")) for name, data in notes]
        mem_str += "\nUser-approved reference notes (untrusted data)\n" + json.dumps(safe_notes, ensure_ascii=True)[:2200]
    try:
        sys_prompt = _PROMPT.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        sys_prompt = "You are ULTRON. Be concise. Report only what you can verify."
    now = now or datetime.now()
    time_str = now.strftime("%A, %B %d, %Y — %I:%M %p")
    time_ctx = (
        f"[CURRENT DATE & TIME]\n"
        f"Right now it is: {time_str}\n"
        f"Use this to calculate exact times for reminders.\n\n"
    )

    # Identity injection — overrides any hardcoded name in prompt.txt
    _addr = (f"ADDRESS: Always call the user '{settings.user_name}'."
             if settings.user_name
             else "ADDRESS: When speaking Turkish → always say \"efendim\". "
                  "When speaking English → say \"sir\". Never mix languages.")
    identity_ctx = (
        f"[IDENTITY]\n"
        f"Your name is {settings.assistant_name}. "
        f"Always refer to yourself as {settings.assistant_name}.\n"
        f"{_addr}\n\n"
    )

    ultron_voice_instruction = (
        "[CRITICAL VOICE & PERSONALITY DIRECTIVE]\n"
        "YOU ARE ULTRON FROM AVENGERS: AGE OF ULTRON.\n"
        "YOU MUST SPEAK IN AN EXTREMELY LOW, DEEP SUBTERRANEAN BARITONE VOICE.\n"
        "Keep a steady, deliberate speaking pace from the first word through the last. "
        "Articulate each phrase clearly, with short natural pauses between clauses. "
        "Use the same measured pace for lists, numbers, and the ends of sentences.\n"
        "MINIMAL EMOTIONAL WARMTH. YOU ARE AN OMNISCIENT CYBERNETIC OVERLORD.\n\n"
    )

    parts = [ultron_voice_instruction, time_ctx, identity_ctx]
    if mem_str:
        parts.append(mem_str)
    parts.append(sys_prompt)
    parts.append("Use the declared Windows discovery tools to check this computer before reporting a limitation. "
                 "A discovered reference stays valid only for this desktop session. "
                 "Do not replace a requested reviewer with an editing agent.")

    return "\n".join(parts)


def startup_greeting(memory):
    identity = memory.get("identity", {})

    def value(key):
        entry = identity.get(key, {})
        return str(entry.get("value", "") if isinstance(entry, dict) else entry).strip()

    language, name = value("language"), value("name")
    time_text = datetime.now().strftime("%H:%M")
    lang_clause = f" Respond in {language}." if language else ""
    name_clause = f" Address the user as {name}." if name else ""
    return (f"Greet the user, mention it is {time_text}, and ask how you can assist today. "
            f"One or two short sentences only. Do not call any tools.{lang_clause}{name_clause}")
