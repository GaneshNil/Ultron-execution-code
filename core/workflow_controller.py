"""Native desktop lifecycle for multi-step work; remote clients receive status only."""
import asyncio
import os
import sqlite3
import sys

from core.coding_tasks import CodingTaskError
from core.conversation import clean_transcript, send_text
from core.policy import audit
from core.tool_dispatch import ToolReply
from core.workflow_actions import BoundWorkflow, capacity, concurrency_limit
from core.workflows import WORKFLOW_TOOL, Workflow, WorkflowFailure, parse_plan


class WorkflowController:
    def __init__(self, runtime):
        self.runtime = runtime
        self.flow = self.task = None
        self.allowed = True
        self._delivery = self._latest = None

    def _save(self, state):
        self.runtime.workspace.save_workflow(state)
        steps = state["steps"]
        finished = sum(s["status"] not in ("pending", "running") for s in steps)
        self._latest = {"type": "workflow", "state": state["status"], "finished": finished, "total": len(steps)}
        if self._delivery is None or self._delivery.done():
            self._delivery = asyncio.create_task(self._publish())

    async def _publish(self):
        while self._latest is not None:
            payload, self._latest = self._latest, None
            try:
                await self.runtime._services.broadcast(payload)
            except Exception:
                audit("unavailable", "desktop", "workflow_status", 0)

    async def close(self):
        if self._delivery is not None:
            await asyncio.gather(self._delivery, return_exceptions=True)

    def enabled(self):
        return self.allowed and os.environ.get("ULTRON_DISABLE_WORKFLOWS") != "1"

    def busy(self):
        return self.task is not None and not self.task.done()

    def manage(self, action, args, authority):
        runtime = self.runtime
        runtime.policy.require_hud(authority)
        if action == "workflow_settings":
            return {"enabled": self.enabled(), "locked": os.environ.get("ULTRON_DISABLE_WORKFLOWS") == "1"}
        if action == "workflow_enable":
            if len(args) != 1 or type(args[0]) is not bool:
                raise ValueError("Choose whether to enable autonomous work.")
            if args[0] and os.environ.get("ULTRON_DISABLE_WORKFLOWS") == "1":
                raise ValueError("Autonomous work is disabled by the launch environment.")
            self.allowed = args[0]
            if not self.allowed:
                if self.busy() and self.flow.status in ("awaiting_approval", "running", "paused"):
                    self.manage("workflow_cancel", (self.flow.id,), authority)
                if runtime._coding_task and not runtime._coding_task.done():
                    runtime._coding_task.cancel()
            return "Autonomous work enabled." if self.allowed else "Autonomous work disabled."
        if action == "workflow_status":
            history = runtime.workspace.workflow_history() if runtime.workspace else []
            state = (self.flow.snapshot(private=True) if self.flow else
                     history[0] if history else {"id": "", "status": "idle", "steps": []})
            return {**state, "history": [r for r in history if r["id"] != state["id"]]}
        if not self.flow or args != (self.flow.id,):
            raise ValueError("This workflow selection is stale.")
        preparing = self.flow.status == "awaiting_approval"
        status = self.flow.control(action.removeprefix("workflow_"))
        if action == "workflow_cancel" and preparing and self.task:
            self.task.cancel()
            self.flow.finish_early("cancelled")
        return f"Workflow {status}."

    def propose(self, call):
        runtime = self.runtime
        try:
            if (sys.platform != "win32" or not self.enabled() or runtime.workspace is None
                    or runtime.session is None or runtime.policy.stopped.is_set()):
                raise ValueError("Workflows require an enabled Windows desktop session and a private Workspace.")
            if self.busy() or runtime._coding_task and not runtime._coding_task.done():
                raise ValueError("Another workflow or coding task is already active.")
            objective, steps = parse_plan(call.args)
            flow = Workflow(objective, steps, save=self._save,
                            limit=concurrency_limit(), capacity=capacity)
            flow.checkpoint()
            self.flow = flow
            self.task = asyncio.create_task(self._run(flow, runtime.session))
            return ToolReply(call.id, call.name, {"status": "pending", "result":
                             "Waiting for native plan approval. Open Workflow for progress and verified results."})
        except ValueError as error:
            return ToolReply(call.id, call.name, {"status": "error", "result": str(error)})
        except sqlite3.Error:
            return ToolReply(call.id, call.name, {"status": "error", "result": "Workflow storage is unavailable."})

    async def _run(self, flow, session):
        runtime = self.runtime
        binding = BoundWorkflow(runtime, flow, session)
        approved = False
        try:
            preview = await binding.prepare()
            launches = [(s.operation, binding.apps[s.id].id if s.id in binding.apps else "") for s in flow.steps]
            basic = runtime.policy.allows_basic_launch_plan(launches, runtime.ui.authority)
            if not basic and not await runtime.ui.review("Run this Windows workflow?\n\n" + preview
                                                         + "\n\nGemini receives the final status and step counts. "
                                                         "Detailed results stay in the desktop Workflow panel."):
                flow.finish_early("cancelled")
                return
            binding.check()
            runtime.policy.reserve_workflow(flow, runtime.ui.authority)
            approved = True
            audit("approved_low_risk" if basic else "approved", "hud", WORKFLOW_TOOL, 1 if basic else 3)
            await flow.run(binding.execute, binding.resources)
        except asyncio.CancelledError:
            if flow.status in ("awaiting_approval", "cancelling"):
                flow.finish_early("cancelled" if flow.cancelled else "interrupted")
            raise
        except Exception as exc:
            if isinstance(exc, sqlite3.Error):
                flow.status = "interrupted"
                audit("unavailable", "desktop", "workflow_storage", 2)
            elif flow.status == "awaiting_approval":
                flow.finish_early("blocked")
            detail = str(exc) if isinstance(exc, (ValueError, WorkflowFailure, CodingTaskError, PermissionError)) else "Workflow unavailable."
            runtime.ui.write_log("Workflow: " + clean_transcript(detail))
        finally:
            audit(flow.status, "desktop", WORKFLOW_TOOL, 3)
            binding.stop.set()
            runtime.policy.release_workflow(flow)
            if not runtime.policy.stopped.is_set():
                state = flow.snapshot(private=True)
                lines = [f"{s['name']}: {s['status']} {s['detail'][:450]}" for s in state["steps"]]
                runtime.ui.show_content("Workflow " + flow.status, clean_transcript("\n".join(lines)))
                runtime.ui.write_log(f"Workflow {flow.status}. Open Workflow for step details.")
                if approved and session is runtime.session:
                    verified = sum(s["status"] == "completed" for s in state["steps"])
                    try:
                        async with asyncio.timeout(3):
                            await send_text(session, f"Local workflow ended with status {flow.status}. "
                                            f"{verified} of {len(state['steps'])} steps completed verification. "
                                            "Tell the user the outcome. Detailed results are in Workflow.")
                    except Exception:
                        audit("unavailable", "desktop", "workflow_notification", 0)
