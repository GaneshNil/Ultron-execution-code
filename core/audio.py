"""Session-owned PCM queues and device streams. Hardware is resolved lazily."""
import asyncio

INPUT_MIME = "audio/pcm;rate=16000"
_PLAYBACK_SLICE = 2400  # 50 ms of mono 24 kHz PCM16.
DEVICE_ERRORS = (ImportError, OSError, RuntimeError, ValueError)


class SessionAudio:
    def __init__(self, *, muted, stopped, state, device=None, notice=None, input_status=None,
                 capture_available=None):
        self._muted = muted
        self._stopped = stopped
        self._state = state
        self._device = device
        self._notice = notice or (lambda _: None)
        self._input_status = input_status or (lambda _: None)
        self._capture_available = capture_available or (lambda: True)
        self.input = asyncio.Queue(maxsize=200)
        self.playback = asyncio.Queue(maxsize=64)
        self.speaking = False
        self.interrupted = False
        self._turn_complete = False
        self._output_available = True
        self._capture_generation = 0
        self._paused = False

    def _backend(self):
        if self._device is not None:
            return self._device
        import sounddevice
        return sounddevice

    @staticmethod
    def _drain(queue):
        while not queue.empty():
            queue.get_nowait()

    def pause_input(self, paused):
        self._paused = paused
        if paused:
            self._drain(self.input)

    def microphone_changed(self):
        self._capture_generation += 1
        self._drain(self.input)
        self.input.put_nowait(None)

    def interrupt(self):
        self.interrupted = True
        self._turn_complete = False
        self._drain(self.playback)
        self._speaking(False)

    def finish_turn(self):
        self.interrupted = False
        self._turn_complete = True
        if not self.speaking and self.playback.empty():
            self._state("MUTED" if self._muted() else "LISTENING")

    def disable_playback(self):
        self._output_available = False
        self._drain(self.playback)
        self._speaking(False)

    def _speaking(self, value):
        if self.speaking != value:
            self.speaking = value
            self._state("SPEAKING" if value else "MUTED" if self._muted() else "LISTENING")

    def add_playback(self, data):
        if self.interrupted or self._stopped() or not self._output_available:
            return
        self._turn_complete = False
        # PCM16 requires complete samples.
        if len(data) % 2:
            return
        for offset in range(0, len(data), _PLAYBACK_SLICE):
            if self.playback.full():
                break
            self.playback.put_nowait(data[offset:offset + _PLAYBACK_SLICE])

    async def send(self, session):
        streaming = False
        while True:
            msg = await self.input.get()
            if self._stopped():
                return
            if msg is None:
                if streaming:
                    async with asyncio.timeout(5):
                        await session.end_audio()
                    streaming = False
            elif not self._paused and not self._muted():
                async with asyncio.timeout(5):
                    await session.send_realtime_input(media=msg)
                streaming = True

    async def _wait_for_capture_change(self, generation, *, should_remain):
        while (generation == self._capture_generation and not self._stopped()
               and should_remain()):
            await asyncio.sleep(.05)

    async def listen(self):
        loop = asyncio.get_running_loop()
        while not self._stopped():
            if self._muted():
                await asyncio.sleep(.05)
                continue
            generation = self._capture_generation
            try:
                if not self._capture_available():
                    await asyncio.sleep(.1)
                    continue
                await self._capture_stream(loop, generation)
            except DEVICE_ERRORS:
                self._notice("ERR: PC microphone unavailable. Check the device, then toggle PC mic to retry.")
                await self._wait_for_capture_change(generation, should_remain=lambda: not self._muted())

    async def _capture_stream(self, loop, generation):
        def can_enqueue():
            return (generation == self._capture_generation and not self._stopped()
                    and not self._muted() and not self._paused and not self.speaking)

        def enqueue(data):
            if can_enqueue() and not self.input.full():
                self.input.put_nowait({"data": data, "mime_type": INPUT_MIME})

        def callback(indata, frames, timing, status):
            if can_enqueue():
                try:
                    loop.call_soon_threadsafe(enqueue, bytes(indata))
                except RuntimeError:
                    pass  # The loop is closing.

        try:
            with self._backend().RawInputStream(samplerate=16000, channels=1, dtype="int16",
                                                blocksize=512, callback=callback):
                self._input_status(True)
                await self._wait_for_capture_change(generation, should_remain=lambda: not self._muted())
        finally:
            self._input_status(False)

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
                    # Keep the stream alive until its submitted write settles.
                    write = asyncio.create_task(asyncio.to_thread(stream.write, chunk))
                    try:
                        await asyncio.shield(write)
                    except asyncio.CancelledError:
                        await asyncio.gather(write, return_exceptions=True)
                        raise
        finally:
            self._speaking(False)
