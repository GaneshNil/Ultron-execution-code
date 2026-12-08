"""Gemini is imported only at the boundary that opens a provider connection."""
import asyncio
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Protocol

from core.policy import audit
from memory.config_manager import get_gemini_key

LIVE_MODEL = "models/gemini-2.5-flash-native-audio-preview-12-2025"
_API_VERSION = "v1beta"


class ApiKeyMissing(RuntimeError):
    """The provider requires credential input from the native desktop."""


class LiveSession(Protocol):
    def receive(self) -> AsyncIterator: ...
    async def send_client_content(self, *, turns, turn_complete=True) -> None: ...
    async def send_realtime_input(self, *, media) -> None: ...
    async def send_tool_response(self, *, function_responses) -> None: ...


class LiveProvider(Protocol):
    def desktop(self, instructions, declarations) -> AbstractAsyncContextManager[LiveSession]: ...
    def phone(self) -> AbstractAsyncContextManager[LiveSession]: ...


class _GeminiSession:
    def __init__(self, session, types):
        self._session = session
        self._types = types

    def receive(self):
        return self._session.receive()

    async def send_client_content(self, *, turns, turn_complete=True):
        await self._session.send_client_content(turns=turns, turn_complete=turn_complete)

    async def send_realtime_input(self, *, media):
        await self._session.send_realtime_input(media=media)

    async def send_tool_response(self, *, function_responses):
        await self._session.send_tool_response(function_responses=[
            self._types.FunctionResponse(id=item.id, name=item.name, response=item.response)
            for item in function_responses
        ])


class GeminiLiveProvider:
    def __init__(self, key=get_gemini_key, *, model=LIVE_MODEL):
        self._key = key
        self._model = model

    def desktop(self, instructions, declarations):
        return self._open({
            "response_modalities": ["AUDIO"],
            "output_audio_transcription": {},
            "input_audio_transcription": {},
            "system_instruction": instructions,
            "tools": [{"function_declarations": declarations}],
            "session_resumption": {},
            "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": "Charon"}}},
        })

    def phone(self):
        return self._open({
            "response_modalities": ["AUDIO"],
            "output_audio_transcription": {},
            "system_instruction": (
                "You are ULTRON on a paired phone. You can converse. Desktop controls are unavailable."
            ),
        })

    @asynccontextmanager
    async def _open(self, config):
        key = await asyncio.to_thread(self._key)
        if not key:
            raise ApiKeyMissing("Enter a Gemini key on the desktop.")

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key, http_options={"api_version": _API_VERSION})
        try:
            async with client.aio.live.connect(model=self._model, config=config) as session:
                yield _GeminiSession(session, types)
        finally:
            try:
                async with asyncio.timeout(3):
                    await client.aio.aclose()
            except Exception:
                audit("failed", "provider", "gemini_close", 0)


def exception_leaves(error):
    if isinstance(error, BaseExceptionGroup):
        for child in error.exceptions:
            yield from exception_leaves(child)
    else:
        yield error


def classify_failure(error):
    leaves = tuple(exception_leaves(error))
    if any(isinstance(ex, ApiKeyMissing) or getattr(ex, "reason", "") == "API_KEY_INVALID"
           or getattr(ex, "code", None) == 401
           or "API key not valid" in str(ex) for ex in leaves):
        return "credential"
    if any(isinstance(ex, (OSError, TimeoutError)) for ex in leaves):
        return "connection"
    return "provider"
