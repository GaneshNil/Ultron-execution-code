"""Serialize model tool outcomes without losing track of a blocking worker."""
import asyncio
import json
import secrets
from dataclasses import dataclass
from functools import partial

from core import app_catalog
from core.errors import CapabilityUnavailable, Denied, ExecutionBusy
from core.policy import CURRENT_REQUEST, Execution, audit


@dataclass(frozen=True)
class ToolReply:
    id: str | None
    name: str
    response: dict


def _observe_completion(future):
    if not future.cancelled():
        future.exception()


async def _desktop_dispatch(fc, policy, desktop, correlation):
    risk = policy.request_desktop(fc.name, fc.args if fc.args is not None else {}, correlation)
    token = CURRENT_REQUEST.set(correlation)
    try:
        reply = await desktop(fc)
        status = reply.response.get("status")
        if status in ("ok", "partial"):
            audit("approved", "hud", fc.name, risk)
        event = {"ok": "completed", "denied": "deny", "pending": "pending", "partial": "partial"}.get(status, "failed")
        audit(event, "desktop", fc.name, risk)
        return ToolReply(reply.id, reply.name, {**reply.response, "request_id": correlation})
    except asyncio.CancelledError:
        audit("cancelled", "desktop", fc.name, risk)
        raise
    except Exception:
        audit("failed", "desktop", fc.name, risk)
        return ToolReply(fc.id, fc.name, {"status": "error", "result": "Desktop operation unavailable.",
                                         "request_id": correlation})
    finally:
        CURRENT_REQUEST.reset(token)


async def dispatch_tool(fc, *, policy, workspace, review, session, desktop=None):
    request = execution = worker = None
    correlation = secrets.token_urlsafe(18)
    spec = policy.operations.get(fc.name) if isinstance(fc.name, str) else None
    audit_name = fc.name if spec else "unknown"
    risk = spec.risk if spec else 4
    status, code = "error", "unavailable"
    details = {}
    try:
        bound_session = session()
        if bound_session is None:
            raise Denied("No active desktop session.")
        if desktop is not None:
            return await _desktop_dispatch(fc, policy, desktop, correlation)
        args = {} if fc.args is None else fc.args
        if fc.name == "open_app" or spec and spec.dependency == "host":
            preparing = asyncio.create_task(asyncio.to_thread(policy.prepare, fc.name, args, workspace,
                                                              correlation=correlation))
            try:
                request = await asyncio.shield(preparing)
            except asyncio.CancelledError:
                def retire(future):
                    _observe_completion(future)
                    policy.discard(correlation)
                preparing.add_done_callback(retire)
                raise
        else:
            request = policy.prepare(fc.name, args, workspace, correlation=correlation)
        risk = request.risk
        if bound_session is not session():
            raise Denied("Desktop session changed.")
        if policy.needs_review(request):
            preview = (f"Gemini requests {request.operation}\n{spec.description}"
                       "\nExact arguments\n" + json.dumps(args, ensure_ascii=True, indent=2))
            if request.selection:
                preview += "\n" + request.selection.preview()
            if request.app:
                preview += "\n" + app_catalog.launch_preview(request.app)
            if request.resource and request.operation == "save_memory":
                old = workspace.read("memory", args["name"])
                preview += "\nPrevious value\n" + json.dumps(old.decode())
            if request.resource:
                preview += "\nFile SHA-256 " + request.resource
            if not await review(preview, request):
                audit("cancelled", "hud", request.operation, risk, request.id)
                raise Denied("Cancelled by user.")
        if bound_session is not session():
            raise Denied("Desktop session changed.")

        execution = Execution(request.id, policy.clock() + spec.timeout)
        loop = asyncio.get_running_loop()
        worker = loop.run_in_executor(None, partial(policy.execute, request, args, workspace, execution=execution))
        worker.add_done_callback(_observe_completion)
        done, _ = await asyncio.wait({worker}, timeout=spec.timeout)
        finished, started = (True, True) if done else policy.abandon(request, execution, "timeout")
        if finished:
            result = await asyncio.shield(worker)
            status, code = "ok", "completed"
        else:
            code = "timeout"
            details["retryable"] = False
            if started and spec.mutates:
                status = "indeterminate"
                result = "Action may still complete. Wait for the pending action to finish and verify its outcome before requesting it again."
            elif started:
                result = "The tool result was unavailable at the deadline."
            else:
                result = "Action was cancelled before execution."
    except asyncio.CancelledError:
        if worker is not None:
            policy.abandon(request, execution, "cancelled")
        elif request:
            audit("cancelled", "model", request.operation, risk, request.id)
        raise
    except app_catalog.LaunchUnverified as exc:
        status, code, result = "indeterminate", "unverified", str(exc)
        details["retryable"] = False
    except ExecutionBusy as exc:
        result = str(exc)
        code = "busy"
        details["retryable"] = False
    except CapabilityUnavailable as exc:
        result = str(exc)
    except Denied as exc:
        result = "Action denied: " + str(exc)
        code = "denied"
    except Exception as exc:
        if worker is None:
            audit("failed", "model", audit_name, risk, correlation)
        if isinstance(exc, TimeoutError):
            result = "The operation's dependency timed out."
        elif isinstance(exc, (PermissionError, TypeError, ValueError)):
            result = "Action denied, cancelled, or expired."
            code = "denied"
        else:
            result = "Action unavailable."
    finally:
        if request:
            policy.discard(request.id)
    return ToolReply(fc.id, fc.name, {"result": result, "status": status, "code": code,
                                     "request_id": correlation, **details})
