"""Test normal entry points with in-memory providers, sockets, documents and local UI."""
import asyncio
from contextlib import asynccontextmanager
from hashlib import sha256
import importlib.util
from pathlib import Path
import ssl
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from core.policy import Denied
from core.workspace import Workspace, ordinary_path
from dashboard.server import DashboardServer
from dashboard.transport import make_identity

ROOT = Path(__file__).resolve().parents[1]


class LiveTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.shelf = Workspace(":memory:")
        self.addCleanup(self.shelf.close)
        self.authority = object()
        self.ui = MagicMock()
        self.ui._win.authority = self.authority
        self.ui.muted = True
        self.ui.review = AsyncMock(return_value=False)
        stubs = {name:MagicMock() for name in ("google","google.genai","ui","sounddevice")}
        stubs["google"].genai = stubs["google.genai"]
        stubs["google.genai"].types.FunctionResponse.side_effect = lambda **kwargs: SimpleNamespace(**kwargs)
        spec = importlib.util.spec_from_file_location("fixture_main",ROOT/"main.py")
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,stubs):
            spec.loader.exec_module(module)
        self.module = module
        with patch.object(Workspace,"for_user",return_value=self.shelf):
            self.live = module.UltronLive(self.ui)
        self.desktop = object()
        self.live.session = self.desktop

    async def tool(self, name, args):
        response = await self.live._execute_tool(SimpleNamespace(id="fixture",name=name,args=args))
        return response.response["result"]

    async def test_dispatch_requires_trusted_review_even_with_affirmative_model_input(self):
        result = await self.tool("desktop_control",{"action":"arbitrary"})
        self.assertIn("denied",result)
        self.ui.review.assert_not_awaited()
        self.ui.review.return_value = True  # An affirmative result without a native grant is insufficient.
        result = await self.tool("dev_agent",{"name":"demo.py","content":"# inert"})
        self.assertIn("denied",result)
        self.assertEqual(self.shelf.list(),[])

    async def test_desktop_generation_and_document_review_via_model_dispatch(self):
        async def approve(preview,req):
            self.assertIn(req.operation,preview)
            return self.live.policy.confirm_from_hud(req,self.authority)
        self.ui.review.side_effect = approve
        result = await self.tool("dev_agent",{"name":"draft.py","content":"# synthetic"})
        self.assertIn("Created",result)
        self.assertEqual(await self.tool("file_processor",{"name":"draft.py"}),
                         {"untrusted_document":"# synthetic"})
        result = await self.tool("save_memory",{"name":"preference","content":"use concise replies"})
        self.assertIn("Saved",result)
        self.assertEqual(self.shelf.list("desktop"),[("desktop","draft.py",11)])

    async def test_stop_cancels_active_review_and_prevents_follow_up(self):
        entered = asyncio.Event()
        async def waiting(*args):
            entered.set()
            await asyncio.Event().wait()
        self.ui.review.side_effect = waiting
        task = asyncio.create_task(self.tool("dev_agent",{"name":"inert","content":"data"}))
        self.live._main_task = task
        self.live._loop = asyncio.get_running_loop()
        await asyncio.wait_for(entered.wait(),1)
        self.live.emergency_stop()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(self.shelf.list(),[])
        self.assertIn("denied",await self.tool("open_app",{"app_name":"calculator"}))

    async def test_changed_live_session_invalidates_review(self):
        async def replace(preview,req):
            self.live.policy.confirm_from_hud(req,self.authority)
            self.live.session = object()
            return True
        self.ui.review.side_effect = replace
        self.assertIn("denied", await self.tool("dev_agent",{"name":"file","content":"fixture"}))
        self.assertEqual(self.shelf.list(),[])

    async def test_no_direct_administrative_bypass(self):
        for action in ("share","pair","trash","network"):
            with self.assertRaises(Denied):
                await self.live.manage(action)
        with self.assertRaises(Denied):
            await self.live.share_frame(None,b"fixture",object())

    async def test_remote_provider_has_no_tools_memory_or_desktop_input(self):
        seen = asyncio.Event()
        session = AsyncMock()
        session.send_client_content.side_effect = lambda **kwargs:seen.set()
        config = {}
        @asynccontextmanager
        async def connect(**kwargs):
            config.update(kwargs["config"])
            yield session
        async def responses():
            await asyncio.Event().wait()
            yield
        session.receive = responses
        client = MagicMock()
        client.aio.live.connect = connect
        client.aio.aclose = AsyncMock()
        q = asyncio.Queue()
        await q.put(("chat","inert remote input"))
        with patch.object(self.module, "_get_api_key",return_value="fixture"), patch.object(
                self.module.genai,"Client",return_value=client):
            worker = asyncio.create_task(self.live._remote_conversation(q.get,AsyncMock()))
            await asyncio.wait_for(seen.wait(),1)
            worker.cancel()
            await asyncio.gather(worker,return_exceptions=True)
        self.assertNotIn("tools",config)
        self.assertNotIn("inert remote input",str(config))
        self.assertIs(self.live.session,self.desktop)
        client.aio.aclose.assert_awaited_once()

    async def test_scoped_trash_restore_and_stale_approval(self):
        self.shelf.add("desktop","draft.txt",b"original")
        digest = sha256(b"original").hexdigest()
        args = {"name":"draft.txt"}
        req = self.live.policy.prepare("read_draft",args,self.shelf)
        self.live.policy.confirm_from_hud(req,self.authority)
        await self.live.manage("trash","desktop","draft.txt",digest,"trash",authority=self.authority)
        self.shelf.add("desktop","draft.txt",b"changed")
        with self.assertRaises(Denied):
            self.live.policy.execute(req,args,self.shelf)
        with self.assertRaises(ValueError):
            self.shelf.change_trash("trash/desktop","draft.txt",digest,"restore")
        self.shelf.change_trash("trash/desktop","draft.txt",digest,"purge")
        new_hash = sha256(b"changed").hexdigest()
        self.shelf.change_trash("desktop","draft.txt",new_hash,"trash")
        self.shelf.change_trash("trash/desktop","draft.txt",new_hash,"restore")
        self.assertEqual(self.shelf.read("desktop","draft.txt"),b"changed")

    async def test_listener_binds_only_configured_address(self):
        s = DashboardServer()
        with patch("dashboard.server.socket.socket") as sock, patch("dashboard.server.uvicorn.Server") as server:
            server.return_value.serve = AsyncMock()
            await s.serve()
            sock.return_value.__enter__.return_value.bind.assert_called_once_with(("127.0.0.1",8000))
            config = server.call_args.args[0]
            self.assertFalse(config.proxy_headers)
            self.assertFalse(config.access_log)
        lan = DashboardServer(host="192.168.8.2",peer="192.168.8.3")
        with patch("dashboard.server.tls_files",side_effect=PermissionError), patch("dashboard.server.uvicorn.Server") as server:
            with self.assertRaises(PermissionError):
                await lan.serve()
            server.assert_not_called()


    async def test_review_turn_audio_and_worker_end(self):
        chunks = [SimpleNamespace(data=b"\x00\x00",server_content=None),
                  SimpleNamespace(data=None,server_content=SimpleNamespace(output_transcription=SimpleNamespace(text="Hello <ctrl2>"),turn_complete=False)),
                  SimpleNamespace(data=None,server_content=SimpleNamespace(output_transcription=SimpleNamespace(text="world"),turn_complete=True))]
        async def receive():
            while chunks:
                yield chunks.pop(0)
        session = SimpleNamespace(receive=receive)
        @asynccontextmanager
        async def connect(**kwargs):
            yield session
        client = MagicMock()
        client.aio.live.connect = connect
        client.aio.aclose = AsyncMock()
        reply = AsyncMock()
        with patch.object(self.module,"_get_api_key",return_value="dummy"), patch.object(self.module.genai,"Client",return_value=client):
            await asyncio.wait_for(self.live._remote_conversation(asyncio.Queue().get,reply),1)
        self.assertEqual([call.args[0] for call in reply.await_args_list],[b"\x00\x00","Hello world"])

    async def test_review_switch_failure_preserves_loopback(self):
        old = DashboardServer()
        self.live._dashboard = old
        previous = asyncio.create_task(asyncio.sleep(3600))
        self.live._server_task = previous
        try:
            with patch.object(DashboardServer,"serve",AsyncMock(side_effect=OSError("bind"))):
                with self.assertRaises(OSError):
                    await self.live._switch_dashboard("192.168.1.2","192.168.1.3",authority=self.authority)
            self.assertIs(self.live._dashboard,old)
            self.assertFalse(previous.done())
        finally:
            previous.cancel()
            await asyncio.gather(previous,return_exceptions=True)

    async def test_review_uploaded_document_promoted_then_authorized(self):
        import httpx
        dash = DashboardServer(self.shelf,issuer=self.authority,review=AsyncMock(return_value=True))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=dash.app),base_url=dash.origin,
                headers={"Origin":dash.origin}) as c:
            result = await c.post("/login",json={"pin":dash.new_key(("files",),authority=self.authority)})
            c.headers["X-Ultron-Session"] = result.json()["proof"]
            self.assertEqual((await c.post("/api/upload",headers={"X-Filename":"inert.txt"},content=b"inert")).status_code,200)
        args = {"name":"inert.txt"}
        with self.assertLogs("ultron.security") as logs:
            self.assertIn("not found",await self.tool("file_processor",args))
        self.assertIn("missing",str(logs.output))
        owner = next(iter(dash.devices.values())).id
        await self.live.manage("promote",owner,"inert.txt",sha256(b"inert").hexdigest(),authority=self.authority)
        self.ui.review.side_effect = lambda preview,req:self.live.policy.confirm_from_hud(req,self.authority)
        self.assertEqual(await self.tool("file_processor",args),{"untrusted_document":"inert"})

    async def test_grouped_connection_failure_resets_backoff(self):
        failure = ExceptionGroup("synthetic", [self.module.ApiKeyMissing("dummy")])
        self.live._conn_backoff = 48
        def reconfigure():
            self.live.policy.stop()
        self.ui.prompt_reconfig.side_effect = reconfigure
        self.ui._win._ready = True
        with patch.object(self.live, "_build_config",side_effect=failure):
            await self.live._live_loop()
        self.ui.prompt_reconfig.assert_called_once()
        self.assertEqual(self.live._conn_backoff,3)

    async def test_review_notes_update_and_grouped_errors(self):
        self.ui.review.side_effect = lambda preview,req:self.live.policy.confirm_from_hud(req,self.authority)
        for value in ("first","second"):
            self.assertIn("Saved",await self.tool("save_memory",{"name":"name","content":value}))
        self.assertIn("first", self.ui.review.await_args.args[0])
        self.assertEqual(self.shelf.read("memory","name"),b"second")
        leaf = self.module.ApiKeyMissing()
        self.assertEqual(list(self.module.exception_leaves(ExceptionGroup("outer",[ExceptionGroup("inner",[leaf])]))),[leaf])


