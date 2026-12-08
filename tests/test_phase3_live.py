"""Phase 3 characterization and regression for the desktop Live boundary."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.audio import SessionAudio
from core.live import UltronLive
from core.live_provider import classify_failure


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.parametrize(("error", "expected"), [
    (OSError("fixture"), "connection"),
    (TimeoutError("fixture"), "connection"),
    (type("ProviderError", (Exception,), {"code": 429})(), "rate_limit"),
    (type("ProviderError", (Exception,), {"code": 404})(), "model"),
])
def test_live_status_classification(error, expected):
    assert classify_failure(ExceptionGroup("fixture", [error])) == expected


def message(*, call=None, content=None, data=None, go_away=None):
    return SimpleNamespace(data=data, tool_call=SimpleNamespace(function_calls=[call]) if call else None,
                           go_away=go_away, server_content=content)


def source(*events):
    remaining = list(events)

    async def receive():
        while remaining:
            yield remaining.pop(0)

    return SimpleNamespace(receive=receive, send_tool_response=AsyncMock())


def audio_fixture():
    return SessionAudio(muted=lambda: False, stopped=lambda: False, state=lambda _: None)


@pytest.mark.anyio
async def test_same_provider_call_id_is_denied_across_desktop_connections():
    live = UltronLive(MagicMock())
    audio = audio_fixture()
    call = SimpleNamespace(name="open_app", id="fixture-id", args={"app_name": "calculator"})
    with patch.object(live, "_execute_tool", new=AsyncMock(return_value="fixture-response")) as handle:
        first = source(message(call=call))
        live.session = first
        with pytest.raises(ConnectionError):
            await live._receive_desktop(first, audio)
        second = source(message(call=call))
        live.session = second
        with pytest.raises(ConnectionError):
            await live._receive_desktop(second, audio)
    handle.assert_awaited_once()
    result = second.send_tool_response.call_args.kwargs["function_responses"][0]
    assert result.response["code"] == "duplicate"


@pytest.mark.anyio
async def test_server_interruption_clears_pending_pcm_before_next_turn():
    live = UltronLive(MagicMock())
    audio = audio_fixture()
    audio.add_playback(b"\x00\x00")
    interrupted = SimpleNamespace(interrupted=True, output_transcription=None, input_transcription=None,
                                  turn_complete=True)
    session = source(message(content=interrupted), message(data=b"\x01\x01"))
    with pytest.raises(ConnectionError):
        await live._receive_desktop(session, audio)
    assert audio.playback.qsize() == 1
    assert audio.playback.get_nowait() == b"\x01\x01"
