"""Run on Windows 11 as an ordinary user. All assets are temporary synthetic fixtures."""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4


@unittest.skipUnless(sys.platform == "win32", "Windows DPAPI and ACL APIs required")
class NativeWindowsTests(unittest.TestCase):
    def test_microphone_slot_is_held_until_capture_exits(self):
        from core.instance import microphone_slot

        with patch("core.instance.mutex_name", return_value=f"Local\\ULTRON-Fixture-{uuid4()}"):
            with self.assertRaisesRegex(RuntimeError, "fixture driver failure"):
                with microphone_slot() as first:
                    self.assertTrue(first)
                    with microphone_slot() as competing:
                        self.assertFalse(competing)
                    raise RuntimeError("fixture driver failure")
            with microphone_slot() as reopened:
                self.assertTrue(reopened)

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


def test_mutex_acquisition_uses_sid_and_closes_duplicate_handle():
    import sys
    from types import SimpleNamespace
    from unittest.mock import Mock

    from core.instance import acquire

    first, duplicate, after_close = (Mock() for _ in range(3))
    api = SimpleNamespace(GetCurrentProcess=Mock(return_value="process"),
                          GetLastError=Mock(side_effect=[0, 183, 0]))
    security = SimpleNamespace(TokenUser=1, OpenProcessToken=Mock(return_value="token"),
                               GetTokenInformation=Mock(return_value=("sid", 0)),
                               ConvertSidToStringSid=Mock(return_value="S-1-0-fixture"))
    event = SimpleNamespace(CreateMutex=Mock(side_effect=[first, duplicate, after_close]))
    modules = {"win32api": api, "win32security": security, "win32event": event,
               "win32con": SimpleNamespace(TOKEN_QUERY=8),
               "winerror": SimpleNamespace(ERROR_ALREADY_EXISTS=183)}
    with patch.dict(sys.modules, modules):
        assert acquire() is first
        assert acquire() is None
        duplicate.Close.assert_called_once_with()
        first.Close.assert_not_called()
        first.Close()
        assert acquire() is after_close
        after_close.Close()
    security.GetTokenInformation.assert_called_with("token", 1)
    event.CreateMutex.assert_called_with(None, False, r"Local\ULTRON-S-1-0-fixture")
