"""Bind approved step arguments to fixed local adapters; dependency results are data."""
import asyncio
import html
import http.client
import json
import os
import threading
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote, urlencode

import psutil

from core import app_catalog, coding_tasks
from core.policy import audit
from core.workflows import (
    CRITERIA,
    OUTPUT_OPS,
    PROJECT_OPS,
    WorkflowFailure,
    WorkflowUnavailable,
)
from core.workspace import ordinary_path


async def _thread_call(func, *args):
    # Hold the resource reservation until a started OS call has returned.
    task = asyncio.create_task(asyncio.to_thread(func, *args))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        drain = asyncio.gather(task, return_exceptions=True)
        while not drain.done():
            try:
                await asyncio.shield(drain)
            except asyncio.CancelledError:
                continue
        raise


def inspect_project(project):
    coding_tasks.project_root(project)
    marker = ordinary_path(project / ".git")
    if marker.is_dir() and not (ordinary_path(marker / "HEAD", file=True).is_file()
                               and ordinary_path(marker / "objects").is_dir()):
        raise WorkflowFailure("The selected folder lacks ordinary Git repository metadata.")
    names = ("pyproject.toml", "requirements.txt", "package.json", "Cargo.toml", "go.mod", "pom.xml")
    manifests = [name for name in names if ordinary_path(project / name, file=True).is_file()]
    return "Verified local Git root. Recognized top-level manifests: " + (", ".join(manifests) or "none") + "."


class ArticleUnavailable(WorkflowFailure):
    """Temporary failure during an idempotent public GET."""


def research_article(title, check):
    if any(c in title for c in "|#[]{}<>") or ":" in title:
        raise WorkflowFailure("Choose one ordinary English Wikipedia article title.")
    query = urlencode({"action": "query", "format": "json", "formatversion": 2, "prop": "extracts",
                       "exintro": 1, "explaintext": 1, "exchars": 1800, "redirects": 1, "titles": title})
    connection = http.client.HTTPSConnection("en.wikipedia.org", timeout=8)
    try:
        check()
        connection.request("GET", "/w/api.php?" + query, headers={"User-Agent": "UltronDesktop/1.0 (user-requested article lookup)"})
        response = connection.getresponse()
        if response.status in (502, 503, 504):
            raise ArticleUnavailable("Wikipedia is temporarily unavailable.")
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise WorkflowFailure("Wikipedia did not return an article. Check the title or try again later.")
        raw = response.read(65537)
        if len(raw) > 65536:
            raise WorkflowFailure("Wikipedia response exceeded the size limit.")
        pages = json.loads(raw)["query"]["pages"]
        if len(pages) != 1 or pages[0].get("ns") != 0 or pages[0].get("missing"):
            raise ValueError
        article, extract = pages[0]["title"], pages[0]["extract"]
        if not isinstance(article, str) or not isinstance(extract, str) or not extract.strip():
            raise ValueError
        check()
        return (f"{article}\n{extract[:2000]}\nSource: https://en.wikipedia.org/wiki/"
                + quote(article.replace(" ", "_"), safe="") + "\nWikipedia contributors, CC BY-SA.")
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise WorkflowFailure("No readable article introduction was available for this title.") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise ArticleUnavailable("The Wikipedia connection failed. Check network access.") from exc
    finally:
        connection.close()


def write_output(workspace, step, inputs, check):
    if step.operation == "make_slides":
        title = step.text or step.target.rsplit(".", 1)[0]
        sections = [f"<section><h1>{html.escape(title)}</h1></section>"]
        for name, content in inputs.items():
            sections.append(f"<section><h2>{html.escape(name.replace('_', ' '))}</h2><p>{html.escape(content)}</p></section>")
        markup = ("<!doctype html><html lang=en><meta charset=utf-8>"
                  "<meta http-equiv=Content-Security-Policy content=\"default-src 'none'; style-src 'unsafe-inline'\">"
                  f"<title>{html.escape(title)}</title><style>body{{color:#172238;font:1.4rem system-ui;margin:0}}"
                  "section{box-sizing:border-box;min-height:100vh;padding:7vw;break-after:page}"
                  "h1,h2{color:#194a74}p{white-space:pre-wrap;overflow-wrap:anywhere}</style>"
                  + "".join(sections) + "</html>")
        owner, data = "workflow-slides", markup.encode()
    else:
        parts = ([step.text] if step.text else []) + [f"{name}\n{content}" for name, content in inputs.items()]
        owner, data = "desktop", ("\n\n".join(parts) + "\n").encode()
    workspace.add(owner, step.target, data, before_write=check)
    if workspace.read(owner, step.target) != data:
        raise WorkflowFailure("Saved content failed read-back verification. Inspect Workspace.")
    return f"Verified {step.target} in Workspace ({len(data)} bytes, SHA-256 {sha256(data).hexdigest()})."


def capacity():
    return 1 if psutil.virtual_memory().available < 3 * 1024**3 or psutil.cpu_percent() >= 85 else 2


def concurrency_limit():
    return 1 if os.environ.get("ULTRON_WORKFLOW_WORKERS", "2").strip() == "1" else 2


