"""Application authority for model tools. Only native UI receives the approval callback."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import logging
import secrets
import threading
import time
from types import MappingProxyType

from core.workspace import filename

LOG = logging.getLogger("ultron.security")
if not LOG.handlers:
    import sys
    LOG.addHandler(logging.StreamHandler() if sys.stderr is not None else logging.NullHandler())
LOG.setLevel(logging.INFO)
LOG.propagate = False


def configure_audit(root):
    from logging.handlers import RotatingFileHandler
    from core.workspace import ordinary_path
    path = root / "audit.log"
    for candidate in (path, root / "audit.log.1", root / "audit.log.2"):
        ordinary_path(candidate, file=True)
    if not any(isinstance(h, RotatingFileHandler) and h.baseFilename == str(path) for h in LOG.handlers):
        handler = RotatingFileHandler(path, maxBytes=256 * 1024, backupCount=2, encoding="utf8")
        LOG.addHandler(handler)
        return handler


def audit(event, source, operation, risk, correlation=None):
    LOG.info("%s id=%s source=%s operation=%s risk=R%d event=%s",
             datetime.now(timezone.utc).isoformat(), correlation or secrets.token_hex(6),
             source, operation, risk, event)


class Denied(PermissionError):
    pass


@dataclass(frozen=True)
class Operation:
    risk: int
    fields: tuple
    description: str
    timeout: float = 3


OPERATIONS = MappingProxyType({
    "system_status": Operation(0, (), "Read aggregate CPU, RAM, uptime and process count."),
    "open_app": Operation(1, ("app_name",), "Open Calculator or Notepad on Windows."),
    "desktop_control": Operation(1, ("action",), "Adjust Windows audio by one volume_up, volume_down or volume_mute step."),
    "web_search": Operation(3, ("query",), "Open a Google search in the default browser after local approval."),
    "weather_report": Operation(3, ("city",), "Open a Google weather search after local approval."),
    "browser_control": Operation(3, ("site",), "Open the Google, YouTube or Wikipedia homepage in your default browser."),
    "youtube_video": Operation(3, ("query",), "Search YouTube in the default browser."),
    "flight_finder": Operation(3, ("query",), "Open a Google Flights search. Booking requires manual interaction."),
    "send_message": Operation(3, ("phone", "message"), "Open a WhatsApp draft for this international number. Review and send manually."),
    "save_memory": Operation(2, ("name", "content"), "Save or update a personal note for future desktop Gemini conversations."),
    "code_helper": Operation(2, ("name", "content"), "Save a generated code draft for local review."),
    "file_processor": Operation(3, ("name",), "Share a local workspace UTF-8 file with Gemini for text analysis."),
    "dev_agent": Operation(2, ("name", "content"), "Save generated source as an inert draft in the ULTRON workspace. Never execute it."),
    "file_controller": Operation(2, ("name", "content"), "Create a new UTF-8 text file in the ULTRON workspace."),
    "read_draft": Operation(3, ("name",), "Share a local workspace text draft with this Gemini conversation for review."),
})


def validate(name, args):
    op = OPERATIONS.get(name)
    if not op or type(args) is not dict or args.keys() != set(op.fields):
        raise Denied("Unsupported operation or arguments.")
    for k, v in args.items():
        if type(v) is not str or not v.strip() or len(v) > (32768 if k == "content" else 240):
            raise Denied("Invalid argument.")
        allow_layout = k == "content" and name != "save_memory"
        if any(not c.isprintable() and not (allow_layout and c in "\n\r\t") for c in v):
            raise Denied("Invalid argument.")
    if name == "open_app" and args["app_name"] not in ("calculator", "notepad"):
        raise Denied("Unsupported application.")
    if name == "desktop_control" and args["action"] not in ("volume_up", "volume_down", "volume_mute"):
        raise Denied("Unsupported desktop action.")
    if name == "browser_control" and args["site"] not in ("google", "youtube", "wikipedia"):
        raise Denied("Unsupported site.")
    if name == "send_message":
        import re
        if not re.fullmatch(r"\+[1-9][0-9]{6,14}", args["phone"]):
            raise Denied("An international phone number is required.")
    if name == "save_memory" and len(args["content"]) > 380:
        raise Denied("Memory entry too long.")
    if "name" in args:
        filename(args["name"])
    return json.dumps(args, sort_keys=True, ensure_ascii=True)


@dataclass(frozen=True)
class Request:
    id: str
    operation: str
    encoded: str
    expires: float
    resource: str = ""


class Policy:
    def __init__(self, clock=time.monotonic, *, hud=None):
        self.__hud = hud if hud is not None else object()
        self.clock = clock
        self.stopped = threading.Event()
        self._lock = threading.RLock()
        self._pending = {}
        self._approved = set()
        self._allow_low = False

    def require_hud(self, authority):
        if authority is not self.__hud or self.stopped.is_set():
            raise Denied("Native desktop authority required.")

    def configure_low_risk(self, enabled, authority=None):
        self.require_hud(authority)
        self._allow_low = bool(enabled)
        audit("configured", "hud", "low_risk", 1)

    def prepare(self, name, args, workspace=None):
        with self._lock:
            try:
                encoded = validate(name, args)
                if self.stopped.is_set():
                    raise Denied("Emergency stop is active.")
            except (Denied, ValueError):
                audit("deny", "model", name if name in OPERATIONS else "unknown", 4)
                raise
            self._expire()
            if len(self._pending) >= 8:
                raise Denied("Too many pending requests.")
            resource = ""
            if name in ("read_draft", "file_processor"):
                if workspace is None:
                    raise Denied("Workspace unavailable.")
                try:
                    resource = sha256(workspace.read("desktop", args["name"])).hexdigest()
                except FileNotFoundError:
                    audit("missing", "model", name, OPERATIONS[name].risk)
                    raise Denied("File not found in desktop workspace.") from None
            if name == "save_memory" and workspace:
                try:
                    resource = sha256(workspace.read("memory", args["name"])).hexdigest()
                except FileNotFoundError:
                    pass
            req = Request(secrets.token_urlsafe(18), name, encoded, self.clock() + 45, resource)
            self._pending[req.id] = req
            audit("requested", "model", name, OPERATIONS[name].risk, req.id)
            return req

    def _expire(self):
        for key, req in tuple(self._pending.items()):
            if self.clock() >= req.expires:
                self.discard(key)

    def needs_review(self, req):
        return OPERATIONS[req.operation].risk >= (2 if self._allow_low else 1)

    def confirm_from_hud(self, req, authority=None):
        self.require_hud(authority)
        with self._lock:
            self._expire()
            if self._pending.get(req.id) != req or self.stopped.is_set():
                return False
            self._approved.add(req.id)
            audit("approved", "hud", req.operation, OPERATIONS[req.operation].risk, req.id)
            return True

    def discard(self, key):
        with self._lock:
            self._pending.pop(key, None)
            self._approved.discard(key)

    def execute(self, req, args, workspace):
        # Claim once under the lock so a stalled OS handoff cannot block the stop button.
        with self._lock:
            approved = req.id in self._approved
            pending = self._pending.get(req.id)
            self.discard(req.id)
            if (pending != req or self.clock() >= req.expires or self.stopped.is_set()
                    or req.encoded != validate(req.operation, args)
                    or self.needs_review(req) and not approved):
                audit("deny", "model", req.operation if pending == req else "unknown", 4)
                raise Denied("Request expired, changed or lacks local approval.")
        args = json.loads(req.encoded)  # Execute the immutable preview, even if the caller mutates its dictionary.
        op = req.operation
        if self.stopped.is_set():
            raise Denied("Emergency stop is active.")
        try:
            if op == "save_memory":
                workspace.save_note(args["name"], args["content"].encode(), req.resource)
                result = "Saved for future desktop conversations."
            elif op in ("dev_agent", "code_helper", "file_controller"):
                workspace.add("desktop", args["name"], args["content"].encode())
                result = "Created in local ULTRON workspace."
            elif op in ("read_draft", "file_processor"):
                data = workspace.read("desktop", args["name"])
                if sha256(data).hexdigest() != req.resource:
                    raise Denied("File changed after review.")
                result = {"untrusted_document": data.decode()}
            elif op == "system_status":
                from actions.system_monitor import get_system_status
                result = get_system_status()
            else:
                from core.windows_actions import apply
                result = apply(req, args, _authority)
        except Exception:
            audit("failed", "model", op, OPERATIONS[op].risk, req.id)
            raise
        audit("completed", "model", op, OPERATIONS[op].risk, req.id)
        return result

    def invalidate_requests(self):
        with self._lock:
            self._pending.clear()
            self._approved.clear()

    def stop(self):
        self.stopped.set()
        self.invalidate_requests()
        audit("stopped", "hud", "emergency_stop", 0)


_authority = object()
