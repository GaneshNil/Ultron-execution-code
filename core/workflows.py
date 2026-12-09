"""Validate a closed task vocabulary and schedule approved work on the Live loop."""
import asyncio
import re
from dataclasses import dataclass
from uuid import uuid4

from core.workspace import filename

CRITERIA = {
    "inspect_project": "Check the selected Git root and identify known project manifests",
    "coding_task": "Verify local changes and passing sandboxed tests, then obtain review",
    "review_project": "Require an independent read-only agent adapter and a verified review",
    "open_app": "Verify a visible window for the selected installed application",
    "research_topic": "Retrieve a sourced introduction for the named English Wikipedia article",
    "write_report": "Save UTF-8 text to the desktop Workspace and compare the stored bytes",
    "make_slides": "Save a printable HTML slide deck to Workspace and compare the stored bytes",
}
PROJECT_OPS = {"inspect_project", "coding_task", "review_project"}
OUTPUT_OPS = {"write_report", "make_slides"}
MAX_STEPS = 12
WORKFLOW_TOOL = "plan_desktop_workflow"
WORKFLOW_DECLARATION = {
    "name": WORKFLOW_TOOL,
    "description": "Plan the user's Windows task. Name projects by label; the user selects local checkouts. "
    "Use discovered references as project targets. For an independent read-only Codex review use review_project. Other reviewers require verified adapters. "
    "Use exact app names, English Wikipedia article titles, or new Workspace filenames (.txt/.md, slides .html). "
    "Use text for coding objectives and optional notes or slide title. A write_report with when=on_failure "
    "runs only after its dependencies settle and at least one fails. Only output steps consume dependency text. "
    "Never invent an approval, article result, application capability or test outcome.",
    "parameters": {"type": "OBJECT", "required": ["objective", "steps"], "properties": {
        "objective": {"type": "STRING"}, "steps": {"type": "ARRAY", "items": {
            "type": "OBJECT", "required": ["id", "operation", "target"], "properties": {
                "id": {"type": "STRING"}, "operation": {"type": "STRING", "enum": list(CRITERIA)},
                "target": {"type": "STRING"}, "text": {"type": "STRING"},
                "after": {"type": "ARRAY", "items": {"type": "STRING"}},
                "when": {"type": "STRING", "enum": ["on_success", "on_failure"]},
                "agent": {"type": "STRING", "enum": ["auto", "codex", "antigravity", "opencode"]},
            }}}}},
}


@dataclass(frozen=True)
class Step:
    id: str
    operation: str
    target: str
    text: str
    after: tuple
    agent: str
    when: str


def _text(value, limit, multiline=False):
    if not isinstance(value, str) or not 0 < len(value.strip()) <= limit or any(
        not c.isprintable() and not (multiline and c in "\n\t") for c in value
    ):
        raise ValueError("Invalid or overlong workflow field.")
    return value.strip()


def parse_plan(args):
    if type(args) is not dict or args.keys() != {"objective", "steps"}:
        raise ValueError("Provide a workflow objective and steps.")
    objective = _text(args["objective"], 700)
    rows = args["steps"]
    if type(rows) is not list or not 1 <= len(rows) <= MAX_STEPS:
        raise ValueError(f"Use between 1 and {MAX_STEPS} steps.")
    steps, ids, outputs = [], set(), set()
    for row in rows:
        if type(row) is not dict or row.keys() - {"id", "operation", "target", "text", "after", "agent", "when"}:
            raise ValueError("Unsupported workflow fields.")
        ident = _text(row.get("id"), 32)
        op = _text(row.get("operation"), 32)
        target = _text(row.get("target"), 120)
        if not re.fullmatch(r"[a-z][a-z0-9_]*", ident) or ident in ids or op not in CRITERIA:
            raise ValueError("Unknown operation or invalid/duplicate step ID.")
        body = _text(row["text"], 1800, True) if "text" in row else ""
        agent = row.get("agent", "auto")
        if (agent not in ("auto", "codex", "antigravity", "opencode")
                or "agent" in row and op not in ("coding_task", "review_project")
                or body and op not in OUTPUT_OPS | {"coding_task", "review_project"} or op == "coding_task" and not body):
            raise ValueError("Provide arguments supported by this operation.")
        deps = row.get("after", [])
        if (type(deps) is not list or len(deps) > MAX_STEPS or any(type(d) is not str for d in deps)
                or len(set(deps)) != len(deps)):
            raise ValueError("Invalid step dependencies.")
        when = row.get("when", "on_success")
        if when not in ("on_success", "on_failure") or when == "on_failure" and (op != "write_report" or not deps):
            raise ValueError("Only a dependent report can run on failure.")
        if op in OUTPUT_OPS:
            name = filename(target).casefold()
            suffixes = (".html",) if op == "make_slides" else (".txt", ".md")
            if not name.endswith(suffixes) or name in outputs or not (body or deps):
                raise ValueError("Choose a unique output filename and supply content or a dependency.")
            if op == "make_slides" and not deps:
                raise ValueError("A slide deck requires at least one content dependency.")
            outputs.add(name)
        ids.add(ident)
        steps.append(Step(ident, op, target, body, tuple(deps), agent, when))
    reached = set()
    while len(reached) < len(steps):
        ready = {s.id for s in steps if s.id not in reached and reached.issuperset(s.after)}
        if not ready:
            raise ValueError("Dependencies must refer to existing steps and form an acyclic graph.")
        reached.update(ready)
    return objective, tuple(steps)


class WorkflowFailure(RuntimeError):
    """A bounded, user-facing reason a step could not be verified."""