class BoundWorkflow:
    def __init__(self, runtime, flow, session):
        self.runtime, self.flow, self.session = runtime, flow, session
        self.projects, self.workers, self.apps, self.resources = {}, {}, {}, {}
        self.identities, self.unavailable = {}, {}
        self.stop = threading.Event()

    def check(self):
        if (self.stop.is_set() or self.flow.cancelled or self.session is not self.runtime.session
                or self.runtime.policy.stopped.is_set()):
            raise WorkflowFailure("The desktop session or workflow was stopped.")

    def check_effect(self):
        self.check()
        self.runtime.policy.require_workflow(self.flow)

    async def prepare(self):
        from core.coding_tasks import select_coding_worker

        labels = {}
        apps = None
        lines = [self.flow.objective]
        for step in self.flow.steps:
            self.check()
            op = step.operation
            resource = set()
            description = step.target
            if op == "review_project" and step.agent not in ("auto", "codex"):
                self.unavailable[step.id] = "The requested agent has no verified read-only Windows adapter."
            elif op in PROJECT_OPS:
                label = step.target.casefold()
                if label not in labels:
                    directory = (self.runtime.policy.host.project(step.target)
                                 or await self.runtime.ui.select_coding_project(step.target))
                    if not directory:
                        raise WorkflowFailure("Project selection cancelled.")
                    labels[label] = coding_tasks.project_root(directory)
                project = self.projects[step.id] = labels[label]
                self.identities[step.id] = project.stat()
                resource.add(("project", project))
                description = f"{step.target} → {project}"
                if op in ("coding_task", "review_project"):
                    checkout = Path(__file__).resolve().parents[1]
                    if checkout.is_relative_to(project) or project.is_relative_to(checkout):
                        raise WorkflowFailure("Select a separate checkout to delegate changes to Ultron itself.")
                    try:
                        worker = self.workers[step.id] = await select_coding_worker(project, step.agent)
                        description += f"\nAgent: {worker.label} ({worker.executable}). {worker.reason}\n"
                        if op == "review_project":
                            description += "Read-only Codex review. Project context goes to Codex. Uses account quota."
                        else:
                            description += ("Sends project context to the selected agent and its report to Gemini. "
                                            "Up to three sandboxed passes may edit/test this checkout and use account quota.")
                    except coding_tasks.CodingTaskError as exc:
                        self.unavailable[step.id] = str(exc)
            elif op == "open_app":
                if apps is None:
                    apps = await _thread_call(app_catalog.discover_apps)
                try:
                    if step.target.startswith("category/"):
                        app = app_catalog.route_app(apps, step.target.removeprefix("category/"))
                    else:
                        app = app_catalog.resolve_app(apps, step.target)
                    self.apps[step.id] = app
                    description = app_catalog.launch_preview(app) + f"\nMatched {step.target} using {app.interface}"
                except ValueError as exc:
                    self.unavailable[step.id] = str(exc)
                resource.add(("foreground",))
            elif op in OUTPUT_OPS:
                resource.add(("output", step.target.casefold()))
                description = f"New desktop Workspace file {step.target}"
            else:
                description = f"Send article title to English Wikipedia: {step.target}"
            self.resources[step.id] = resource
            if step.id in self.unavailable:
                description += "\nUnavailable: " + self.unavailable[step.id]
            lines.append(f"{step.id} — {op}\n{description}\n{step.text}\n"
                         f"After: {', '.join(step.after) or 'start'} ({step.when})\nVerify: {CRITERIA[op]}")
        # Nested checkouts can share physical files. Both sides acquire the same pair lock.
        for left, first in self.projects.items():
            for right, second in self.projects.items():
                if first.is_relative_to(second) or second.is_relative_to(first):
                    self.resources[left].add(("overlap", *sorted((left, right))))
                    self.resources[right].add(("overlap", *sorted((left, right))))
        self.check()
        return "\n\n".join(lines)

    async def execute(self, step, inputs):
        self.check_effect()
        op = step.operation
        if step.id in self.unavailable:
            raise WorkflowUnavailable(self.unavailable[step.id])
        try:
            async with asyncio.timeout(960 if op in ("coding_task", "review_project") else 30):
                if op in PROJECT_OPS:
                    project = coding_tasks.project_root(self.projects[step.id])
                    if not os.path.samestat(project.stat(), self.identities[step.id]):
                        raise WorkflowFailure("Selected checkout identity changed since approval.")
                    if op == "inspect_project":
                        return await _thread_call(inspect_project, project)
                    if op == "review_project":
                        return await self.workers[step.id].review_project(step.text or self.flow.objective)
                    return await coding_tasks.run_coding_task(
                        self.workers[step.id], self.runtime._provider.review_coding_task,
                        step.text, self.runtime.ui.write_log, require_verified=True)
                if op == "open_app":
                    return await _thread_call(app_catalog.launch_app, self.apps[step.id], self.check_effect)
                if op == "research_topic":
                    try:
                        return await _thread_call(research_article, step.target, self.check_effect)
                    except ArticleUnavailable:
                        await asyncio.sleep(.4)
                        self.check_effect()
                        self.flow.attempts[step.id] += 1
                        self.flow.checkpoint()
                        return await _thread_call(research_article, step.target, self.check_effect)
                if op in OUTPUT_OPS:
                    return await _thread_call(write_output, self.runtime.workspace, step, inputs, self.check_effect)
                raise WorkflowFailure("Unsupported operation.")
        except (coding_tasks.CodingTaskError, app_catalog.LaunchUnverified, ValueError) as exc:
            raise WorkflowFailure(str(exc)) from exc
        finally:
            audit("finished_attempt", "hud", op, 3 if op == "coding_task" else 2)
