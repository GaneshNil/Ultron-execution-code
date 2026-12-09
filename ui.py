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
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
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
    _coding_project_sig = pyqtSignal(str, object)
    _window_review_sig = pyqtSignal(object)
    _test_note_sig = pyqtSignal(str, object, object)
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
        self._inspection_busy = False
        self._note_busy = False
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
        self._coding_project_sig.connect(self._select_coding_project)
        self._window_review_sig.connect(lambda future: self._inspect_window("share", future))
        self._test_note_sig.connect(self._create_test_note)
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
        for label, fn in [("PC mic", self._toggle_mute), ("Inspect window", lambda: self._inspect_window("local")),
                          ("Share capture", self._capture), ("New note", self._new_note), ("Workflow", self._workflow),
                          ("Pair device", self._pair), ("Devices", self._devices),
                          ("Network", self._network), ("Reconnect", self._reconnect), ("Workspace", self._workspace),
                          ("Project folder", self._project_folder),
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
        box.deleteLater()

    def _workflow(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Current workflow")
        layout = QVBoxLayout(dlg)
        report = QPlainTextEdit(dlg)
        report.setReadOnly(True)
        layout.addWidget(report)
        autonomy = QCheckBox("Allow autonomous workflows and coding delegation for this session", dlg)
        layout.addWidget(autonomy)
        row = QHBoxLayout()
        layout.addLayout(row)
        controls = {}
        displayed = ""

        def settings():
            try:
                state = self._call("workflow_settings")
                autonomy.setChecked(bool(state["enabled"]))
                autonomy.setEnabled(not state["locked"])
            except Exception:
                autonomy.setEnabled(False)

        def change_autonomy(enabled):
            try:
                self._call("workflow_enable", enabled)
            except Exception:
                self._notice("This workflow setting is unavailable.")
            settings()
            refresh()

        def refresh():
            nonlocal displayed
            displayed = ""
            status = "unavailable"
            try:
                data = self._call("workflow_status")
                status = data["status"]
                lines = [f"Status: {status}"]
                if data.get("objective"):
                    lines.append(data["objective"])
                for step in data.get("steps", []):
                    lines.append(f"{step['name']} — {step['status']}\n{step.get('detail', '')}")
                for previous in data.get("history", []):
                    lines.append(f"Previous workflow {previous['id']} — {previous['status']}")
                displayed = data.get("id", "")
                report.setPlainText("\n\n".join(lines))
            except Exception:
                report.setPlainText("Workflow status unavailable.")
            controls["pause"].setEnabled(bool(displayed) and status == "running")
            controls["resume"].setEnabled(bool(displayed) and status == "paused")
            controls["cancel"].setEnabled(bool(displayed) and status in ("awaiting_approval", "running", "paused"))

        def change(action):
            try:
                self._call("workflow_" + action, displayed)
            except Exception:
                self._notice("The workflow changed or the requested action is unavailable.")
            refresh()

        for name in ("pause", "resume", "cancel"):
            btn = QPushButton(name.capitalize(), dlg)
            controls[name] = btn
            btn.clicked.connect(lambda checked=False, action=name: change(action))
            row.addWidget(btn)
        reload_btn = QPushButton("Refresh", dlg)
        reload_btn.clicked.connect(refresh)
        row.addWidget(reload_btn)
        close = QPushButton("Close", dlg)
        close.clicked.connect(dlg.accept)
        row.addWidget(close)
        settings()
        autonomy.clicked.connect(change_autonomy)
        refresh()
        dlg.resize(560, 320)
        dlg.exec()
        dlg.deleteLater()

    def _review_action(self, review, future):
        text, request = review
        import concurrent.futures
        if future.done():
            return
        if not self.controller or self.controller.policy.stopped.is_set():
            future.set_result(False)
            return
        if self._review_open:
            # A cancelled awaiter can release the asyncio lock one Qt tick before its dialog closes.
            QTimer.singleShot(150, lambda: self._review_action(review, future))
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
            finally:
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

    def _select_coding_project(self, name, future):
        if future.done():
            return
        if not self.controller or self.controller.policy.stopped.is_set():
            future.set_result("")
            return
        dialog = QFileDialog(self)
        dialog.setWindowTitle("Select the Git checkout for " + name)
        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly)
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog)
        dialog.setWindowModality(Qt.WindowModality.WindowModal)

        def finished(result):
            files = dialog.selectedFiles() if result == QDialog.DialogCode.Accepted else []
            if not future.done() and future.set_running_or_notify_cancel():
                future.set_result(files[0] if files else "")
            dialog.deleteLater()

        dialog.finished.connect(finished)
        poll = QTimer(dialog)
        poll.timeout.connect(lambda: dialog.reject() if future.done() or self.controller.policy.stopped.is_set() else None)
        poll.start(150)
        QTimer.singleShot(60000, dialog.reject)
        dialog.open()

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

    def _project_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Authorize project folder names for this session")
        if path:
            try:
                self._notice(self._call("project_folder", path))
            except Exception:
                self._notice("Choose an ordinary local project folder.")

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
            extension = Path(name).suffix.casefold()
            if (owner == "desktop" and extension in {".txt", ".md"}
                    or owner == "workflow-slides" and extension == ".html"):
                options.append("Export new file")
            choice, ok = QInputDialog.getItem(self, "Workspace file", name, options, editable=False)
            if not ok or self.controller.policy.stopped.is_set():
                return
            if choice == "Copy to desktop workspace":
                return self._notice(self._call("promote", owner, name, digest))
            if choice == "Preview as text":
                return self._notice(data[:32768].decode("utf8", errors="replace"))
            if choice == "Export new file":
                from core.window_observation import checked_destination

                destination, _ = QFileDialog.getSaveFileName(self, "Export as a new file", name,
                                                              f"Original format (*{extension})")
                if not destination or self.controller.policy.stopped.is_set():
                    return
                path = checked_destination(destination, extension)
                if self.controller.policy.stopped.is_set():
                    return
                with path.open("xb") as output:
                    output.write(data)
                return self._notice("Exported to " + str(path))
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

    def _new_note(self):
        text, ok = QInputDialog.getMultiLineText(self, "New Notepad document", "Plain text")
        if ok:
            self._create_test_note(text, lambda: None, None)

    def _create_test_note(self, text, before_effect, future):
        import concurrent.futures

        from core import window_observation as windows

        result = {"status": "denied", "result": "No note was created."}
        session = self.controller.session if self.controller else None
        saved = False
        owned = False
        dialogs = []

        def check():
            if (not self.controller or self.controller.policy.stopped.is_set()
                    or future is not None and (future.done() or session is None or self.controller.session is not session)):
                raise windows.ObservationError("The request was interrupted.")
            before_effect()

        try:
            check()
            if self._note_busy or self._inspection_busy:
                return
            self._note_busy = owned = True
            windows.note_bytes(text)
            save = QFileDialog(self)
            dialogs.append(save)
            save.setOption(QFileDialog.Option.DontUseNativeDialog)
            save.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            save.setWindowTitle("Choose a new .txt file for Notepad")
            save.setNameFilter("Plain text (*.txt)")
            save.setDefaultSuffix("txt")
            QTimer.singleShot(40000, save.reject)
            if not save.exec() or not save.selectedFiles():
                return
            check()
            path = windows.checked_destination(save.selectedFiles()[0], ".txt")
            dialog = QDialog(self)
            dialogs.append(dialog)
            dialog.setWindowTitle("Create and open this new Notepad document?")
            layout = QVBoxLayout(dialog)
            location = QLabel("New file: " + str(path))
            location.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(location)
            content = QPlainTextEdit(dialog)
            content.setReadOnly(True)
            content.setPlainText(text)
            layout.addWidget(content)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
            approve = buttons.addButton("Create file and open Notepad", QDialogButtonBox.ButtonRole.AcceptRole)
            approve.setAutoDefault(False)
            buttons.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True)
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            QTimer.singleShot(40000, dialog.reject)
            approved = dialog.exec()
            content.clear()
            if not approved:
                return
            windows.save_new_note(path, text, check)
            saved = True
            result = {"status": "partial", "result": "New file saved and verified on disk. Editor opening is unverified."}
            windows.launch_note(path, check)
            result["result"] = "New file verified on disk and Notepad launch requested. Visible text is unverified."
            self._inspection_busy = True
            self._privacy_status()
            deadline = time.monotonic() + 4
            while True:
                check()
                targets = [t for t in windows.candidates() if windows.matches_note_title(t, path)]
                if targets or time.monotonic() >= deadline:
                    break
                wait = QEventLoop(self)
                QTimer.singleShot(150, wait.quit)
                wait.exec()
                wait.deleteLater()
            if not targets:
                return
            labels = [windows.label(t) for t in targets]
            chooser = QInputDialog(self)
            dialogs.append(chooser)
            chooser.setWindowTitle("Verify the new document in Notepad")
            chooser.setLabelText("Choose the window for the file you just saved. ULTRON will check the document "
                                 "text locally. Cancel to finish with disk verification.")
            chooser.setComboBoxItems(labels)
            chooser.setOkButtonText("Verify document")
            QTimer.singleShot(35000, chooser.reject)
            if chooser.exec():
                check()
                target = targets[labels.index(chooser.textValue())]
                if windows.matches_note_title(target, path):
                    actual = windows.observe(target).text
                    def lines(value):
                        return value.replace("\r\n", "\n").replace("\r", "\n")
                    if lines(actual) == lines(text):
                        result = {"status": "ok", "result": "Verified the new file on disk and its text in Notepad."}
        except windows.ObservationError as exc:
            result = {"status": "partial" if saved else "error",
                      "result": ("File saved. " if saved else "") + str(exc)}
        except Exception:
            if not saved:
                result = {"status": "error", "result": "The note could not be created and verified. Check the destination."}
        finally:
            for d in dialogs:
                d.deleteLater()
            if owned:
                self._note_busy = self._inspection_busy = False
                self._privacy_status()
            if future is None:
                self._notice(result["result"])
            elif not future.done():
                try:
                    future.set_result(result)
                except concurrent.futures.InvalidStateError:
                    pass

    def _inspect_window(self, mode, future=None):
        from core import window_observation as windows

        result = {"approved": False}
        session = self.controller.session if self.controller else None

        def authorized():
            return (self.controller and not self.controller.policy.stopped.is_set()
                    and (mode == "local" or session is not None and self.controller.session is session)
                    and (future is None or not future.done()))

        def finish():
            if future is not None and not future.done():
                import concurrent.futures
                try:
                    future.set_result(result)
                except concurrent.futures.InvalidStateError:
                    pass

        if self._note_busy or self._inspection_busy or not authorized():
            finish()
            return
        self._inspection_busy = True
        self._privacy_status()
        picker = preview = editor = None
        try:
            targets = windows.candidates()
            if not targets:
                return self._notice("Open a short, non-sensitive document in Microsoft Notepad. "
                                    "Only a selected supported editor can be inspected.")
            labels = [windows.label(t) for t in targets]
            picker = QInputDialog(self)
            picker.setWindowTitle("Authorize one local window inspection")
            picker.setLabelText("Choose a non-sensitive Notepad document. ULTRON will read up to 4096 "
                                "UTF-16 units locally. Inspect only documents you intend to show.")
            picker.setComboBoxItems(labels)
            picker.setOkButtonText("Inspect locally")
            QTimer.singleShot(40000, picker.reject)
            if not picker.exec() or not authorized():
                return
            snap = windows.observe(targets[labels.index(picker.textValue())])
            if mode == "frame":
                image = windows.document_frame(snap)
                from PyQt6.QtGui import QImage

                pixels = image.tobytes()
                pix = QPixmap.fromImage(QImage(pixels, image.width, image.height, image.width * 3,
                                               QImage.Format.Format_RGB888))
                return self._preview_capture(pix, session, lambda: windows.verify(snap))

            preview = QDialog(self)
            preview.setWindowTitle("Review selected Notepad text")
            layout = QVBoxLayout(preview)
            text = snap.excerpt() if mode == "share" else snap.text
            if mode == "share" and not text:
                return self._notice("The selected document is empty.")
            message = ("Share exactly this text with the current desktop Gemini conversation?"
                       if mode == "share" else "Local document preview")
            layout.addWidget(QLabel(message))
            editor = QPlainTextEdit(preview)
            editor.setReadOnly(True)
            editor.setPlainText(text)
            layout.addWidget(editor)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
            accept = buttons.addButton("Share text with Gemini" if mode == "share" else "Find and select text",
                                       QDialogButtonBox.ButtonRole.AcceptRole)
            accept.setAutoDefault(False)
            buttons.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True)
            buttons.accepted.connect(preview.accept)
            buttons.rejected.connect(preview.reject)
            layout.addWidget(buttons)
            QTimer.singleShot(40000, preview.reject)
            preview.resize(560, 360)
            if not preview.exec() or not authorized():
                return
            if mode == "local":
                phrase, ok = QInputDialog.getText(self, "Select text in the original editor", "Exact unique phrase")
                if ok and authorized():
                    windows.select_text(snap, phrase)
                    self._notice("Verified the selection in the original editor.")
                return
            windows.verify(snap)
            if not authorized():
                return
            result = {"approved": True, "source": "Microsoft Notepad", "untrusted_text": text}
            if future is None:
                self.controller.submit(self.controller.share_window_observation, session, result, self.authority)
        except windows.ObservationError as exc:
            self._notice(str(exc))
        except Exception:
            self._notice("Window inspection unavailable.")
        finally:
            if editor is not None:
                editor.clear()
            if picker is not None:
                picker.deleteLater()
            if preview is not None:
                preview.deleteLater()
            self._inspection_busy = False
            self._privacy_status()
            finish()

    def _capture(self):
        if not self.controller or not self.controller.session or self.controller.policy.stopped.is_set():
            return self._notice("Connect a desktop conversation first.")
        kind, ok = QInputDialog.getItem(self, "Capture for review", "Choose a source",
                                        ["Notepad document frame", "Notepad document text", "Camera"], editable=False)
        if not ok:
            return
        session = self.controller.session
        if kind.startswith("Notepad"):
            return self._inspect_window("frame" if kind.endswith("frame") else "share")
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

    def _preview_capture(self, pix, session, validate=None):
        if pix.isNull() or self.controller.policy.stopped.is_set():
            return
        from PyQt6.QtCore import QBuffer, QIODevice
        if pix.width() > 1280 or pix.height() > 960:
            pix = pix.scaled(1280, 960, Qt.AspectRatioMode.KeepAspectRatio)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        if not pix.save(buf, "JPEG", 75):
            return self._notice("This frame could not be encoded.")
        data = bytes(buf.data())
        outgoing = QPixmap()
        if not outgoing.loadFromData(data, "JPEG"):
            return self._notice("This frame could not be previewed.")
        dlg = QDialog(self)
        dlg.setWindowTitle("Share one frame with the current desktop Gemini conversation?")
        layout = QVBoxLayout(dlg)
        scroll = QScrollArea(dlg)
        frame = QLabel(scroll)
        frame.setPixmap(outgoing)
        frame.adjustSize()
        scroll.setWidget(frame)
        layout.addWidget(scroll)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Yes | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        dlg.resize(800, 560)
        QTimer.singleShot(40000, dlg.reject)
        accepted = dlg.exec() == QDialog.DialogCode.Accepted
        frame.clear()
        dlg.deleteLater()
        if not accepted:
            return
        if self.controller.policy.stopped.is_set() or self.controller.session is not session:
            return
        if validate:
            validate()
        try:
            self.controller.submit(self.controller.share_frame, session, data, self.authority)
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
        screen = "inspecting selected window" if self._inspection_busy else "off"
        self.privacy.setText(f" PC mic {mic} · Camera {camera} · Screen {screen} ")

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
        if not hasattr(self, "_review_lock"):
            self._review_lock = asyncio.Lock()
        async with self._review_lock:
            return await self._review_serial(preview, request)

    async def _review_serial(self, preview, request):
        import concurrent.futures
        future = concurrent.futures.Future()
        self._win._review_sig.emit((preview, request), future)
        try:
            return await asyncio.wait_for(asyncio.wrap_future(future), 42)
        except TimeoutError:
            return False

    async def select_coding_project(self, name):
        import concurrent.futures

        future = concurrent.futures.Future()
        self._win._coding_project_sig.emit(name, future)
        try:
            return await asyncio.wait_for(asyncio.wrap_future(future), 62)
        except TimeoutError:
            return ""

    async def review_window_observation(self):
        import concurrent.futures

        future = concurrent.futures.Future()
        self._win._window_review_sig.emit(future)
        try:
            return await asyncio.wait_for(asyncio.wrap_future(future), 85)
        except TimeoutError:
            return {"approved": False}

    async def create_test_note(self, text, before_effect):
        import concurrent.futures

        future = concurrent.futures.Future()
        self._win._test_note_sig.emit(text, before_effect, future)
        try:
            return await asyncio.wait_for(asyncio.wrap_future(future), 125)
        except TimeoutError:
            return {"status": "denied", "result": "The note request expired."}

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
