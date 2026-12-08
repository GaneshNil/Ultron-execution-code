from __future__ import annotations

import asyncio
import io
import json
import os
import sys
import time
from hashlib import sha256
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# ULTRON WebEngine Anti-Flicker Environment Configuration
# MUST be set BEFORE importing PyQt6 modules or creating QApplication!
# ─────────────────────────────────────────────────────────────────────────────
os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"
os.environ["QT_SCALE_FACTOR_ROUNDING_POLICY"] = "PassThrough"

_ui_chrome_flags = [
    "--enable-gpu-rasterization",
    "--enable-accelerated-2d-canvas",
]
_render_mode = os.environ.get("ULTRON_RENDER_MODE", "auto").lower()
if _render_mode == "software":
    _ui_chrome_flags.append("--disable-gpu")
    os.environ["QT_OPENGL"] = "software"
elif _render_mode == "angle":
    _ui_chrome_flags.extend(["--use-gl=angle", "--use-angle=d3d11"])
elif _render_mode == "desktop_gl":
    _ui_chrome_flags.append("--use-gl=desktop")
    os.environ["QT_OPENGL"] = "desktop"

if "QTWEBENGINE_CHROMIUM_FLAGS" not in os.environ:
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join(_ui_chrome_flags)

try:
    from PyQt6.QtWebEngineCore import (
        QWebEnginePage,
        QWebEngineProfile,
        QWebEngineSettings,
        QWebEngineUrlRequestInterceptor,
    )
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    _WEBENGINE_OK = True
except ImportError:
    _WEBENGINE_OK = False