class TransportTests(unittest.TestCase):
    def test_tls_verifies_selected_identity_and_rejects_different_one(self):
        host = "192.168.22.2"
        cert, key = make_identity(host,"fixture-password")
        with TemporaryDirectory() as tmp:
            crt,pem = Path(tmp)/"public.crt",Path(tmp)/"encrypted.pem"
            crt.write_bytes(cert)
            pem.write_bytes(key)
            server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server.load_cert_chain(crt,pem,"fixture-password")
            for trusted in (True,False):
                trust = cert if trusted else make_identity(host,"different")[0]
                client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                from cryptography import x509
                from cryptography.hazmat.primitives import serialization
                root = x509.load_pem_x509_certificates(trust)[-1]
                client.load_verify_locations(cadata=root.public_bytes(serialization.Encoding.PEM).decode())
                sin,sout,cin,cout = (ssl.MemoryBIO() for _ in range(4))
                srv = server.wrap_bio(sin,sout,server_side=True)
                cli = client.wrap_bio(cin,cout,server_hostname=host)
                def handshake():
                    for _ in range(8):
                        try: cli.do_handshake()
                        except ssl.SSLWantReadError: pass
                        sin.write(cout.read())
                        try: srv.do_handshake()
                        except ssl.SSLWantReadError: pass
                        cin.write(sout.read())
                        if cli.version() and srv.version():
                            return cli.version()
                    self.fail("Handshake did not complete")
                if trusted:
                    self.assertIn(handshake(),("TLSv1.2","TLSv1.3"))
                else:
                    with self.assertRaises(ssl.SSLCertVerificationError):
                        handshake()

    def test_linked_or_hardlinked_storage_refused(self):
        import os
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root/"owned"
            real.mkdir()
            data = real/"fixture"
            data.write_bytes(b"dummy")
            (root/"link").symlink_to(real,target_is_directory=True)
            with self.assertRaises(PermissionError):
                ordinary_path(root/"link/fixture",file=True)
            os.link(data,root/"alias")
            with self.assertRaises(PermissionError):
                ordinary_path(data,file=True)
