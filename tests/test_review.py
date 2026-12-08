import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx

import wake_service
from core.policy import LOG, Denied, Policy, configure_audit
from dashboard.server import DashboardServer
from memory import config_manager as cfg
from memory import memory_manager
from memory.contracts import LocalMemory
from utils import env


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_closed_status_socket_during_failure(self):
        issuer = object()
        s = DashboardServer(issuer=issuer,conversation=AsyncMock(side_effect=OSError))
        token = s._pair(s.new_key(authority=issuer))
        dev = s.devices[token]
        dev.sockets["status"] = AsyncMock()
        dev.sockets["status"].send_json.side_effect = RuntimeError("closed")
        await s._remote(token,dev)
        dev.sockets["status"].send_json.assert_awaited_once()

    async def test_headers_json_and_rate_limits(self):
        issuer = object()
        s = DashboardServer(issuer=issuer)
        async with httpx.AsyncClient(base_url=s.origin,transport=httpx.ASGITransport(app=s.app)) as c:
            r = await c.post("/login", json={"pin":s.new_key(authority=issuer)},
                headers={"Origin":s.origin,"Content-Type":"Application/JSON ; charset=utf-8"})
            self.assertEqual(r.status_code,200)
            wrong = await c.get("/",headers={"Host":"wrong"})
            with patch.object(s,"_request_allowed",return_value=False):
                busy = await c.get("/")
            for resp,code in [(wrong,403),(busy,429)]:
                self.assertEqual(resp.status_code,code)
                self.assertEqual(resp.headers["Cache-Control"],"no-store")
                self.assertEqual(resp.headers["X-Content-Type-Options"],"nosniff")
                self.assertIn("script-src 'self';",resp.headers["Content-Security-Policy"])

    def test_audit_persists_without_raw_arguments(self):
        with tempfile.TemporaryDirectory() as root:
            handler = configure_audit(Path(root))
            try:
                with self.assertRaises(Denied):
                    Policy().prepare("dummy-private-value",{})
                handler.flush()
                content = (Path(root)/"audit.log").read_text()
                self.assertIn("event=deny",content)
                self.assertNotIn("dummy-private-value",content)
            finally:
                LOG.removeHandler(handler)
                handler.close()

    def test_bom_nested_transaction_and_legacy_helpers(self):
        with tempfile.TemporaryDirectory() as root, patch.object(cfg,"CONFIG_FILE",Path(root)/"prefs.json"):
            cfg.CONFIG_FILE.write_text('{"assistant_name":"Fixture"}',encoding="utf-8-sig")
            with cfg._transaction():
                self.assertEqual(cfg.get_assistant_name(),"Fixture")
                env.save_config_key("assistant_name","Updated")
            self.assertEqual(cfg.get_assistant_name(),"Updated")
            with patch.dict(os.environ,GEMINI_API_KEY="dummy"):
                self.assertEqual(env.get_api_key("gemini_api_key"),"dummy")
            with self.assertRaises(cfg.CredentialError):
                env.get_api_key("unsupported")
            with self.assertRaises(ValueError):
                env.save_config_key("unsupported","dummy")

    def test_windows_legacy_memory_is_read_without_rewriting_the_source(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "long_term.json"
            path.write_text('{"identity":{"name":{"value":"Fixture"}}}', encoding="utf-8-sig")
            original = path.read_bytes()
            with patch.object(memory_manager, "MEMORY_PATH", path):
                snapshot = LocalMemory().snapshot()
                self.assertIn("Name: Fixture", memory_manager.format_memory_for_prompt(snapshot))
                with self.assertRaises(PermissionError):
                    memory_manager.save_memory(snapshot)
            self.assertEqual(path.read_bytes(), original)

    def test_corrupt_legacy_memory_preserves_source_and_disables_personalization(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "long_term.json"
            original = b'{"identity":'
            path.write_bytes(original)
            with patch.object(memory_manager, "MEMORY_PATH", path):
                self.assertEqual(memory_manager.format_memory_for_prompt(LocalMemory().snapshot()), "")
            self.assertEqual(path.read_bytes(), original)

    def test_tls_rotation_replaces_legacy_bundle_and_exports_public_root(self):
        from types import SimpleNamespace

        from cryptography import x509

        from dashboard.transport import tls_files
        dummy = SimpleNamespace(CryptProtectData=lambda raw,*args:raw,
                                CryptUnprotectData=lambda blob,*args:("",blob))
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules,win32crypt=dummy), patch(
                "core.workspace.private_root",return_value=Path(tmp)):
            host = "192.168.4.5"
            bundle = Path(tmp)/(host+".identity")
            bundle.write_bytes(b"synthetic obsolete identity")
            with tls_files(host,rotate=True) as (opts,trust):
                before = (Path(tmp)/(host+"-trust.cer")).read_bytes()
                ca = x509.load_der_x509_certificate(before)
                self.assertTrue(ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca)
                self.assertIn(".cer",trust)
                keyfile = Path(opts["ssl_keyfile"])
            self.assertFalse(keyfile.exists())
            with tls_files(host):
                self.assertEqual((Path(tmp)/(host+"-trust.cer")).read_bytes(),before)
            from datetime import datetime, timedelta, timezone
            class FutureDate(datetime):
                @classmethod
                def now(cls,tz=None):
                    return datetime.now(timezone.utc) + timedelta(days=95)
            with patch("dashboard.transport.datetime",FutureDate), self.assertRaises(PermissionError):
                with tls_files(host):
                    pass
            with tls_files(host,rotate=True):
                self.assertNotEqual((Path(tmp)/(host+"-trust.cer")).read_bytes(),before)

    def test_headless_wake_exits_without_capture(self):
        with patch.object(sys,"stdin",None),patch("builtins.input",side_effect=AssertionError):
            wake_service.main()

    def test_control_characters_and_code_layout(self):
        p = Policy()
        for op in ("save_memory","dev_agent","file_controller","code_helper"):
            for ch in ("\x00","\x1b","\x7f","\u202e"):
                with self.assertRaises(Denied):
                    p.prepare(op,{"name":"sample","content":"a"+ch+"b"})
        self.assertIsNotNone(p.prepare("code_helper",{"name":"ok","content":"one\n\ttwo"}))
