"""Run on Windows 11 as an ordinary user. All assets are temporary synthetic fixtures."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "Windows DPAPI and ACL APIs required")
class NativeWindowsTests(unittest.TestCase):
    def test_user_instance_mutex(self):
        from core.instance import acquire
        with patch("core.instance.mutex_name",return_value=r"Local\ULTRON-Synthetic-Test"):
            first = acquire()
            self.assertIsNotNone(first)
            try:
                self.assertIsNone(acquire())
            finally:
                first.Close()
            acquire().Close()

    def test_dpapi_migrates_and_reads_after_reopen(self):
        from memory import config_manager as config
        with TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.json"
            path.write_text(json.dumps({"gemini_api_key":"fake-fixture-only","assistant_name":"Fixture"}))
            with patch.object(config, "CONFIG_FILE", path), patch.dict("os.environ",GEMINI_API_KEY=""):
                self.assertEqual(config.get_gemini_key(),"fake-fixture-only")
                self.assertNotIn("fake-fixture-only",path.read_text())
                self.assertEqual(config.get_gemini_key(),"fake-fixture-only")
                self.assertEqual(config.get_assistant_name(),"Fixture")

    def test_elevated_token_rejected_before_creating_private_storage(self):
        from core.workspace import _private_directory
        with TemporaryDirectory() as temp, patch("win32security.GetTokenInformation",return_value=1):
            with self.assertRaises(PermissionError):
                _private_directory(Path(temp))

    def test_private_directory_and_tls_identity_reopen(self):
        import win32api
        import win32con
        import win32security
        from core.workspace import _private_directory
        from dashboard.transport import tls_files

        token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
        if win32security.GetTokenInformation(token, win32security.TokenElevation):
            self.skipTest("The real protected directory requires an ordinary Windows account")
        with TemporaryDirectory() as temp:
            root = _private_directory(Path(temp))
            self.assertEqual(_private_directory(Path(temp)),root)
            with patch("core.workspace.private_root",return_value=root):
                with tls_files("192.168.2.3") as (params,_):
                    cert = Path(params["ssl_certfile"]).read_bytes()
                self.assertFalse(Path(params["ssl_keyfile"]).exists())
                with tls_files("192.168.2.3") as (other,_):
                    self.assertEqual(Path(other["ssl_certfile"]).read_bytes(),cert)