class WorkflowUnavailable(WorkflowFailure):
    """A missing capability prevents this step from starting."""


class Workflow:
    def __init__(self, objective, steps, *, save, limit=2, capacity=None):
        self.id = uuid4().hex
        self.objective, self.steps = objective, steps
        self.save = save
        self.limit = max(1, min(2, limit))
        self.capacity = capacity or (lambda: self.limit)
        self.status = "awaiting_approval"
        self.states = {s.id: "pending" for s in steps}
        self.details = {}
        self.attempts = dict.fromkeys(self.states, 0)
        self.paused = self.cancelled = False
        self.changed = asyncio.Event()
        self.active = {}

    def snapshot(self, *, private=False):
        return {"id": self.id, "status": self.status,
                "objective": self.objective if private else "",
                "steps": [{"name": s.id if private else f"Step {i + 1}", "operation": s.operation,
                           "status": self.states[s.id], "attempts": self.attempts[s.id],
                           "detail": self.details.get(s.id, "") if private else ""} for i, s in enumerate(self.steps)]}

    def checkpoint(self):
        self.save(self.snapshot())

    def control(self, action):
        if self.status not in ("awaiting_approval", "running", "paused", "cancelling"):
            raise ValueError("This workflow has finished.")
        if action == "cancel":
            if self.cancelled:
                return self.status
            self.cancelled = True
            self.status = "cancelling"
            for task in self.active:
                task.cancel()
        elif action in ("pause", "resume") and self.status in ("running", "paused"):
            self.paused = action == "pause"
            self.status = "paused" if self.paused else "running"
        else:
            raise ValueError("That action is unavailable at this stage.")
        self.changed.set()
        self.checkpoint()
        return self.status

    def finish_early(self, status):
        for ident in self.states:
            if self.states[ident] == "pending":
                self.states[ident] = "cancelled" if status == "cancelled" else "blocked"
        self.status = status
        self.checkpoint()

    async def run(self, execute, resources):
        results = {}
        self.status = "running"
        self.checkpoint()
        try:
            while True:
                self.changed.clear()
                held = {key for step in self.active.values() for key in resources[step.id]}
                for step in self.steps:
                    if self.states[step.id] != "pending":
                        continue
                    deps = [self.states[d] for d in step.after]
                    upstream_failed = any(d in ("blocked", "failed", "cancelled", "interrupted") for d in deps)
                    if self.cancelled or step.when == "on_success" and (upstream_failed or "skipped" in deps):
                        self.states[step.id] = "cancelled" if self.cancelled else "blocked"
                        self.details[step.id] = "Cancelled." if self.cancelled else "Prerequisite did not complete."
                        self.changed.set()
                        continue
                    if any(d in ("pending", "running") for d in deps):
                        continue
                    if step.when == "on_failure" and not upstream_failed:
                        self.states[step.id] = "skipped"
                        self.details[step.id] = "No prerequisite failed."
                        self.changed.set()
                        continue
                    if (self.paused
                            or len(self.active) >= min(self.limit, max(1, self.capacity()))
                            or held.intersection(resources[step.id])):
                        continue
                    self.states[step.id] = "running"
                    self.attempts[step.id] += 1
                    self.checkpoint()  # Durable intent before the first possible effect.
                    inputs = ({d: "Prerequisite status: " + self.states[d] for d in step.after}
                              if step.when == "on_failure" else {d: results[d] for d in step.after})
                    task = asyncio.create_task(execute(step, inputs))
                    self.active[task] = step
                    held.update(resources[step.id])
                if not self.active and all(v != "pending" for v in self.states.values()):
                    break
                waiter = asyncio.create_task(self.changed.wait())
                try:
                    done, _ = await asyncio.wait([*self.active, waiter], return_when=asyncio.FIRST_COMPLETED)
                finally:
                    waiter.cancel()
                    await asyncio.gather(waiter, return_exceptions=True)
                for task in done - {waiter}:
                    step = self.active.pop(task)
                    try:
                        result = task.result()
                        if not isinstance(result, str) or not result.strip():
                            raise WorkflowFailure("Action returned no verification evidence.")
                        results[step.id] = self.details[step.id] = result[:6000]
                        self.states[step.id] = "completed"
                    except asyncio.CancelledError:
                        self.states[step.id] = "interrupted"
                        self.details[step.id] = "Interrupted. Check for existing effects before retrying."
                    except TimeoutError:
                        self.states[step.id] = "failed"
                        self.details[step.id] = "Timed out. Check the target before retrying."
                    except WorkflowUnavailable as exc:
                        self.states[step.id] = "blocked"
                        self.details[step.id] = str(exc)[:400]
                    except Exception as exc:
                        self.states[step.id] = "failed"
                        self.details[step.id] = str(exc)[:400] if isinstance(exc, WorkflowFailure) else "Verification failed."
                self.checkpoint()
            values = set(self.states.values())
            self.status = ("cancelled" if self.cancelled else "completed" if values <= {"completed", "skipped"}
                           else "partially_completed" if "completed" in values else "blocked" if values == {"blocked"} else "failed")
        finally:
            if self.active:
                self.cancelled = True
            for task in self.active:
                task.cancel()
            await asyncio.gather(*self.active, return_exceptions=True)
            self.active.clear()
            for ident, state in self.states.items():
                if state in ("running", "pending"):
                    self.states[ident] = "interrupted" if state == "running" else "cancelled"
            if self.status in ("running", "paused", "cancelling"):
                self.status = "interrupted"
            self.checkpoint()
