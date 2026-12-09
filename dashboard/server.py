"""Same-origin dashboard with native-only pairing, revocation and transfer approval."""
import asyncio
import json
import secrets
import socket
import time
from collections import deque
from contextlib import nullcontext
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, Response

from core.policy import audit
from core.workflows import MAX_STEPS
from core.workspace import MAX_FILE, filename
from dashboard.transport import private_ipv4, tls_files

STATIC = Path(__file__).parent / "static"
PORT = 8000
MAX_QUEUED_INPUT = 32
CAPS = frozenset({"status", "chat", "microphone", "files"})
WORKFLOW_STATES = frozenset({"awaiting_approval", "running", "paused", "cancelling",
                            "completed", "partially_completed", "failed", "cancelled", "interrupted", "blocked"})
COOKIE = "ultron_session"
CSP = ("default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
       "img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


@dataclass
class Device:
    id: str
    caps: frozenset
    proof: str
    issued: float
    seen: float
    sockets: dict = field(default_factory=dict)
    rates: dict = field(default_factory=dict)
    # Reserve a slot for the server's microphone-end marker.
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(MAX_QUEUED_INPUT + 1))
    worker: asyncio.Task | None = None
    mic_delivered: bool = False
    status_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class DashboardServer:
    # State belongs to one asyncio loop. Native UI submits work onto that loop.
    def __init__(self, workspace=None, *, clock=time.monotonic, stopped=lambda: False,
                 review=None, conversation=None, issuer=None, host="127.0.0.1", peer=None):
        self.host = host if host == "127.0.0.1" else private_ipv4(host)
        self.lan = host != "127.0.0.1"
        self.peer = private_ipv4(peer) if self.lan else "127.0.0.1"
        if self.lan and self.peer == self.host:
            raise ValueError("Select a distinct phone address.")
        self.origin = f"{'https' if self.lan else 'http'}://{self.host}:{PORT}"
        self.clock, self.stopped = clock, stopped
        self.__issuer = issuer if issuer is not None else object()
        self.workspace, self.review, self.conversation = workspace, review, conversation
        self.devices = {}
        self._latest_workflow = None
        self.challenge = None
        self.failures = deque(maxlen=5)
        self.server = None
        self.trust = ""
        self.receiving = 0
        self.requests = deque(maxlen=160)
        self.app = self._build_app()

    def new_key(self, caps=("status",), *, authority=None):
        if authority is not self.__issuer:
            raise PermissionError("Only the desktop can start pairing.")
        caps = frozenset(caps)
        if self.stopped() or not caps or not caps <= CAPS or len(self.devices) >= 8:
            raise PermissionError("Pairing unavailable.")
        pin = f"{secrets.randbelow(1000000):06d}"
        self.challenge = (pin, self.clock() + 90, caps)
        audit("challenge", "hud", "pair", 2)
        return pin

    def _valid(self, token, cap=None, *, touch=False):
        dev = self.devices.get(token)
        now = self.clock()
        if (not dev or self.stopped() or now - dev.issued >= 3600 or now - dev.seen >= 300
                or cap and cap not in dev.caps):
            return None
        if touch:
            dev.seen = now
        return dev

    def _auth(self, req, cap=None):
        token = req.cookies.get(COOKIE, "")
        dev = self._valid(token, cap)
        if not dev or not self._proof(dev, req.headers.get("x-ultron-session", "")):
            audit("deny", "dashboard", "session", 2)
            raise HTTPException(401)
        self._rate(dev, "http", 40, 10)
        dev.seen = self.clock()
        return token

    @staticmethod
    def _proof(dev, value):
        # A loopback cookie alone can be received by another service on the same host.
        return value.isascii() and secrets.compare_digest(dev.proof, value)

    def _pair(self, pin):
        now = self.clock()
        if len(self.failures) == 5 and now - self.failures[0] < 60:
            raise HTTPException(429)
        challenge = self.challenge
        if (self.stopped() or not challenge or now >= challenge[1] or len(self.devices) >= 8
                or not isinstance(pin, str) or not pin.isascii()
                or not secrets.compare_digest(pin, challenge[0])):
            self.failures.append(now)
            if len(self.failures) == 5 and now - self.failures[0] < 60:
                self.challenge = None
            audit("deny", "dashboard", "pair", 2)
            raise HTTPException(401)
        self.challenge = None
        token = secrets.token_urlsafe(32)
        dev = Device(secrets.token_hex(8), challenge[2], secrets.token_urlsafe(24), now, now)
        self.devices[token] = dev
        audit("paired", "dashboard", "pair", 2, dev.id)
        return token

    async def revoke(self, device_id=None):
        if device_id is None:
            self.challenge = None
        removed = [(tok, dev) for tok, dev in self.devices.items()
                   if device_id is None or device_id == dev.id]
        for tok, dev in removed:
            del self.devices[tok]
            if dev.worker:
                dev.worker.cancel()
        for _, dev in removed:
            if dev.worker:
                await asyncio.gather(dev.worker, return_exceptions=True)
            for ws in tuple(dev.sockets.values()):
                try:
                    await ws.close(code=1008)
                except (RuntimeError, OSError):
                    pass
            audit("revoked", "desktop", "session", 2, dev.id)

    def active_devices(self):
        return [(dev.id, sorted(dev.caps)) for tok, dev in self.devices.items() if self._valid(tok)]

    async def _expire(self):
        while True:
            await asyncio.sleep(1)
            for token, dev in list(self.devices.items()):
                if not self._valid(token):
                    await self.revoke(dev.id)

    def _rate(self, dev, name, limit, interval=1):
        now = self.clock()
        times = dev.rates.setdefault(name, deque())
        while times and times[0] <= now - interval:
            times.popleft()
        if len(times) >= limit:
            raise HTTPException(429)
        times.append(now)

    def _boundary(self, req, needs_origin):
        expected_scheme = ("wss" if self.lan else "ws") if req.scope["type"] == "websocket" else ("https" if self.lan else "http")
        return (not self.stopped() and req.client and req.client.host == self.peer
                and req.scope["scheme"] == expected_scheme
                and req.headers.get("host") == self.origin.split("//")[1]
                and (not needs_origin or req.headers.get("origin") == self.origin))

    def _request_allowed(self):
        now = self.clock()
        if len(self.requests) == self.requests.maxlen and now - self.requests[0] < 60:
            return False
        self.requests.append(now)
        return True

    async def _body(self, req, maximum):
        if self.receiving >= 4:
            raise HTTPException(429)
        self.receiving += 1
        try:
            body = bytearray()
            async with asyncio.timeout(10):
                async for chunk in req.stream():
                    if len(body) + len(chunk) > maximum:
                        raise HTTPException(413)
                    body.extend(chunk)
            return bytes(body)
        except TimeoutError:
            raise HTTPException(408) from None
        finally:
            self.receiving -= 1

    async def _json(self, req, fields):
        if req.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise HTTPException(415)
        try:
            data = json.loads(await self._body(req, 8192))
        except (ValueError, RecursionError):
            raise HTTPException(400) from None
        if type(data) is not dict or data.keys() != set(fields):
            raise HTTPException(422)
        return data

    def _enqueue(self, token, cap, value):
        dev = self._valid(token, cap, touch=True)
        if not dev or not self.conversation:
            raise HTTPException(403)
        if cap == "chat":
            if not isinstance(value, str) or not 0 < len(value.strip()) <= 2000:
                raise HTTPException(422)
            self._rate(dev, cap, 6, 10)
        else:
            if type(value) is not bytes or not 0 < len(value) <= 8192 or len(value) % 2:
                raise HTTPException(422)
            self._rate(dev, cap, 60)
        if dev.queue.qsize() >= MAX_QUEUED_INPUT:
            raise HTTPException(429)
        dev.queue.put_nowait((cap, value))
        if dev.worker is None or dev.worker.done():
            dev.worker = asyncio.create_task(self._remote(token, dev))

    async def _remote(self, token, dev):
        async def next_item():
            kind, value = await dev.queue.get()
            cap = "microphone" if kind == "microphone_end" else kind
            if not self._valid(token, cap):
                raise PermissionError()
            if cap == "microphone":
                dev.mic_delivered = kind == "microphone"
            return kind, value

        async def reply(text):
            ws = dev.sockets.get("status")
            if self._valid(token) and ws:
                try:
                    if isinstance(text, bytes):
                        await asyncio.wait_for(ws.send_bytes(text), 2)
                    else:
                        await asyncio.wait_for(ws.send_json({"type": "assistant_response", "text": text[:4000]}), 2)
                except (OSError, RuntimeError, WebSocketDisconnect, TimeoutError):
                    return
        try:
            await self.conversation(next_item, reply)
        except PermissionError:
            return
        except Exception:
            audit("failed", "dashboard", "conversation", 2, dev.id)
            await reply("Conversation unavailable.")
        finally:
            dev.mic_delivered = False
            while not dev.queue.empty():
                dev.queue.get_nowait()

    def _end_microphone(self, token, dev):
        keep = []
        while not dev.queue.empty():
            item = dev.queue.get_nowait()
            if item[0] != "microphone":
                keep.append(item)
        if dev.mic_delivered and self._valid(token, "microphone") and (
                not keep or keep[0][0] != "microphone_end"):
            dev.queue.put_nowait(("microphone_end", None))
        for item in keep:
            dev.queue.put_nowait(item)

    async def broadcast(self, msg):
        # Desktop transcripts and memory never enter a remote conversation.
        state = msg.get("state")
        if msg.get("type") == "telemetry" and all(type(msg.get(k)) in (int,float) and 0 <= msg[k] <= 100 for k in ("cpu","mem")):
            payload = {"type":"telemetry", "cpu":msg["cpu"], "mem":msg["mem"]}
        elif msg.get("type") == "workflow":
            finished, total = msg.get("finished"), msg.get("total")
            if (type(state) is not str or state not in WORKFLOW_STATES or type(finished) is not int
                    or type(total) is not int or not 0 <= finished <= total or not 1 <= total <= MAX_STEPS):
                return
            payload = {"type": "workflow", "state": state, "finished": finished, "total": total}
            self._latest_workflow = payload
        elif msg.get("type") not in ("state", "status") or state not in {
                "LISTENING", "MUTED", "SPEAKING", "THINKING", "active", "sleeping", "SLEEPING"}:
            return
        else:
            payload = {"type": "state", "state": state}
        async with asyncio.TaskGroup() as deliveries:
            for token, dev in self.devices.items():
                if ws := dev.sockets.get("status"):
                    deliveries.create_task(self._send_status(token, ws, payload))

    async def _send_status(self, token, ws, payload):
        dev = self._valid(token, "status")
        if dev is None or dev.sockets.get("status") is not ws:
            return
        try:
            async with asyncio.timeout(1):
                async with dev.status_lock:
                    if (self._valid(token, "status") is dev and dev.sockets.get("status") is ws
                            and (payload["type"] != "workflow" or self._latest_workflow is payload)):
                        await ws.send_json(payload)
        except (OSError, RuntimeError, WebSocketDisconnect, TimeoutError):
            pass

    async def _socket(self, ws, cap):
        token = ws.cookies.get(COOKIE, "")
        dev = self._valid(token, cap)
        offers = ws.scope.get("subprotocols", [])
        if (not self._boundary(ws, True) or not self._request_allowed() or ws.url.query or not dev or cap in dev.sockets
                or len(offers) != 2 or offers[0] != "ultron-v1" or not self._proof(dev, offers[1])):
            audit("deny", "dashboard", "socket", 2)
            await ws.close(code=1008)
            return
        dev.sockets[cap] = ws
        try:
            await ws.accept(subprotocol="ultron-v1")
            if cap == "status" and self._latest_workflow:
                await self._send_status(token, ws, self._latest_workflow)
            while True:
                msg = await ws.receive()
                if msg["type"] == "websocket.disconnect":
                    break
                if not self._valid(token, cap):
                    raise HTTPException(401)
                if cap == "microphone":
                    self._enqueue(token, cap, msg.get("bytes"))
                else:
                    raw = msg.get("text")
                    if not raw or len(raw) > 8192:
                        raise HTTPException(422)
                    data = json.loads(raw)
                    if type(data) is not dict or data.keys() != {"type", "text"} or data["type"] != "command":
                        raise HTTPException(422)
                    self._enqueue(token, "chat", data["text"])
        except (HTTPException, ValueError, RecursionError):
            await ws.close(code=1008)
        except (WebSocketDisconnect, RuntimeError, OSError):
            pass
        finally:
            dev.sockets.pop(cap, None)
            if cap == "microphone":
                self._end_microphone(token, dev)

    def _build_app(self):
        app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

        @app.middleware("http")
        async def boundary(req, call_next):
            needs_origin = req.method not in ("GET", "HEAD")
            if not self._boundary(req, needs_origin) or req.url.query:
                response = Response(status_code=403)
            elif not self._request_allowed():
                response = Response(status_code=429)
            else:
                response = await call_next(req)
            response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff", "Content-Security-Policy": CSP,
                "Permissions-Policy": "camera=(), display-capture=(), microphone=(self)"})
            return response

        @app.get("/app.js")
        @app.get("/login.js")
        async def script(req: Request):
            return Response((STATIC / req.url.path[1:]).read_bytes(), media_type="text/javascript")

        @app.get("/")
        @app.get("/login")
        async def index(req: Request):
            page = "app.html" if req.url.path == "/" and self._valid(req.cookies.get(COOKIE)) else "login.html"
            return HTMLResponse((STATIC / page).read_text(encoding="utf8"))

        @app.post("/login")
        async def pair(req: Request):
            token = self._pair((await self._json(req, ("pin",)))["pin"])
            response = JSONResponse({"ok": True, "proof": self.devices[token].proof})
            response.set_cookie(COOKIE, token, httponly=True, secure=self.lan, samesite="strict",
                                max_age=3600, path="/")
            return response

        @app.post("/api/device-login")
        async def restore(req: Request):
            self._auth(req)
            return {"ok": True}

        @app.post("/api/command")
        async def command(req: Request):
            token = self._auth(req, "chat")
            body = await self._json(req, ("text",))
            self._enqueue(token, "chat", body["text"])
            return {"ok": True}

        @app.get("/api/session")
        async def session(req: Request):
            token = self._auth(req)
            return {"capabilities": sorted(self.devices[token].caps)}

        @app.post("/api/upload")
        async def upload(req: Request):
            token = self._auth(req, "files")
            dev = self.devices[token]
            self._rate(dev, "transfer", 4, 60)
            if not self.workspace or not self.review:
                raise HTTPException(503)
            try:
                name = filename(req.headers.get("x-filename"))
            except ValueError:
                raise HTTPException(422) from None
            blob = await self._body(req, MAX_FILE)
            if not self._valid(token, "files"):
                raise HTTPException(401)
            digest = sha256(blob).hexdigest()
            preview = f"Receive from device {dev.id}\nFile {name}\n{len(blob)} bytes\nSHA-256 {digest}"
            try:
                approved = await asyncio.wait_for(self.review(preview), 42)
            except TimeoutError:
                approved = False
            if not approved:
                raise HTTPException(403)
            if not self._valid(token, "files"):
                raise HTTPException(401)
            try:
                self.workspace.add(dev.id, name, blob)
            except ValueError:
                raise HTTPException(409) from None
            audit("received", "dashboard", "upload", 3, dev.id)
            return {"ok": True, "name": name, "size": len(blob)}

        @app.get("/api/files")
        async def files(req: Request):
            dev = self.devices[self._auth(req, "files")]
            if not self.workspace:
                raise HTTPException(503)
            return {"files": [{"name": n, "size": s} for _, n, s in self.workspace.list(dev.id)]}

        @app.get("/uploads/{name}")
        async def download(req: Request, name: str):
            dev = self.devices[self._auth(req, "files")]
            self._rate(dev, "download", 8, 60)
            if not self.workspace:
                raise HTTPException(503)
            try:
                data = self.workspace.read(dev.id, name)
            except (ValueError, FileNotFoundError):
                raise HTTPException(404) from None
            audit("downloaded", "dashboard", "download", 2, dev.id)
            return Response(data, media_type="application/octet-stream",
                            headers={"Content-Disposition": f'attachment; filename="{name}"'})

        @app.websocket("/ws")
        async def events(websocket: WebSocket):
            await self._socket(websocket, "status")

        @app.websocket("/ws/phone-audio")
        async def audio(websocket: WebSocket):
            await self._socket(websocket, "microphone")

        return app

    async def serve(self):
        with (tls_files(self.host) if self.lan else nullcontext(({}, ""))) as (tls, self.trust):
            cfg = uvicorn.Config(self.app, host=self.host, port=PORT, access_log=False, log_level="warning",
                                 proxy_headers=False, ws_max_size=16384, ws_max_queue=4,
                                 ws_per_message_deflate=False, limit_concurrency=24, **tls)
            self.server = uvicorn.Server(cfg)
            expiry = asyncio.create_task(self._expire())
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    else:
                        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    listener.bind((self.host, PORT))
                    listener.listen(24)
                    await self.server.serve(sockets=[listener])
            finally:
                expiry.cancel()
                await asyncio.gather(expiry, return_exceptions=True)
                await self.revoke()
