"""Offscreen native Qt dialog checks. Set QT_QPA_PLATFORM=offscreen on headless Linux."""
import importlib.util
from concurrent.futures import Future
from unittest import TestCase, skipUnless
from unittest.mock import MagicMock, patch


@skipUnless(importlib.util.find_spec("PyQt6"),"Qt wheels unavailable")
class QtReviewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        import ui
        cls.ui = ui
        cls.app = ui.QApplication.instance() or ui.QApplication(["ultron-fixture"])

    def setUp(self):
        with patch.object(self.ui,"_WEBENGINE_OK",False),patch.object(self.ui,"_needs_api_key",return_value=False):
            self.win = self.ui.UltronWebWindow()
        self.addCleanup(self.win.close)
        self.win.controller = MagicMock()
        self.win.controller.policy.stopped.is_set.return_value = False

    def test_cancelled_review_ignores_late_yes(self):
        f = Future()
        self.win._review_action(("synthetic approval",object()),f)
        f.cancel()
        self.win.findChild(self.ui.QDialog).accept()
        self.win.controller.policy.confirm_from_hud.assert_not_called()

    def test_mic_toggle_propagates(self):
        self.win._toggle_mute()
        self.win.controller.set_app_state.assert_called_once_with("LISTENING")
        self.win._toggle_mute()
        self.win.controller.set_app_state.assert_called_with("MUTED")

    def test_management_wait_keeps_gui_events_running(self):
        future = Future()
        self.win.controller.submit.return_value = future
        self.ui.QTimer.singleShot(0, lambda: future.set_result("fixture result"))
        self.assertEqual(self.win._call("workspace"), "fixture result")
        self.win.controller.submit.assert_called_once_with(
            self.win.controller.manage, "workspace", authority=self.win.authority)
