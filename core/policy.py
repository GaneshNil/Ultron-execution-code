"""Application authority for model tools. Only native UI receives the approval callback."""
import json
import logging
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from types import MappingProxyType

from core.errors import CapabilityUnavailable, Denied
from core.tools import OPERATIONS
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
             datetime.now(UTC).isoformat(), correlation or secrets.token_hex(6),
             source, operation, risk, event)


def validate(name, args, registry=OPERATIONS):
    op = registry.get(name) if isinstance(name, str) else None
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
    def __init__(self, clock=time.monotonic, *, hud=None, registry=OPERATIONS, platform=None):
        self.__hud = hud if hud is not None else object()
        self.operations = MappingProxyType(dict(registry))
        self._platform = platform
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

    def prepare(self, name, args, workspace=None, *, source="desktop_model"):
        with self._lock:
            try:
                encoded = validate(name, args, self.operations)
                if source != "desktop_model" or source not in self.operations[name].sources:
                    raise Denied("Source cannot use this operation.")
                if self.stopped.is_set():
                    raise Denied("Emergency stop is active.")
            except (Denied, ValueError):
                audit("deny", "model", name if isinstance(name, str) and name in self.operations else "unknown", 4)
                raise
            self._expire()
            if len(self._pending) >= 8:
                raise Denied("Too many pending requests.")
            resource = ""
            op = self.operations[name]
            if op.resource_owner == "desktop" and workspace is None:
                raise CapabilityUnavailable("Workspace unavailable.")
            if op.resource_owner and workspace is not None:
                try:
                    resource = sha256(workspace.read(op.resource_owner, args["name"])).hexdigest()
                except FileNotFoundError:
                    if op.resource_owner == "desktop":
                        audit("missing", "model", name, op.risk)
                        raise Denied("File not found in desktop workspace.") from None
            req = Request(secrets.token_urlsafe(18), name, encoded, self.clock() + 45, resource)
            self._pending[req.id] = req
            audit("requested", "model", name, op.risk, req.id)
            return req

    def _expire(self):
        for key, req in tuple(self._pending.items()):
            if self.clock() >= req.expires:
                self.discard(key)

    def needs_review(self, req):
        return self.operations[req.operation].risk >= (2 if self._allow_low else 1)

    def confirm_from_hud(self, req, authority=None):
        self.require_hud(authority)
        with self._lock:
            self._expire()
            if self._pending.get(req.id) != req or self.stopped.is_set():
                return False
            self._approved.add(req.id)
            audit("approved", "hud", req.operation, self.operations[req.operation].risk, req.id)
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
                    or req.encoded != validate(req.operation, args, self.operations)
                    or self.needs_review(req) and not approved):
                audit("deny", "model", req.operation if pending == req else "unknown", 4)
                raise Denied("Request expired, changed or lacks local approval.")
        args = json.loads(req.encoded)  # Execute the immutable preview, even if the caller mutates its dictionary.
        op = req.operation
        if self.stopped.is_set():
            raise Denied("Emergency stop is active.")
        try:
            spec = self.operations[op]
            if spec.dependency == "workspace" and workspace is None:
                raise CapabilityUnavailable("Workspace unavailable.")
            result = spec.handler(workspace, req, args, self._execute_native)
            if not spec.accepts_result(result):
                raise RuntimeError("Tool returned an unexpected result.")
        except Exception:
            audit("failed", "model", op, self.operations[op].risk, req.id)
            raise
        audit("completed", "model", op, spec.risk, req.id)
        return result

    def _execute_native(self, req, args):
        from core.windows_actions import apply

        if self._platform is None:
            return apply(req, args, _authority)
        return apply(req, args, _authority, platform=self._platform)

    def invalidate_requests(self):
        with self._lock:
            self._pending.clear()
            self._approved.clear()

    def stop(self):
        self.stopped.set()
        self.invalidate_requests()
        audit("stopped", "hud", "emergency_stop", 0)


_authority = object()
