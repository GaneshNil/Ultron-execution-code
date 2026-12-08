"""Serialize model tool outcomes without changing the legacy result payload."""
import asyncio
import json
from dataclasses import dataclass

from core.errors import CapabilityUnavailable, Denied
from core.policy import audit


@dataclass(frozen=True)
class ToolReply:
    id: str | None
    name: str
    response: dict


async def dispatch_tool(fc, *, policy, workspace, review, session):
    request = None
    status, code = "error", "unavailable"
    bound_session = session()
    try:
        if bound_session is None:
            raise Denied("No active desktop session.")
        args = dict(fc.args or {})
        request = policy.prepare(fc.name, args, workspace)
        spec = policy.operations[request.operation]
        if policy.needs_review(request):
            preview = (f"Gemini requests {request.operation}\n{spec.description}"
                       "\nExact arguments\n" + json.dumps(args, ensure_ascii=True, indent=2))
            if request.resource and request.operation == "save_memory":
                old = workspace.read("memory", args["name"])
                preview += "\nPrevious value\n" + json.dumps(old.decode())
            if request.resource:
                preview += "\nFile SHA-256 " + request.resource
            if not await review(preview, request):
                audit("cancelled", "hud", request.operation, spec.risk, request.id)
                raise Denied()
        if bound_session is not session():
            raise Denied("Desktop session changed.")
        async with asyncio.timeout(spec.timeout):
            result = await asyncio.to_thread(policy.execute, request, args, workspace)
        status, code = "ok", "completed"
    except TimeoutError:
        result = "Action timed out. Check the desktop before retrying an OS handoff."
        code = "timeout"
    except CapabilityUnavailable as exc:
        result = str(exc)
    except Denied as exc:
        result = "Action denied: " + str(exc)
        code = "denied"
    except (PermissionError, TypeError, ValueError):
        result = "Action denied, cancelled, or expired."
        code = "denied"
    except Exception:
        result = "Action unavailable."
    finally:
        if request:
            policy.discard(request.id)
    return ToolReply(fc.id, fc.name, {"result": result, "status": status, "code": code})
