"""Interactive Windows acceptance through UltronLive and real native review dialogs.

Each approved coding trial consumes subscription/Gemini usage for a synthetic project.
"""
import argparse
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QApplication, QWidget

from core.filesystem import known_folder
from core.live import UltronLive
from core.workspace import Workspace

_TRIAL_ARGS = sys.argv[1:]
from ui import UltronUI, UltronWebWindow  # noqa: E402


class AcceptanceWindow(QWidget):
    _review_sig = pyqtSignal(object, object)
    _review_action = UltronWebWindow._review_action

    def __init__(self):
        super().__init__()
        self.authority = object()
        self._review_open = False
        self._review_sig.connect(self._review_action)


class NativeReview:
    review = UltronUI.review
    _review_serial = UltronUI._review_serial
    muted = True

    def __init__(self):
        self._win = AcceptanceWindow()
        self.authority = self._win.authority
        self.responses = []

    def attach_runtime(self, controller, *_):
        self._win.controller = controller

    def show_content(self, speaker, text):
        self.responses.append(text)
        print(speaker, text[:300], flush=True)

    def write_log(self, text):
        print(text[:400], flush=True)

    def set_state(self, state):
        pass

    def set_metrics(self, metrics):
        pass


class LocalSession:
    async def send_client_content(self, **kwargs):
        print("Session notification", kwargs["turns"]["parts"][0]["text"][:180], flush=True)


async def process_events(app):
    while True:
        app.processEvents()
        await asyncio.sleep(.02)


async def invoke(runtime, name, **args):
    call = SimpleNamespace(name=name, args=args, id=uuid4().hex)
    result = await runtime._dispatch_live_call(call)
    return result.response


async def app_launches(runtime, targets):
    failures = []
    for name in targets:
        catalog = await invoke(runtime, "discover_apps", query=name)
        print("Catalog", name, catalog["result"], flush=True)
        await runtime._send_bound_text(runtime.session, "Launch " + name)
        result = runtime.ui.responses[-1]
        if not ("visible" in result or name == "Google Chrome" and "not found" in result):
            failures.append(name)
    if failures:
        raise RuntimeError("Launches with no verified outcome: " + ", ".join(failures))


async def projects(runtime, coding, review_only=False):
    root = known_folder("documents")
    with tempfile.TemporaryDirectory(dir=root, prefix="UltronAcceptance-") as folder:
        test = Path(folder)
        for name in ("ExampleOne", "ExampleTwo"):
            project = test / name
            project.mkdir()
            (project / "pyproject.toml").write_text("[project]\nname = 'fixture'\nversion = '1.0'\n")
        first = test / "ExampleOne"
        (first / "sample.py").write_text("answer = 7\n" if review_only else "answer = 6\n")
        (first / "tests").mkdir()
        (first / "tests/test_example.py").write_text("from sample import answer\n\ndef test_answer(): assert answer == 7\n")
        (first / "issue-7.md").write_text("Bug 7: sample.answer should be 7. Change only sample.py.")
        if coding or review_only:
            git = shutil.which("git.exe")
            if not git:
                raise RuntimeError("Git is required for this disposable repository setup.")
            subprocess.run([git, "init", "--quiet", str(first)], check=True, timeout=10)
        for operation, query in (("list_directory", {}), ("search_files", {"query": "sample.py"}),
                                 ("find_projects", {"query": "Example"})):
            response = await invoke(runtime, operation, location="documents", subpath=test.name, **query)
            assert response["status"] == "ok", response["status"]
            rows = response["result"]
            print(operation, len(rows), flush=True)
            assert len(rows) == (1 if operation == "search_files" else 2)
        ref = next(row["reference"] for row in rows if row["name"] == "ExampleOne")
        if not (coding or review_only):
            reply = await invoke(runtime, "open_in_ide", reference=ref, application="Visual Studio Code")
            print(reply["result"], flush=True)
            assert reply["status"] == "ok"
            return
        objective = "Fix bug 7. Change only sample.py so answer is 7. Preserve tests and report the outcome."
        review = {"id": "review", "operation": "review_project", "target": ref, "agent": "codex",
                  "text": "Read sample.py and tests/test_example.py. Confirm whether bug 7 is fixed and why. No edits."}
        if review_only:
            objective = review["text"]
            steps = [review]
        else:
            steps = [{"id": "fix", "operation": "coding_task", "target": ref, "agent": "codex", "text": objective},
                     {**review, "after": ["fix"]}]
        response = await invoke(runtime, "plan_desktop_workflow", objective=objective, steps=steps)
        assert response["status"] == "pending", response
        await runtime.workflows.task
        flow = runtime.workflows.flow
        for ident, state in flow.states.items():
            print(ident, state, flow.details.get(ident, "")[:550], flush=True)
        assert flow.status == "completed" and "7" in (first / "sample.py").read_text(), flow.status


