"""Phase 3 characterization and regression for the desktop Live boundary."""
import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

from core.audio import SessionAudio
from core.live import UltronLive
from core.live_provider import classify_failure
from core.policy import Policy
from core.settings import DesktopSettings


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


@pytest.mark.parametrize(("status", "expected"), [(401, "credential"), (404, "model"), (429, "rate_limit")])
def test_live_websocket_handshake_classification(status, expected):
    assert classify_failure(InvalidStatus(Response(status, "", Headers()))) == expected


@pytest.mark.anyio
@pytest.mark.parametrize(("failure", "delays"), [
    (ConnectionError("offline fixture"), [3, 6, 12, 24, 48, None]),
    (InvalidStatus(Response(429, "", Headers())), [15, 30, 60, 60, 60, None]),
    (InvalidStatus(Response(404, "", Headers())), [None]),
])
async def test_live_retries_are_bounded_and_respect_failure_class(failure, delays):
    live = UltronLive(MagicMock())

    def finish_backoff(delay):
        if delay is None:
            live.policy.stop()
            return True
        return False

    with (patch.object(live, "_desktop_session", new=AsyncMock(side_effect=failure)),
          patch.object(live, "_wait_to_retry", new=AsyncMock(side_effect=finish_backoff)) as wait):
        await asyncio.wait_for(live._live_loop(), 1)
    assert [call.args[0] for call in wait.await_args_list] == delays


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
@pytest.mark.parametrize(("text", "handoff", "expected"), [
    ("  Open Calculator  ", "launch_app", "calculator"),
    ("volume down", "adjust_volume", "volume_down"),
    ("open wikipedia", "open_approved_link", "https://www.wikipedia.org/"),
    ("Search Google for AI news & updates", "open_approved_link",
     "https://www.google.com/search?q=AI+news+%26+updates"),
    ("search YouTube for Python tutorials", "open_approved_link",
     "https://www.youtube.com/results?search_query=Python+tutorials"),
])
async def test_exact_typed_desktop_commands_use_native_review_for_external_links(text, handoff, expected):
    ui = MagicMock(review=AsyncMock())
    live = UltronLive(ui)
    native = MagicMock()
    live.policy = Policy(hud=ui.authority, platform=native)
    live.session = session = MagicMock(send_client_content=AsyncMock())
    ui.review.side_effect = lambda preview, req: live.policy.confirm_from_hud(req, ui.authority)
    await live._send_bound_text(session, text)
    assert getattr(native, handoff).call_args.args[0] == expected
    if handoff in ("open_approved_link", "launch_app"):
        ui.review.assert_awaited_once()
    else:
        ui.review.assert_not_awaited()
    session.send_client_content.assert_not_awaited()
    ui.show_content.assert_called_once_with("ULTRON", "Request handed to Windows.")


@pytest.mark.anyio
async def test_sensitive_text_and_unsolicited_search_keep_model_review():
    ui = MagicMock(review=AsyncMock(return_value=False))
    live = UltronLive(ui)
    native = MagicMock()
    live.policy = Policy(hud=ui.authority, platform=native)
    live.session = session = MagicMock(send_client_content=AsyncMock())
    await live._send_bound_text(session, "Send a WhatsApp message")
    session.send_client_content.assert_awaited_once()
    for name, args in [
        ("send_message", {"phone": "+12025550123", "message": "Fixture"}),
        ("web_search", {"query": "Model-chosen terms"}),
    ]:
        reply = await live._execute_tool(SimpleNamespace(id="fixture", name=name, args=args))
        assert reply.response["code"] == "denied"
    assert ui.review.await_count == 2
    native.open_approved_link.assert_not_called()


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
    await audio.add_playback(b"\x00\x00")
    interrupted = SimpleNamespace(interrupted=True, output_transcription=None, input_transcription=None,
                                  turn_complete=True)
    session = source(message(content=interrupted), message(data=b"\x01\x01"))
    with pytest.raises(ConnectionError):
        await live._receive_desktop(session, audio)
    assert audio.playback.qsize() == 1
    assert audio.playback.get_nowait() == b"\x01\x01"


@pytest.mark.anyio
async def test_desktop_speech_burst_reaches_output_in_order_at_24khz():
    live = UltronLive(MagicMock())
    device = MagicMock()
    states = []
    rendered = bytearray()
    # Six seconds of PCM in packets that do not align with device writes.
    pcm = bytes(range(256)) * 1125
    packets = [message(data=pcm[i:i + 11702]) for i in range(0, len(pcm), 11702)]
    complete = SimpleNamespace(interrupted=False, input_transcription=None,
                               output_transcription=None, turn_complete=True)
    session = source(*packets, message(content=complete))
    audio = SessionAudio(muted=lambda: True, stopped=lambda: states[-1:] == ["MUTED"],
                         state=states.append, device=device)
    device.RawOutputStream.return_value.__enter__.return_value.write.side_effect = rendered.extend
    async with asyncio.timeout(5), asyncio.TaskGroup() as group:
        group.create_task(audio.play())
        with pytest.raises(ConnectionError, match="stream ended"):
            await live._receive_desktop(session, audio)
    assert rendered == pcm
    assert states == ["SPEAKING", "MUTED"]
    device.RawOutputStream.assert_called_once_with(samplerate=24000, channels=1, dtype="int16",
                                                  blocksize=512)


@pytest.mark.anyio
async def test_tool_pause_ends_mic_stream_before_fresh_pcm():
    audio = audio_fixture()
    first_pcm = asyncio.Event()
    stream_ended = asyncio.Event()
    session = AsyncMock()
    session.send_realtime_input.side_effect = lambda **_: first_pcm.set()
    session.end_audio.side_effect = stream_ended.set
    sender = asyncio.create_task(audio.send(session))
    try:
        audio.input.put_nowait({"data": b"\x00\x00"})
        await asyncio.wait_for(first_pcm.wait(), 1)
        audio.microphone_changed()
        audio.pause_input(True)
        await asyncio.wait_for(stream_ended.wait(), 1)
        audio.pause_input(False)
        first_pcm.clear()
        audio.input.put_nowait({"data": b"\x01\x01"})
        await asyncio.wait_for(first_pcm.wait(), 1)
        assert [call[0] for call in session.mock_calls] == [
            "send_realtime_input", "end_audio", "send_realtime_input",
        ]
    finally:
        sender.cancel()
        await asyncio.gather(sender, return_exceptions=True)


@pytest.mark.anyio
async def test_disconnect_before_briefing_keeps_one_delivery_for_reconnect():
    sent = asyncio.Event()
    early = source()

    async def receive_after_briefing():
        await sent.wait()
        async for message in early.receive():
            yield message

    healthy = SimpleNamespace(receive=receive_after_briefing, send_client_content=AsyncMock())
    healthy.send_client_content.side_effect = lambda **_: sent.set()
    connections = iter((early, healthy))

    @asynccontextmanager
    async def desktop(*_):
        yield next(connections)

    live = UltronLive(MagicMock(), provider=SimpleNamespace(desktop=desktop),
                      memory=SimpleNamespace(snapshot=lambda: {}),
                      settings=lambda: DesktopSettings(briefing=True))
    with patch.object(live, "_play_or_text", new=AsyncMock()):
        with pytest.raises(ExceptionGroup):
            await live._desktop_session()
        assert not live._briefing_sent
        with pytest.raises(ExceptionGroup):
            await asyncio.wait_for(live._desktop_session(), 2)
    healthy.send_client_content.assert_awaited_once()
    assert live._briefing_sent
