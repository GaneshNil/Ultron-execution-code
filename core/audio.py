"""Session-owned PCM queues and device streams. Hardware is resolved lazily."""
import asyncio

INPUT_MIME = "audio/pcm;rate=16000"
_PLAYBACK_SLICE = 2400  # 50 ms of mono 24 kHz PCM16.


class SessionAudio:
    def __init__(self, *, muted, stopped, state, device=None):
        self._muted = muted
        self._stopped = stopped
        self._state = state
        self._device = device
        self.input = asyncio.Queue(maxsize=200)
        self.playback = asyncio.Queue(maxsize=64)
        self.speaking = False
        self.interrupted = False
        self._turn_complete = False

    def _backend(self):
        if self._device is not None:
            return self._device
        import sounddevice
        return sounddevice

    def interrupt(self):
        self.interrupted = True
        self._turn_complete = False
        while not self.playback.empty():
            self.playback.get_nowait()
        self._speaking(False)

    def finish_turn(self):
        self.interrupted = False
        self._turn_complete = True

    def _speaking(self, value):
        if self.speaking != value:
            self.speaking = value
            self._state("SPEAKING" if value else "MUTED" if self._muted() else "LISTENING")

    def add_playback(self, data):
        if self.interrupted or self._stopped():
            return
        self._turn_complete = False
        for offset in range(0, len(data), _PLAYBACK_SLICE):
            if self.playback.full():
                break
            self.playback.put_nowait(data[offset:offset + _PLAYBACK_SLICE])

    async def send(self, session):
        while True:
            msg = await self.input.get()
            if not self._muted() and not self._stopped():
                await session.send_realtime_input(media=msg)

    async def listen(self):
        loop = asyncio.get_running_loop()

        def enqueue(data):
            if not self._stopped() and not self._muted() and not self.input.full():
                self.input.put_nowait({"data": data, "mime_type": INPUT_MIME})

        def callback(indata, frames, timing, status):
            if not self.speaking and not self._muted() and not self._stopped():
                loop.call_soon_threadsafe(enqueue, bytes(indata))

        while not self._stopped():
            if self._muted():
                while not self.input.empty():
                    self.input.get_nowait()
                await asyncio.sleep(.1)
                continue
            with self._backend().RawInputStream(samplerate=16000, channels=1, dtype="int16",
                                                blocksize=512, callback=callback):
                while not self._muted() and not self._stopped():
                    await asyncio.sleep(.05)

    async def play(self):
        try:
            with self._backend().RawOutputStream(samplerate=24000, channels=1, dtype="int16",
                                                 blocksize=512) as stream:
                while not self._stopped():
                    try:
                        chunk = await asyncio.wait_for(self.playback.get(), .05)
                    except TimeoutError:
                        if self._turn_complete:
                            self._speaking(False)
                            self._turn_complete = False
                        continue
                    self._speaking(True)
                    # PortAudio writes are blocking. Keep the stream alive until its in-flight
                    # write ends even if TaskGroup cancels playback.
                    write = asyncio.create_task(asyncio.to_thread(stream.write, chunk))
                    try:
                        await asyncio.shield(write)
                    except asyncio.CancelledError:
                        await asyncio.gather(write, return_exceptions=True)
                        raise
        finally:
            self._speaking(False)
