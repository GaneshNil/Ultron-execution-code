"""Application authority for model tools. Only native UI receives the approval callback."""
import json
import logging
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from types import MappingProxyType

from core import windows_actions
from core.errors import CapabilityUnavailable, Denied, ExecutionBusy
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


@dataclass
class Execution:
    """A request's worker state. The policy lock protects claim and settlement."""

    request_id: str
    deadline: float
    cancelled: threading.Event = field(default_factory=threading.Event, init=False)
    started: bool = field(default=False, init=False)
    finished: bool = field(default=False, init=False)
    reported: bool = field(default=False, init=False)


class Policy:
    def __init__(self, clock=time.monotonic, *, hud=None, registry=OPERATIONS, platform=None):
        self.__hud = hud if hud is not None else object()
        self.operations = MappingProxyType(dict(registry))
        self.__native_authority = object()
        self.__native_executor = windows_actions._NativeExecutor(self.__native_authority, platform)
        self.clock = clock
        self.stopped = threading.Event()
        self._lock = threading.RLock()
        self._pending = {}
        self._active = {}
        self._mutation = None
        self._approved = set()
        self._allow_low = False

    def require_hud(self, authority):
        if authority is not self.__hud or self.stopped.is_set():
            raise Denied("Native desktop authority required.")

    def configure_low_risk(self, enabled, authority=None):
        self.require_hud(authority)
        self._allow_low = bool(enabled)
        audit("configured", "hud", "low_risk", 1)

    def prepare(self, name, args, workspace=None, *, source="desktop_model", correlation=None):
        correlation = correlation or secrets.token_urlsafe(18)
        with self._lock:
            try:
                encoded = validate(name, args, self.operations)
                if source != "desktop_model" or source not in self.operations[name].sources:
                    raise Denied("Source cannot use this operation.")
                if self.stopped.is_set():
                    raise Denied("Emergency stop is active.")
            except (Denied, ValueError):
                audit("deny", "model", name if isinstance(name, str) and name in self.operations else "unknown", 4, correlation)
                raise
            self._expire()
            op = self.operations[name]
            if op.mutates and self._mutation is not None:
                audit("busy", "model", name, op.risk, correlation)
                raise ExecutionBusy("A previous action is still running. Wait for its outcome.")
            if len(self._pending) + len(self._active) >= 8:
                raise Denied("Too many pending requests.")
            resource = ""
            if op.resource_owner == "desktop" and workspace is None:
                raise CapabilityUnavailable("Workspace unavailable.")
            if op.resource_owner and workspace is not None:
                try:
                    resource = sha256(workspace.read(op.resource_owner, args["name"])).hexdigest()
                except FileNotFoundError:
                    if op.resource_owner == "desktop":
                        audit("missing", "model", name, op.risk, correlation)
                        raise Denied("File not found in desktop workspace.") from None
            req = Request(correlation, name, encoded, self.clock() + 45, resource)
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

    def abandon(self, request, execution, event):
        """Revoke a queued claim or signal a running worker from the event loop."""
        with self._lock:
            if execution.finished:
                return True, execution.started
            if not execution.reported:
                audit(event, "model", request.operation, self.operations[request.operation].risk, request.id)
                execution.reported = True
            execution.cancelled.set()
            self.discard(request.id)
            return False, execution.started

    def execute(self, req, args, workspace, *, execution=None):
        if execution is None:
            execution = Execution(req.id, req.expires)
        elif execution.request_id != req.id:
            raise Denied("Invalid execution context.")

        def before_effect():
            if (execution.finished or execution.cancelled.is_set() or self.stopped.is_set()
                    or self.clock() >= min(execution.deadline, req.expires)):
                raise Denied("Execution was stopped or expired.")

        spec = self.operations.get(req.operation)
        claimed = False
        outcome = "failed"
        native_called = False
        try:
            # Reserve mutating work with the grant. Stop can still signal the worker
            # because the lock is released before touching adapters or storage.
            with self._lock:
                approved = req.id in self._approved
                pending = self._pending.get(req.id)
                self.discard(req.id)
                if (pending != req or req.encoded != validate(req.operation, args, self.operations)
                        or self.needs_review(req) and not approved):
                    audit("deny", "model", req.operation if pending == req else "unknown", 4, req.id)
                    raise Denied("Request expired, changed or lacks local approval.")
                before_effect()
                if spec.mutates:
                    if self._mutation is not None:
                        audit("busy", "model", req.operation, spec.risk, req.id)
                        raise ExecutionBusy("A previous action is still running. Wait for its outcome.")
                    self._mutation = req.id
                self._active[req.id] = execution
                execution.started = claimed = True

            payload = MappingProxyType(json.loads(req.encoded))

            def native():
                nonlocal native_called
                if not spec.native_capability or native_called:
                    raise Denied("Native action denied.")
                native_called = True
                return windows_actions.apply(req, payload, self.__native_authority,
                                             executor=self.__native_executor, before_effect=before_effect)

            before_effect()
            if spec.dependency == "workspace" and workspace is None:
                raise CapabilityUnavailable("Workspace unavailable.")
            result = spec.handler(workspace, req, payload, native, before_effect)
            if not spec.accepts_result(result):
                raise RuntimeError("Tool returned an unexpected result.")
            outcome = "completed"
            return result
        except Exception as exc:
            if not claimed and not isinstance(exc, (Denied, ValueError)):
                audit("failed", "model", req.operation if spec else "unknown", spec.risk if spec else 4, req.id)
            raise
        finally:
            with self._lock:
                execution.finished = True
                if claimed:
                    audit(outcome, "model", req.operation, spec.risk, req.id)
                    self._active.pop(req.id, None)
                    if self._mutation == req.id:
                        self._mutation = None

    def invalidate_requests(self):
        with self._lock:
            self._pending.clear()
            self._approved.clear()
            for execution in self._active.values():
                execution.cancelled.set()

    def stop(self):
        self.stopped.set()
        self.invalidate_requests()
        audit("stopped", "hud", "emergency_stop", 0)
