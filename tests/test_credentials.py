import base64
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from dashboard.transport import make_identity
from memory import config_manager as cfg


class CredentialsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name)/"api_keys.json"
        self.enterContext(patch.object(cfg,"CONFIG_FILE",self.file))
        self.enterContext(patch.dict(os.environ,{},clear=True))
        # Opaque mock handle, with retrieval controlled here. Never call the real vault.
        self.vault = {}
        def protect(data, label, entropy, reserved, prompt, flags):
            self.assertEqual(flags,1)
            key = str(len(self.vault)).encode()
            self.vault[key] = data
            return key
        self.backend = types.SimpleNamespace(CryptProtectData=protect,
                       CryptUnprotectData=lambda blob,*args: ("ULTRON",self.vault[blob]))
        self.enterContext(patch.dict(sys.modules,win32crypt=self.backend))
        self.enterContext(patch.object(cfg.sys,"platform","win32"))

    def seed(self):
        self.file.write_text(json.dumps({"assistant_name":"Test", "custom":7,
                                        "gemini_api_key":"dummy-gemini","elevenlabs_api_key":"dummy-voice"}))

    def test_transactional_migration_preserves_preferences_and_verifies(self):
        self.seed()
        self.assertEqual(cfg.get_gemini_key(),"dummy-gemini")
        self.assertEqual(cfg.get_secret("elevenlabs_api_key"),"dummy-voice")
        self.assertEqual(cfg.load_api_keys(),{"assistant_name":"Test","custom":7})
        cfg.save_brief_enabled(False)
        cfg.save_api_keys("dummy-replacement")
        self.assertEqual(cfg.get_gemini_key(),"dummy-replacement")
        for path in self.file.parent.iterdir():
            self.assertNotIn(b"dummy-",path.read_bytes())
        self.assertEqual(cfg.load_api_keys()["custom"],7)

    def test_verify_failure_preserves_original(self):
        self.seed()
        before = self.file.read_bytes()
        with patch.object(self.backend,"CryptUnprotectData",return_value=("ULTRON",b"wrong")):
            with self.assertRaises(cfg.CredentialError):
                cfg.get_gemini_key()
        self.assertEqual(self.file.read_bytes(),before)
        self.assertEqual(cfg.get_gemini_key(),"dummy-gemini")

    def test_replace_failure_retry(self):
        self.seed()
        before = self.file.read_bytes()
        with patch.object(os,"replace",side_effect=OSError("fixture")):
            with self.assertRaises(OSError):
                cfg.load_api_keys()
        self.assertEqual(self.file.read_bytes(),before)
        self.assertEqual({p.suffix for p in self.file.parent.iterdir()},{".json",".lock"})
        self.assertEqual(cfg.get_gemini_key(),"dummy-gemini")

    def test_environment_only_and_unavailable_vault(self):
        with patch.object(sys,"platform","linux"), patch.dict(os.environ,GEMINI_API_KEY="ci-dummy"):
            self.assertEqual(cfg.get_gemini_key(),"ci-dummy")
            self.assertFalse(self.file.exists())
            with self.assertRaises(cfg.CredentialError):
                cfg.save_api_keys("dummy")
            self.seed()
            with self.assertRaises(cfg.CredentialError):
                cfg.get_gemini_key()
        self.assertEqual(json.loads(self.file.read_text())["gemini_api_key"],"dummy-gemini")

    def test_malformed_config_preserved(self):
        self.file.write_text("{")
        with self.assertRaises(ValueError):
            cfg.save_api_keys("dummy")
        self.assertEqual(self.file.read_text(),"{")

    def test_distinct_tls_identity_with_ip_san_and_encrypted_key(self):
        host = "192.168.5.2"
        cert,key = make_identity(host,"temporary-dummy-password")
        other,_ = make_identity(host,"second-dummy-password")
        self.assertNotEqual(cert,other)
        self.assertIn(b"ENCRYPTED PRIVATE KEY",key)
        with self.assertRaises(TypeError):
            serialization.load_pem_private_key(key,password=None)
        parsed = x509.load_pem_x509_certificate(cert)
        san = parsed.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        self.assertEqual(str(san.get_values_for_type(x509.IPAddress)[0]),host)
