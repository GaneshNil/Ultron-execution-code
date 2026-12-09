"""In-process ASGI traffic, synthetic origins, no listeners, devices or cloud calls."""
import asyncio
import json
from contextlib import asynccontextmanager
from hashlib import sha256
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

import httpx
from fastapi import WebSocketDisconnect

from core.conversation import phone_conversation
from core.workspace import MAX_FILE, Workspace
from dashboard.server import COOKIE, DashboardServer


class DashboardTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.issuer = object()
        self.now = 1000
        self.workspace = Workspace(":memory:")
        self.addCleanup(self.workspace.close)
        self.stopped = False
        self.s = DashboardServer(self.workspace, issuer=self.issuer, clock=lambda: self.now,
            stopped=lambda: self.stopped, review=AsyncMock(return_value=True))
        self.c = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.s.app),
                                   base_url=self.s.origin, headers={"Origin": self.s.origin})
        self.addAsyncCleanup(self.c.aclose)
        self.addAsyncCleanup(self.s.revoke)

    async def pair(self, caps=("status",)):
        code = self.s.new_key(caps,authority=self.issuer)
        response = await self.c.post("/login", json={"pin": code})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.c.headers["X-Ultron-Session"] = response.json()["proof"]
        return self.c.cookies[COOKIE]

    @asynccontextmanager
    async def socket(self, path, *, token="", origin=None):
        q, events = asyncio.Queue(), asyncio.Queue()
        scope = {"type":"websocket", "asgi":{"version":"3.0"}, "scheme":"ws",
                 "path":path, "raw_path":path.encode(), "query_string":b"",
                 "client":("127.0.0.1",12345), "server":("127.0.0.1",8000),
                 "headers":[(b"host", b"127.0.0.1:8000"), (b"origin",(origin or self.s.origin).encode()),
                            (b"cookie",(COOKIE + "=" + token).encode())], "subprotocols":["ultron-v1",self.c.headers.get("X-Ultron-Session","missing")]}
        await q.put({"type":"websocket.connect"})
        task = asyncio.create_task(self.s.app(scope, q.get, events.put))
        try:
            yield q, events
        finally:
            await q.put({"type":"websocket.disconnect", "code":1000})
            await asyncio.wait_for(task, 1)

    async def test_public_pages_never_issue_session(self):
        for path in ("/", "/login"):
            response = await self.c.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("set-cookie", response.headers)
            self.assertIn("no-store", response.headers["cache-control"])
        self.assertFalse(self.s.devices)
        with self.assertRaises(PermissionError):
            self.s.new_key()

    async def test_sensitive_routes_require_auth_including_download_and_restore(self):
        for method, path in [("POST","/api/command"), ("GET","/api/session"), ("POST","/api/upload"),
                             ("GET","/api/files"), ("GET","/uploads/sample.txt"), ("POST","/api/device-login")]:
            with self.subTest(path=path):
                self.assertEqual((await self.c.request(method, path)).status_code, 401)
        for method, path in [("POST","/api/wake"), ("GET","/auto-login"), ("POST","/api/revoke-devices"),
                             ("GET","/openapi.json")]:
            self.assertEqual((await self.c.request(method, path)).status_code, 404)

    async def test_challenge_replay_expiration_and_old_challenge(self):
        old = self.s.new_key(authority=self.issuer)
        self.now += 91
        self.assertEqual((await self.c.post("/login",json={"pin":old})).status_code,401)
        pin = self.s.new_key(authority=self.issuer)
        response = await self.c.post("/login",json={"pin":pin})
        self.assertIn("httponly",response.headers["set-cookie"].lower())
        self.assertIn("samesite=strict",response.headers["set-cookie"].lower())
        self.assertEqual((await self.c.post("/login",json={"pin":pin})).status_code,401)
        self.assertEqual(len(self.s.devices),1)

    async def test_global_pin_throttle_and_cooldown(self):
        code = self.s.new_key(authority=self.issuer)
        for _ in range(5):
            self.assertEqual((await self.c.post("/login",json={"pin":"invalid"})).status_code,401)
        self.assertEqual((await self.c.post("/login",json={"pin":code})).status_code,429)
        self.now += 61
        self.assertEqual((await self.c.post("/login",json={"pin":code})).status_code,401)
        await self.pair()

    async def test_schema_origin_host_and_query(self):
        for origin in ("null", "https://untrusted.invalid"):
            self.assertEqual((await self.c.post("/login", headers={"Origin":origin},json={"pin":"0"})).status_code,403)
        self.assertEqual((await self.c.get("/",headers={"Host":"untrusted.invalid"})).status_code,403)
        self.assertEqual((await self.c.get("/api/session?token=inert")).status_code,403)
        self.assertEqual((await self.c.post("/login",json={"pin":"0","scopes":["files"]})).status_code,422)
        self.assertEqual((await self.c.post("/login",content=b"x"*9000,
                         headers={"Content-Type":"application/json"})).status_code,413)

    async def test_restore_idle_and_absolute_expiry(self):
        token = await self.pair()
        self.assertEqual((await self.c.post("/api/device-login")).status_code,200)
        self.assertEqual(self.c.cookies[COOKIE],token)
        self.now += 300
        self.assertEqual((await self.c.get("/api/session")).status_code,401)
        await self.pair()
        for _ in range(17):
            self.now += 200
            self.assertEqual((await self.c.get("/api/session")).status_code,200)
        self.now += 200
        self.assertEqual((await self.c.get("/api/session")).status_code,401)

    async def test_cookie_alone_cannot_cross_loopback_ports(self):
        token = await self.pair()
        del self.c.headers["X-Ultron-Session"]
        self.assertEqual((await self.c.get("/api/session")).status_code,401)
        async with self.socket("/ws",token=token) as (_, events):
            self.assertEqual((await events.get())["type"],"websocket.close")

    async def test_websockets_default_deny(self):
        for path in ("/ws", "/ws/phone-audio"):
            async with self.socket(path) as (_, events):
                self.assertEqual((await events.get())["type"], "websocket.close")
        token = await self.pair()
        async with self.socket("/ws",token=token,origin="https://untrusted.invalid") as (_, events):
            self.assertEqual((await events.get())["type"], "websocket.close")
        async with self.socket("/ws/phone-audio",token=token) as (_, events):
            self.assertEqual((await events.get())["type"], "websocket.close")

    async def test_active_socket_revoked_and_reconnect_refused(self):
        token = await self.pair()
        async with self.socket("/ws",token=token) as (_, events):
            self.assertEqual((await events.get())["type"],"websocket.accept")
            await self.s.broadcast({"type":"log","text":"synthetic-private"})
            self.assertTrue(events.empty())
            await self.s.broadcast({"type":"state","state":"MUTED"})
            self.assertEqual(json.loads((await events.get())["text"])["state"],"MUTED")
            await self.s.revoke(self.s.devices[token].id)
            self.assertEqual((await events.get())["code"],1008)
        async with self.socket("/ws",token=token) as (_, events):
            self.assertEqual((await events.get())["type"],"websocket.close")
        self.assertEqual((await self.c.post("/api/device-login")).status_code,401)

    async def test_workflow_progress_replays_only_sanitized_values_to_status_socket(self):
        progress = {"type": "workflow", "state": "awaiting_approval", "finished": 0, "total": 2}
        await self.s.broadcast({**progress, "objective": "private objective", "id": "private-id"})
        for invalid in ({"state": []}, {"state": "private state"}, {"finished": True}, {"total": 0},
                        {"total": 13}, {"finished": 3}, {"finished": -1}, {"total": 2.0}):
            await self.s.broadcast({**progress, **invalid})
        token = await self.pair(("files",))
        async with self.socket("/ws", token=token) as (_, events):
            self.assertEqual((await events.get())["type"], "websocket.close")
        token = await self.pair()
        async with self.socket("/ws", token=token) as (q, events):
            self.assertEqual((await events.get())["type"], "websocket.accept")
            self.assertEqual(json.loads((await events.get())["text"]), progress)
            updated = {**progress, "state": "running", "finished": 1}
            await self.s.broadcast({**updated, "text": "fixture contents"})
            self.assertEqual(json.loads((await events.get())["text"]), updated)
            await q.put({"type": "websocket.receive", "text": json.dumps({**updated, "state": "completed"})})
            self.assertEqual((await events.get())["type"], "websocket.close")
        async with self.socket("/ws", token=token) as (_, events):
            self.assertEqual((await events.get())["type"], "websocket.accept")
            self.assertEqual(json.loads((await events.get())["text"]), updated)

    async def test_status_delivery_does_not_wait_for_another_device(self):
        release = asyncio.Event()
        received = asyncio.Event()

        async def departing_device(payload):
            await release.wait()
            raise WebSocketDisconnect()

        async def healthy_device(payload):
            received.set()

        slow = await self.pair()
        self.s.devices[slow].sockets["status"] = SimpleNamespace(
            send_json=departing_device, close=AsyncMock())
        fast = await self.pair()
        self.s.devices[fast].sockets["status"] = SimpleNamespace(
            send_json=healthy_device, close=AsyncMock())
        delivery = asyncio.create_task(self.s.broadcast({"type": "state", "state": "LISTENING"}))
        try:
            await asyncio.wait_for(received.wait(), .5)
        finally:
            release.set()
            await delivery

    async def test_expired_socket_cannot_enqueue(self):
        token = await self.pair(("status","chat"))
        async with self.socket("/ws",token=token) as (q, events):
            await events.get()
            self.now += 301
            await q.put({"type":"websocket.receive","text":'{"type":"command","text":"hello"}'})
            self.assertEqual((await events.get())["type"],"websocket.close")
            self.assertTrue(self.s.devices[token].queue.empty())

    async def test_text_and_audio_use_device_worker_and_cancellation(self):
        seen = asyncio.Queue()
        cancelled = asyncio.Event()
        async def relay(next_item, reply):
            try:
                while True:
                    await seen.put(await next_item())
            finally:
                cancelled.set()
        self.s.conversation = relay
        token = await self.pair(("chat","microphone","status"))
        response = await self.c.post("/api/command",json={"text":"synthetic command"})
        self.assertEqual(response.status_code,200)
        self.assertEqual(await seen.get(), ("chat","synthetic command"))
        async with self.socket("/ws/phone-audio",token=token) as (q, events):
            self.assertEqual((await events.get())["type"],"websocket.accept")
            await q.put({"type":"websocket.receive","bytes":b"\x00\x00"})
            self.assertEqual(await seen.get(), ("microphone",b"\x00\x00"))
            await q.put({"type":"websocket.receive","bytes":b"odd"})
            self.assertEqual((await events.get())["type"],"websocket.close")
        await self.s.revoke()
        self.assertTrue(cancelled.is_set())

    async def test_mic_disconnect_discards_unsent_pcm_and_ends_stream_before_reconnect(self):
        first_frame = asyncio.Event()
        resume = asyncio.Event()
        seen = asyncio.Queue()

        async def send_pcm(*, media):
            await seen.put(("microphone", media["data"]))
            if not first_frame.is_set():
                first_frame.set()
                await resume.wait()

        @asynccontextmanager
        async def connect():
            incoming = asyncio.Queue()

            async def read_from_provider():
                while True:
                    yield await incoming.get()

            yield SimpleNamespace(
                send_realtime_input=send_pcm, receive=read_from_provider,
                end_audio=AsyncMock(side_effect=lambda: seen.put_nowait(("microphone_end", None))),
                send_client_content=AsyncMock(side_effect=lambda **kwargs: seen.put_nowait(
                    ("chat", kwargs["turns"]["parts"][0]["text"]))),
            )

        async def relay(next_item, reply):
            await phone_conversation(SimpleNamespace(phone=connect), next_item, reply)

        self.s.conversation = relay
        token = await self.pair(("microphone", "chat", "status"))
        async with self.socket("/ws/phone-audio", token=token) as (read, events):
            self.assertEqual((await events.get())["type"], "websocket.accept")
            await read.put({"type": "websocket.receive", "bytes": b"\x00\x00"})
            await asyncio.wait_for(first_frame.wait(), 1)
            await read.put({"type": "websocket.receive", "bytes": b"\x01\x01"})
        response = await self.c.post("/api/command", json={"text": "fresh chat"})
        self.assertEqual(response.status_code, 200)
        async with self.socket("/ws/phone-audio", token=token) as (read, events):
            self.assertEqual((await events.get())["type"], "websocket.accept")
            await read.put({"type": "websocket.receive", "bytes": b"\x02\x02"})
            resume.set()
            self.assertEqual(await asyncio.wait_for(seen.get(), 1), ("microphone", b"\x00\x00"))
            self.assertEqual(await asyncio.wait_for(seen.get(), 1), ("microphone_end", None))
            self.assertEqual(await asyncio.wait_for(seen.get(), 1), ("chat", "fresh chat"))
            self.assertEqual(await asyncio.wait_for(seen.get(), 1), ("microphone", b"\x02\x02"))

    async def test_failed_phone_worker_does_not_replay_queued_chat(self):
        entered = asyncio.Event()
        fail = asyncio.Event()
        seen = asyncio.Queue()

        async def failing(next_item, reply):
            await seen.put(await next_item())
            entered.set()
            await fail.wait()
            raise OSError("synthetic connection loss")

        self.s.conversation = failing
        token = await self.pair(("status", "chat"))
        await self.c.post("/api/command", json={"text": "first chat"})
        await asyncio.wait_for(entered.wait(), 1)
        await self.c.post("/api/command", json={"text": "stale chat"})
        fail.set()
        await asyncio.wait_for(self.s.devices[token].worker, 1)
        self.assertEqual(await seen.get(), ("chat", "first chat"))

        async def recovered(next_item, reply):
            await seen.put(await next_item())

        self.s.conversation = recovered
        await self.c.post("/api/command", json={"text": "fresh chat"})
        self.assertEqual(await asyncio.wait_for(seen.get(), 1), ("chat", "fresh chat"))

    async def test_device_capabilities_body_limits_and_throttle(self):
        await self.pair()
        self.assertEqual((await self.c.post("/api/command",json={"text":"test"})).status_code,401)
        self.assertEqual((await self.c.get("/api/files")).status_code,401)
        self.s.conversation = AsyncMock()
        await self.pair(("chat",))
        for _ in range(6):
            self.assertEqual((await self.c.post("/api/command",json={"text":"test"})).status_code,200)
        self.assertEqual((await self.c.post("/api/command",json={"text":"test"})).status_code,429)

    async def test_upload_integrity_quota_and_device_ownership(self):
        await self.pair(("files",))
        name = {"X-Filename":"example.txt"}
        blob = b"synthetic only"
        self.assertEqual((await self.c.post("/api/upload",headers=name,content=blob)).status_code,200)
        self.assertIn(sha256(blob).hexdigest(),self.s.review.await_args.args[0])
        self.assertEqual((await self.c.post("/api/upload",headers=name,content=b"replacement")).status_code,409)
        result = await self.c.get("/uploads/example.txt")
        self.assertEqual(result.content,blob)
        self.assertIn("attachment",result.headers["content-disposition"])
        self.assertEqual((await self.c.post("/api/upload",headers=name,content=b"0"*(MAX_FILE+1))).status_code,413)
        self.assertEqual((await self.c.post("/api/upload",headers={"X-Filename":"bad/name"})).status_code,422)
        await self.pair(("files",))
        self.assertEqual((await self.c.get("/api/files")).json(),{"files":[]})
        self.assertEqual((await self.c.get("/uploads/example.txt")).status_code,404)

    async def test_empty_file_requires_review_and_round_trips_for_its_device(self):
        await self.pair(("files",))
        self.s.review.return_value = False
        denied = await self.c.post("/api/upload", headers={"X-Filename": "empty.txt"}, content=b"")
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(self.workspace.list(), [])

        self.s.review.return_value = True
        response = await self.c.post("/api/upload", headers={"X-Filename": "empty.txt"}, content=b"")
        self.assertEqual(response.json(), {"ok": True, "name": "empty.txt", "size": 0})
        self.assertIn("0 bytes", self.s.review.await_args.args[0])
        self.assertIn(sha256(b"").hexdigest(), self.s.review.await_args.args[0])
        download = await self.c.get("/uploads/empty.txt")
        self.assertEqual((download.status_code, download.content), (200, b""))
        await self.pair(("files",))
        self.assertEqual((await self.c.get("/uploads/empty.txt")).status_code, 404)

    async def test_revocation_or_stop_during_review_blocks_commit(self):
        await self.pair(("files",))
        async def revoke(preview):
            await self.s.revoke()
            return True
        self.s.review = revoke
        result = await self.c.post("/api/upload",headers={"X-Filename":"doc.txt"},content=b"inert")
        self.assertEqual(result.status_code,401)
        self.assertEqual(self.workspace.list(),[])
        self.stopped = True
        self.assertEqual((await self.c.get("/")).status_code,403)
        with self.assertRaises(PermissionError):
            self.s.new_key(authority=self.issuer)

    async def test_lan_enforces_tls_and_pinned_peer_even_with_forward_headers(self):
        lan = DashboardServer(issuer=self.issuer,host="192.168.5.2",peer="192.168.5.3")
        for scheme,peer,expected in [("http","192.168.5.3",403),("https","192.168.5.4",403),
                                     ("https","192.168.5.3",200)]:
            async with httpx.AsyncClient(base_url=scheme+"://192.168.5.2:8000",
                    transport=httpx.ASGITransport(app=lan.app,client=(peer,2000))) as c:
                self.assertEqual((await c.get("/",headers={"X-Forwarded-For":"192.168.5.3"})).status_code,expected)
                if expected == 200:
                    response = await c.post("/login",json={"pin":lan.new_key(authority=self.issuer)},headers={"Origin":lan.origin})
                    self.assertIn("secure",response.headers["set-cookie"].lower())
        for host in ("0.0.0.0","8.8.8.8","localhost","::1"):
            with self.assertRaises(ValueError):
                DashboardServer(host=host,peer="192.168.5.3")