from PyQt6.QtCore import (
    QCoreApplication,
    QEvent,
    QEventLoop,
    Qt,
    QTimer,
    QUrl,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QPalette,
    QPixmap,
    QSurfaceFormat,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

_qt_env_initialized = False

def _setup_qt_environment():
    global _qt_env_initialized
    if _qt_env_initialized:
        return
    _qt_env_initialized = True

    chrome_switches = [
        "--enable-gpu-rasterization",
        "--enable-accelerated-2d-canvas",
        "--enable-zero-copy",
        "--disable-direct-composition",
    ]
    for switch in chrome_switches:
        if switch not in sys.argv:
            sys.argv.append(switch)

    try:
        if hasattr(Qt.ApplicationAttribute, "AA_ShareOpenGLContexts"):
            QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    except Exception as e:
        print(f"[ULTRON GUI] Qt attribute warning: {e}", file=sys.stderr)

    try:
        fmt = QSurfaceFormat()
        fmt.setSwapBehavior(QSurfaceFormat.SwapBehavior.DoubleBuffer)
        fmt.setSwapInterval(1)
        fmt.setDepthBufferSize(24)
        fmt.setStencilBufferSize(8)
        QSurfaceFormat.setDefaultFormat(fmt)
    except Exception as e:
        print(f"[ULTRON GUI] QSurfaceFormat warning: {e}", file=sys.stderr)

_setup_qt_environment()


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR   = _base_dir()
from core.settings import load_desktop_settings
from core.workspace import ordinary_path, private_root
from memory.config_manager import get_gemini_key
from memory.config_manager import save_api_keys as _write_api_key

_PLACEHOLDER_KEY = "YOUR_GEMINI_API_KEY_HERE"


def _needs_api_key():
    return not get_gemini_key()


class ApiKeyDialog(QDialog):
    """Popup asking for the Gemini API key — replaces manual Notepad editing."""

    def __init__(self, parent=None, error_message: str = ""):
        super().__init__(parent)
        self.setWindowTitle("ULTRON — API Key Required")
        self.setFixedSize(460, 230)
        self.setModal(True)
        self.setStyleSheet("""
            QDialog { background-color: #0a0e18; }
            QLabel { color: #d8e0ec; font-size: 13px; }
            QLineEdit {
                background-color: #131b2e; color: #00ff66;
                border: 1px solid #2a3550; border-radius: 4px;
                padding: 8px; font-size: 13px;
            }
            QPushButton {
                background-color: #b00020; color: white;
                border: none; border-radius: 4px;
                padding: 8px 16px; font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #d4002a; }
            QPushButton#ghost { background-color: #232d45; }
            QPushButton#ghost:hover { background-color: #2f3b58; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        title = QLabel("ULTRON needs a Gemini API key to start")
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #ff4d4d;")
        layout.addWidget(title)

        info = QLabel("Get a free key at aistudio.google.com/apikey, then paste it below.")
        info.setWordWrap(True)
        layout.addWidget(info)

        if error_message:
            err = QLabel(error_message)
            err.setStyleSheet("color: #ff8080; font-size: 12px;")
            err.setWordWrap(True)
            layout.addWidget(err)

        self.input = QLineEdit()
        self.input.setPlaceholderText("Paste your Gemini API key here...")
        self.input.setEchoMode(QLineEdit.EchoMode.Password)
        self.input.returnPressed.connect(self._on_save)
        layout.addWidget(self.input)

        show_row = QHBoxLayout()
        show_row.addStretch()
        self.show_btn = QPushButton("Show")
        self.show_btn.setObjectName("ghost")
        self.show_btn.setCheckable(True)
        self.show_btn.setFixedWidth(70)
        self.show_btn.toggled.connect(self._toggle_visibility)
        show_row.addWidget(self.show_btn)
        layout.addLayout(show_row)

        btn_row = QHBoxLayout()
        quit_btn = QPushButton("Quit")
        quit_btn.setObjectName("ghost")
        quit_btn.clicked.connect(self._on_quit)
        save_btn = QPushButton("Save && Launch")
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(quit_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

        self.result_key: str | None = None

    def _toggle_visibility(self, checked: bool):
        self.input.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )

    def _on_save(self):
        key = self.input.text().strip()
        if not key or key == _PLACEHOLDER_KEY:
            QMessageBox.warning(self, "ULTRON", "Please paste a real API key.")
            return
        self.result_key = key
        self.accept()

    def _on_quit(self):
        self.result_key = None
        self.reject()


class _RootShim:
    def __init__(self, app: QApplication):
        self._app = app
    def mainloop(self):
        self._app.exec()
    def protocol(self, *_):
        pass


class UltronWebWindow(QMainWindow):
    _state_sig = pyqtSignal(str)
    _log_sig = pyqtSignal(str)
    _content_sig = pyqtSignal(str, str)
    _reconfig_sig = pyqtSignal()
    _review_sig = pyqtSignal(object, object)
    _metrics_sig = pyqtSignal(dict)
    _privacy_sig = pyqtSignal(str)
    _input_sig = pyqtSignal(bool)

    def __init__(self, face_path: str = "face.png"):
        super().__init__()
        self.setWindowTitle("ULTRON OS — Next-Gen AI Operating System")
        self.resize(1280, 800)
        self.setMinimumSize(900, 600)

        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#020510"))
        self.setPalette(pal)
        self.setAutoFillBackground(True)

        self.authority = object()  # Never exported to the WebEngine page.
        self.controller = None
        self._review_open = False
        self._camera_session = None
        self._muted = True
        self._mic_active = False
        self._ready = True
        self._assistant_name = "ULTRON"
        self.on_text_command = None
        self.on_remote_clicked = None
        self.on_interrupt = None

        self._last_reload_time = 0.0

        if _WEBENGINE_OK:
            self._web = QWebEngineView(self)
            if sys.platform == "win32":
                profile = QWebEngineProfile("ULTRON-HUD", self)
                profile.setPersistentStoragePath(str(ordinary_path(private_root() / "hud")))
                profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
                profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
                self._web.setPage(QWebEnginePage(profile, self._web))
            if hasattr(self._web, "page") and self._web.page():
                self._web.page().setBackgroundColor(QColor("#020510"))
                if hasattr(self._web.page(), "renderProcessTerminated"):
                    self._web.page().renderProcessTerminated.connect(self._on_render_process_terminated)
            self._web.titleChanged.connect(self._on_title_changed)
            settings = self._web.settings()
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)
            
            # --- FIX: Allowing CORS and Local Files for HTML WebGL ---
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)

            self.setCentralWidget(self._web)
            
            # --- Pointing to current directory app.html ---
            target_path = BASE_DIR / "dashboard" / "static" / "app.html"

            target_url = QUrl.fromLocalFile(str(target_path))
            class HUDRequests(QWebEngineUrlRequestInterceptor):
                def interceptRequest(self, info):
                    if info.requestUrl() not in (target_url, QUrl.fromLocalFile(str(target_path.with_suffix(".js")))):
                        info.block(True)
            self._requests = HUDRequests(self)
            self._web.page().profile().setUrlRequestInterceptor(self._requests)
            self._web.setAcceptDrops(False)
            self._web.setUrl(target_url)
        else:
            container = QWidget()
            lbl = QLabel("ULTRON OS — Loading GUI...", container)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout = QVBoxLayout(container)
            layout.addWidget(lbl)
            self.setCentralWidget(container)

        self._state_sig.connect(self._on_state)
        self._log_sig.connect(self._on_log)
        self._content_sig.connect(self._on_content)
        self._reconfig_sig.connect(self._on_reconfig)

        self._review_sig.connect(self._review_action)
        self._metrics_sig.connect(lambda m: self._eval_js("window.receiveTelemetry?.(" + json.dumps(m) + ")"))
        self._security_bar()
        try:
            needs_key = _needs_api_key()
        except Exception:
            self._ready = False
            QTimer.singleShot(0, lambda: self._credential_failure())
            return
        if needs_key:
            self._ready = False
            QTimer.singleShot(300, lambda: self._on_reconfig(""))

    def _credential_failure(self):
        QMessageBox.critical(self, "Credential storage unavailable",
            "Check the original Windows account and the existing preferences file. "
            "ULTRON stopped before using credentials. See the Phase 1 handover.")
        QApplication.quit()

    def _security_bar(self):
        bar = QToolBar("Privacy and permissions", self)
        bar.setMovable(False)
        self.addToolBar(bar)
        self.privacy = QLabel(" PC mic off · Camera off · Screen off ")
        self._privacy_sig.connect(self.privacy.setText)
        self._input_sig.connect(self._input_status)
        bar.addWidget(self.privacy)
        for label, fn in [("PC mic", self._toggle_mute), ("Share capture", self._capture),
                          ("Pair device", self._pair), ("Devices", self._devices),
                          ("Network", self._network), ("Reconnect", self._reconnect), ("Workspace", self._workspace),
                          ("Permissions", self._permissions), ("Emergency stop", self._stop)]:
            bar.addAction(label, fn)

    def _call(self, action, *args):
        if not self.controller or getattr(self, "_managing", False):
            raise RuntimeError("Engine unavailable.")
        future = self.controller.submit(self.controller.manage, action, *args, authority=self.authority)
        self._managing = True
        wait = QEventLoop(self)
        timer = QTimer(wait)
        timer.timeout.connect(lambda: wait.quit() if future.done() else None)
        deadline = QTimer(wait)
        deadline.setSingleShot(True)
        deadline.timeout.connect(wait.quit)
        timer.start(25)
        deadline.start(7000)
        try:
            if not future.done():
                wait.exec()
            return future.result(timeout=0)
        finally:
            timer.stop()
            deadline.stop()
            if not future.done():
                future.cancel()
            self._managing = False
            wait.deleteLater()

    def _notice(self, text):
        box = QMessageBox(self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(text)
        box.exec()

    def _review_action(self, review, future):
        text, request = review
        import concurrent.futures
        if future.done():
            return
        if self._review_open or not self.controller or self.controller.policy.stopped.is_set():
            future.set_result(False)
            return
        self._review_open = True
        dlg = QDialog(self)
        dlg.setWindowTitle("ULTRON • Local permission request")
        layout = QVBoxLayout(dlg)
        details = QPlainTextEdit()
        details.setReadOnly(True)
        details.setPlainText(text)
        layout.addWidget(details)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Yes | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        def finish(result):
            self._review_open = False
            try:
                if future.done() or not future.set_running_or_notify_cancel():
                    return
                allowed = result == QDialog.DialogCode.Accepted and not self.controller.policy.stopped.is_set()
                if allowed and request is not None:
                    allowed = self.controller.policy.confirm_from_hud(request, self.authority)
                future.set_result(allowed)
            except concurrent.futures.InvalidStateError:
                pass
            dlg.deleteLater()
        dlg.finished.connect(finish)
        dlg.resize(560, 360)
        dlg.show()
        poll = QTimer(dlg)
        poll.timeout.connect(lambda: dlg.reject() if future.done() else None)
        poll.start(150)
        timer = QTimer(dlg)
        timer.setSingleShot(True)
        timer.timeout.connect(dlg.reject)
        timer.start(40000)

    def _permissions(self):
        if self.controller and not self.controller.policy.stopped.is_set():
            allow = QMessageBox.question(self, "Desktop permissions",
                "Allow model requests to launch Calculator or Notepad and change volume without asking each time?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            self.controller.policy.configure_low_risk(allow == QMessageBox.StandardButton.Yes, self.authority)

    def _stop(self):
        if self.controller:
            self.controller.emergency_stop()
        if self._camera_session:
            self._camera_session[0].stop()
            self._camera_session = None
        for dialog in self.findChildren(QDialog):
            if dialog.isVisible():
                dialog.reject()
        self.privacy.setText(" Stopped · Inputs off · Restart to enable ")

    def _pair(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Pair a device for this session")
        layout = QVBoxLayout(dlg)
        checks = {}
        for key, label in [("chat", "Private phone chat with Gemini"), ("microphone", "Phone microphone to Gemini"),
                           ("files", "Receive and share workspace files")]:
            checks[key] = QCheckBox(label)
            layout.addWidget(checks[key])
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        if not dlg.exec():
            return
        try:
            url, pin = self._call("pair", ["status"] + [k for k, box in checks.items() if box.isChecked()])
        except Exception:
            return self._notice("Pairing unavailable. Check the dashboard network setting.")
        view = QDialog(self)
        view.setWindowTitle("One-time pairing • valid for 90 seconds")
        layout = QVBoxLayout(view)
        layout.addWidget(QLabel(f"{url}   PIN {pin}"))
        try:
            import qrcode
            buf = io.BytesIO()
            qrcode.make(url + "/#pair=" + pin).save(buf, format="PNG")
            pix = QPixmap()
            pix.loadFromData(buf.getvalue())
            img = QLabel()
            img.setPixmap(pix)
            layout.addWidget(img)
        except ImportError:
            pass
        QTimer.singleShot(90000, view.close)
        view.exec()

    def _devices(self):
        try:
            devices = self._call("devices")
            if not devices:
                return self._notice("No paired devices.")
            options = [dev + "  " + ", ".join(caps) for dev, caps in devices]
            item, ok = QInputDialog.getItem(self, "Revoke access", "Select a device to disconnect", options, editable=False)
            if ok:
                self._notice(self._call("revoke", devices[options.index(item)][0]))
        except Exception:
            self._notice("Device management unavailable.")

    def _reconnect(self):
        try:
            self._notice(self._call("reconnect"))
        except (RuntimeError, TimeoutError):
            self._notice("Gemini reconnect unavailable.")

    def _network(self):
        mode, ok = QInputDialog.getItem(self, "Dashboard network", "Select listener for this run",
                ["Loopback only", "Private LAN with TLS", "Rotate LAN trust identity"], editable=False)
        if not ok:
            return
        host, peer = "127.0.0.1", None
        if mode.startswith("Rotate"):
            host, ok = QInputDialog.getText(self, "Rotate identity and disconnect this LAN", "Private IPv4 address")
            if ok:
                try:
                    self._notice(self._call("rotate", host))
                except Exception:
                    self._notice("Certificate rotation failed.")
            return
        if mode.startswith("Private"):
            host, ok = QInputDialog.getText(self, "LAN opt-in", "This PC's private IPv4 address")
            if not ok:
                return
            peer, ok = QInputDialog.getText(self, "LAN opt-in", "Only allow this phone's private IPv4 address")
            if not ok:
                return
        try:
            self._notice(self._call("network", host, peer))
        except Exception:
            self._notice("Network change failed. Select loopback to restore local access.")

    def _workspace(self):
        try:
            rows = self._call("workspace")
            if not rows:
                return self._notice("Workspace is empty.")
            labels = [f"{owner} / {name} ({size} bytes)" for owner, name, size in rows]
            item, ok = QInputDialog.getItem(self, "Workspace", "Select an immutable file", labels, editable=False)
            if not ok:
                return
            owner, name, size = rows[labels.index(item)]
            data = self.controller.workspace.read(owner, name)
            digest = sha256(data).hexdigest()
            options = (["Restore", "Purge"] if owner.startswith("trash/") else
                       ["Preview as text", "Share to a device", "Move to trash"])
            if not owner.startswith("trash/") and owner not in ("memory","desktop"):
                options.append("Copy to desktop workspace")
            choice, ok = QInputDialog.getItem(self, "Workspace file", name, options, editable=False)
            if not ok or self.controller.policy.stopped.is_set():
                return
            if choice == "Copy to desktop workspace":
                return self._notice(self._call("promote", owner, name, digest))
            if choice == "Preview as text":
                return self._notice(data[:32768].decode("utf8", errors="replace"))
            trash = {"Restore": "restore", "Purge": "purge", "Move to trash": "trash"}.get(choice)
            if trash:
                if trash == "purge" and QMessageBox.question(self, "Permanently delete this workspace file?",
                        f"{owner} / {name} ({size} bytes)", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                        QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
                    return
                return self._notice(self._call("trash",owner,name,digest,trash))
            devices = [d for d, caps in self._call("devices") if "files" in caps and d != owner]
            if not devices:
                return self._notice("Pair a device with file access first.")
            dev, ok = QInputDialog.getItem(self, "Approve file transfer",
                f"Share {name} ({size} bytes) from {owner} with this device?", devices, editable=False)
            if ok:
                self._notice(self._call("share", owner, name, digest, dev))
        except Exception:
            self._notice("Workspace operation unavailable or conflicting filename.")

    def _capture(self):
        if not self.controller or not self.controller.session or self.controller.policy.stopped.is_set():
            return self._notice("Connect a desktop conversation first.")
        kind, ok = QInputDialog.getItem(self, "Capture one frame for review", "Source",
                                          ["Primary screen", "Camera"], editable=False)
        if not ok:
            return
        session = self.controller.session
        if kind == "Primary screen":
            screen = QApplication.primaryScreen()
            if screen:
                self._preview_capture(screen.grabWindow(0), session)
            return
        try:
            from PyQt6.QtMultimedia import QCamera, QMediaCaptureSession, QVideoSink
            if self._camera_session:
                return
            camera, capture, sink = QCamera(self), QMediaCaptureSession(self), QVideoSink(self)
            capture.setCamera(camera)
            capture.setVideoSink(sink)
            self._camera_session = (camera, capture, sink)
            self.privacy.setText(" Camera active · Capturing one frame ")
            def finish(frame=None):
                if not self._camera_session or self._camera_session[0] is not camera:
                    return
                image = frame.toImage() if frame is not None and frame.isValid() else None
                self._camera_session = None
                camera.stop()
                capture.setCamera(None)
                for obj in (sink, capture, camera):
                    obj.deleteLater()
                self._privacy_status()
                if image is not None and not image.isNull():
                    self._preview_capture(QPixmap.fromImage(image), session)
            sink.videoFrameChanged.connect(finish)
            QTimer.singleShot(3000, finish)
            camera.start()
        except (RuntimeError, ImportError):
            self._notice("Camera capture unavailable.")

    def _preview_capture(self, pix, session):
        if pix.isNull() or self.controller.policy.stopped.is_set():
            return
        from PyQt6.QtCore import QBuffer, QIODevice
        pix = pix.scaled(1280, 960, Qt.AspectRatioMode.KeepAspectRatio)
        dlg = QMessageBox(self)
        dlg.setText("Share this single frame with the current desktop Gemini conversation?")
        dlg.setIconPixmap(pix.scaled(400, 300, Qt.AspectRatioMode.KeepAspectRatio))
        dlg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        dlg.setDefaultButton(QMessageBox.StandardButton.Cancel)
        QTimer.singleShot(40000, dlg.reject)
        if dlg.exec() != QMessageBox.StandardButton.Yes:
            return
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        if pix.save(buf, "JPEG", 75):
            try:
                self.controller.submit(self.controller.share_frame, session, bytes(buf.data()), self.authority)
            except RuntimeError:
                self._notice("Capture delivery unavailable.")

    def _input_status(self, active):
        self._mic_active = bool(active) and not self._muted
        self._privacy_status()

    def _privacy_status(self):
        if self.controller and self.controller.policy.stopped.is_set():
            self.privacy.setText(" Stopped · Restart ULTRON to start again ")
            return
        mic = "off" if self._muted else "active" if self._mic_active else "requested"
        camera = "active" if self._camera_session else "off"
        self.privacy.setText(f" PC mic {mic} · Camera {camera} · Screen off ")

    def _on_title_changed(self, title: str):
        if self._web.url() == QUrl.fromLocalFile(str(BASE_DIR / "dashboard/static/app.html")) and title.startswith("CMD:"):
            cmd = title[4:].strip()
            if cmd and callable(self.on_text_command):
                self.on_text_command(cmd)

    def _on_render_process_terminated(self, termination_status, exit_code):
        import time
        now = time.time()
        print(f"[ULTRON GUI WARNING] WebEngine Render Process Terminated (status: {termination_status}, exit code: {exit_code}).", file=sys.stderr)
        if hasattr(self, "_web") and self._web and (now - getattr(self, "_last_reload_time", 0) > 5.0):
            self._last_reload_time = now
            self._web.reload()

    def _eval_js(self, js_code: str):
        if _WEBENGINE_OK and hasattr(self, "_web") and self._web.page():
            try:
                self._web.page().runJavaScript(js_code)
            except Exception as e:
                print(f"[ULTRON GUI] _eval_js warning: {e}", file=sys.stderr)

    def _on_state(self, state: str):
        js = f"if (typeof updateAIState === 'function') updateAIState({json.dumps(state)});"
        self._eval_js(js)

    def _on_log(self, text: str):
        escaped = json.dumps(text)
        js = f"if (typeof addMemoryLog === 'function') addMemoryLog({escaped});"
        self._eval_js(js)

    def _on_content(self, title: str, text: str):
        escaped_title = json.dumps(title)
        escaped_text = json.dumps(text)
        js = f"if (typeof addChatMessage === 'function') addChatMessage({escaped_title}, {escaped_text});"
        self._eval_js(js)

    def _on_reconfig(self, error_message: str = ""):
        dlg = ApiKeyDialog(self, error_message)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_key:
            try:
                _write_api_key(dlg.result_key)
            except Exception:
                self._credential_failure()
                return
            self._assistant_name = load_desktop_settings().assistant_name
            self._ready = True
        else:
            QApplication.quit()

    def _toggle_mute(self):
        if self.controller and self.controller.policy.stopped.is_set():
            self._muted = True
            return
        self._muted = not self._muted
        self._privacy_status()
        state = "MUTED" if self._muted else "LISTENING"
        if self.controller:
            self.controller.set_app_state(state)
            self.controller.microphone_changed()
        else:
            self._on_state(state)

    def notify_phone_connected(self):
        self._eval_js("if (typeof showToast === 'function') showToast('PHONE CONNECTED', 'Remote device paired');")

    def start_camera_stream(self):
        raise NotImplementedError("Camera stream not yet implemented")

    def stop_camera_stream(self):
        raise NotImplementedError("Camera stream not yet implemented")


class UltronUI:
    def __init__(self, face_path: str = "face.png", size=None):
        _setup_qt_environment()
        self._app = QApplication.instance() or QApplication(sys.argv)
        self._app.setStyle("Fusion")
        self._win = UltronWebWindow(face_path)
        self._win.show()
        self.root = _RootShim(self._app)

    @property
    def authority(self):
        return self._win.authority

    def dispose(self):
        self._win.deleteLater()
        QCoreApplication.sendPostedEvents(self._win, QEvent.Type.DeferredDelete)

    @property
    def ready(self):
        return self._win._ready

    def attach_runtime(self, controller, text_command, interrupt):
        self._win.controller = controller
        self.on_text_command = text_command
        self.on_interrupt = interrupt

    def set_input_status(self, active):
        self._win._input_sig.emit(active)

    def set_metrics(self, metrics):
        self._win._metrics_sig.emit(metrics)

    @property
    def muted(self) -> bool:
        return self._win._muted

    @muted.setter
    def muted(self, v: bool):
        if v != self._win._muted:
            self._win._toggle_mute()

    @property
    def current_file(self) -> str | None:
        return None

    @property
    def on_text_command(self):
        return self._win.on_text_command

    @on_text_command.setter
    def on_text_command(self, cb):
        self._win.on_text_command = cb

    @property
    def on_remote_clicked(self):
        return self._win.on_remote_clicked

    @on_remote_clicked.setter
    def on_remote_clicked(self, cb):
        self._win.on_remote_clicked = cb

    @property
    def on_interrupt(self):
        return self._win.on_interrupt

    @on_interrupt.setter
    def on_interrupt(self, cb):
        self._win.on_interrupt = cb

    async def review(self, preview, request=None):
        import concurrent.futures
        future = concurrent.futures.Future()
        self._win._review_sig.emit((preview, request), future)
        try:
            return await asyncio.wait_for(asyncio.wrap_future(future), 42)
        except TimeoutError:
            return False

    def notify_phone_connected(self) -> None:
        self._win.notify_phone_connected()

    def set_state(self, state: str):
        self._win._state_sig.emit(state)

    def write_log(self, text: str):
        self._win._log_sig.emit(text)

    def wait_for_api_key(self):
        while not self._win._ready and not self._win.controller.policy.stopped.is_set():
            time.sleep(0.1)

    def show_content(self, title: str, text: str):
        """Thread-safe: display content in the UI."""
        self._win._content_sig.emit(title[:48], text[:4000])

    def prompt_reconfig(self):
        """Thread-safe: show API key setup overlay if needed."""
        self._win._ready = False
        self._win._reconfig_sig.emit()

    def show_camera_frame(self, img_bytes: bytes):
        raise NotImplementedError("Camera stream not yet implemented")

    def start_camera_stream(self) -> None:
        self._win.start_camera_stream()

    def stop_camera_stream(self) -> None:
        self._win.stop_camera_stream()

    @property
    def assistant_name(self) -> str:
        return self._win._assistant_name

    def start_speaking(self):
        self.set_state("SPEAKING")

    def stop_speaking(self):
        if not self.muted:
            self.set_state("LISTENING")


# Backward compatibility alias
JarvisUI = UltronUI
