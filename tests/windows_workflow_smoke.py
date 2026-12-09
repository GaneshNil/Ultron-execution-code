"""Run disposable Windows workflows, verify artifacts, and print measured timings."""
import argparse
import asyncio
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import psutil

from core.live import UltronLive
from core.workflows import WORKFLOW_TOOL, parse_plan
from core.workspace import Workspace


async def run(public_article):
    process = psutil.Process()
    with tempfile.TemporaryDirectory(prefix="ultron-part5-") as directory:
        home = Path(directory)
        git = shutil.which("git")
        if not git:
            raise RuntimeError("The two-project smoke test requires an installed Git executable.")
        for name, manifest in [("alpha", "pyproject.toml"), ("beta", "Cargo.toml")]:
            root = home / name
            root.mkdir()
            subprocess.run([git, "init", "--quiet", str(root)], stdin=subprocess.DEVNULL,
                           check=True, timeout=10)
            (root / manifest).write_text("synthetic")
        db = Workspace(home / "workspace.sqlite")
        try:
            ui = MagicMock(review=AsyncMock(return_value=True),
                           select_coding_project=AsyncMock(side_effect=lambda name: str(home / name)))
            live = UltronLive(ui, workspace=db)
            live.session = SimpleNamespace(send_client_content=AsyncMock())
            count = 0
            peak = initial = process.memory_info().rss

            async def submit(steps):
                nonlocal count, peak
                count += 1
                args = {"objective": "Measure disposable acceptance fixtures", "steps": steps}
                reply = await live._dispatch_live_call(SimpleNamespace(id=str(count), name=WORKFLOW_TOOL, args=args))
                assert reply.response["status"] == "pending", reply.response
                while not live.workflows.task.done():
                    peak = max(peak, process.memory_info().rss)
                    await asyncio.sleep(.005)
                await live.workflows.task
                state = await live.manage("workflow_status", authority=ui.authority)
                assert state["status"] == "completed", state

            rows = [{"id": name, "operation": "inspect_project", "target": name} for name in ("alpha", "beta")]
            plan_times, run_times = [], []
            for index in range(8):
                outputs = [{"id": name + "_report", "operation": "write_report", "target": f"{name}{index}.txt",
                            "after": [name]} for name in ("alpha", "beta")]
                args = {"objective": "Measure disposable acceptance fixtures", "steps": rows + outputs}
                start = perf_counter()
                parse_plan(args)
                plan_times.append((perf_counter() - start) * 1000)
                start = perf_counter()
                await submit(rows + outputs)
                run_times.append((perf_counter() - start) * 1000)
                a = db.read("desktop", f"alpha{index}.txt")
                b = db.read("desktop", f"beta{index}.txt")
                assert b"pyproject.toml" in a and b"Cargo.toml" not in a
                assert b"Cargo.toml" in b and b"pyproject.toml" not in b
            info = {"runs": count, "parse_median_ms": round(median(plan_times), 3),
                    "two_project_workflow_median_ms": round(median(run_times), 2),
                    "initial_rss_mib": round(initial / 1024**2, 2)}
            if public_article:
                start = perf_counter()
                await submit([
                    {"id": "research", "operation": "research_topic", "target": "Amazon Virtual Private Cloud"},
                    {"id": "notes", "operation": "write_report", "target": "notes.txt", "after": ["research"]},
                    {"id": "slides", "operation": "make_slides", "target": "slides.html", "after": ["research"],
                     "text": "Amazon Virtual Private Cloud"},
                    {"id": "summary", "operation": "write_report", "target": "summary.txt", "after": ["notes", "slides"]},
                ])
                for owner, filename in [("desktop", "notes.txt"), ("workflow-slides", "slides.html")]:
                    assert b"https://en.wikipedia.org/wiki/Amazon_Virtual_Private_Cloud" in db.read(owner, filename)
                assert db.read("desktop", "summary.txt").count(b"SHA-256") == 2
                info["live_article_to_three_outputs_ms"] = round((perf_counter() - start) * 1000, 2)
            await live.workflows.close()
            assert live.session.send_client_content.await_count == count
            info["peak_rss_mib"] = round(peak / 1024**2, 2)
            print(json.dumps(info, sort_keys=True))
        finally:
            db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-article", action="store_true", help="Retrieve one public English Wikipedia topic.")
    asyncio.run(run(parser.parse_args().public_article))
