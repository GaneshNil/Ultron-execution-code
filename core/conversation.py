"""Phone and desktop share transcript normalization, but never share a Live session."""
import asyncio
import re

from core.audio import INPUT_MIME

_CONTROL_TOKEN = re.compile(r"<ctrl\d+>", re.IGNORECASE)
_CONTROL_CHARACTER = re.compile(r"[\x00-\x08\x0b-\x1f]")


def clean_transcript(text):
    return _CONTROL_CHARACTER.sub("", _CONTROL_TOKEN.sub("", text)).strip()


async def send_text(session, text):
    await session.send_client_content(turns={"parts": [{"text": text}]}, turn_complete=True)


async def phone_conversation(provider, next_item, reply):
    async with provider.phone() as session:
        async def send():
            while True:
                kind, value = await next_item()
                async with asyncio.timeout(5):
                    if kind == "microphone":
                        await session.send_realtime_input(media={"data": value, "mime_type": INPUT_MIME})
                    elif kind == "microphone_end":
                        await session.end_audio()
                    elif kind == "chat":
                        await send_text(session, value)

        async def receive():
            while True:
                seen = False
                text = ""
                async for msg in session.receive():
                    seen = True
                    if msg.data:
                        await reply(msg.data)
                    content = msg.server_content
                    if content and content.output_transcription and content.output_transcription.text:
                        text = (text + content.output_transcription.text)[:8000]
                    if content and content.turn_complete:
                        await reply(clean_transcript(text))
                        text = ""
                if not seen:
                    return

        async with asyncio.TaskGroup() as group:
            sender = group.create_task(send())
            try:
                await receive()
            finally:
                sender.cancel()