async def live_intents(runtime):
    from core.conversation import send_text

    instructions = (Path(__file__).resolve().parents[1] / "core/prompt.txt").read_text("utf8")
    examples = [("Launch " + app, {"discover_apps", "open_app"}) for app in
                ("Brave", "WhatsApp", "Antigravity IDE", "ChatGPT", "Calculator", "File Explorer")]
    examples += [("Can you open my project files in document folder?", {"find_projects", "list_directory", "search_files"}),
                 ("Search Documents for UltronTrial-fixture.py", {"search_files", "list_directory"})]
    failures = []
    for phrase, expected in examples:
        selected = set()
        async with asyncio.timeout(40):
            async with runtime._provider.desktop(instructions, runtime._desktop_tools()) as session:
                await send_text(session, phrase)
                async for event in session.receive():
                    if event.tool_call:
                        selected.update(call.name for call in event.tool_call.function_calls)
                        break
        print(phrase, sorted(selected), flush=True)
        if not selected or not selected <= expected:
            failures.append(phrase)
    assert not failures, failures


async def interrupt_workflow(runtime):
    # Exercise the production run() shutdown path with an isolated idle transport and no server socket.
    async def idle():
        await asyncio.Event().wait()
    async def local_only():
        pass
    runtime._live_loop = idle
    runtime._services.switch = local_only
    running = asyncio.create_task(runtime.run())
    try:
        await asyncio.sleep(0)
        result = await invoke(runtime, "plan_desktop_workflow", objective="Test emergency stop during app verification", steps=[
            {"id": "launch", "operation": "open_app", "target": "Brave"},
            {"id": "report", "operation": "write_report", "target": "emergency-fixture.txt", "after": ["launch"]}])
        assert result["status"] == "pending"
        flow = runtime.workflows.flow
        async with asyncio.timeout(65):
            while not flow.active:
                if runtime.workflows.task.done():
                    raise RuntimeError("The test plan ended before a step started: " + flow.status)
                await asyncio.sleep(.01)
        runtime.emergency_stop()
        await asyncio.gather(running, return_exceptions=True)
        assert flow.status == "interrupted", flow.status
        assert flow.states == {"launch": "interrupted", "report": "cancelled"}, flow.states
        assert not flow.active and not runtime.workspace.list() and not runtime.workflows.busy()
        assert runtime.policy.stopped.is_set()
        print("Emergency stop", flow.states, "with zero Workspace files", flush=True)
    finally:
        if not running.done():
            runtime.emergency_stop()
            await asyncio.gather(running, return_exceptions=True)


async def run(options):
    if os.environ.get("QT_QPA_PLATFORM") in ("minimal", "offscreen"):
        raise RuntimeError("The interactive trial requires visible native approval dialogs.")
    app = QApplication.instance() or QApplication([])
    pump = asyncio.create_task(process_events(app))
    db = Workspace(":memory:")
    runtime = UltronLive(NativeReview(), workspace=db)
    runtime.session = LocalSession()
    try:
        if options.intents:
            await live_intents(runtime)
        if options.apps:
            await app_launches(runtime, options.apps)
        if options.project or options.coding or options.review:
            await projects(runtime, options.coding, options.review)
        if options.stop:
            await interrupt_workflow(runtime)
    finally:
        await runtime.workflows.close()
        pump.cancel()
        await asyncio.gather(pump, return_exceptions=True)
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apps", nargs="+", choices=["Brave", "WhatsApp", "Antigravity IDE", "ChatGPT",
                                                     "Calculator", "File Explorer", "Google Chrome"])
    parser.add_argument("--project", action="store_true")
    parser.add_argument("--intents", action="store_true", help="Inspect first Gemini Live calls without executing them.")
    parser.add_argument("--stop", action="store_true", help="Interrupt a real, approved disposable workflow.")
    trial = parser.add_mutually_exclusive_group()
    trial.add_argument("--coding", action="store_true")
    trial.add_argument("--review", action="store_true")
    asyncio.run(run(parser.parse_args(_TRIAL_ARGS)))
