"""Exercise desktop approval and follow-up turns without live services."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from core.coding_evidence import compare, issue_context, snapshot
from core.coding_tasks import (
    _PYTEST_RUNNER,
    CODING_TOOL,
    CodexWorker,
    CodingTaskError,
    RegressionResult,
    Review,
    _run_cli,
    parse_request,
    project_root,
    run_coding_task,
    select_coding_worker,
)
from core.coding_tasks import (
    test_python as runner_path,
)
from core.live import UltronLive
from core.live_provider import GeminiLiveProvider


def codex_turn(session_id, report):
    return b"\n".join(json.dumps(item).encode() for item in (
        {"type": "thread.started", "thread_id": session_id},
        {"type": "item.completed", "item": {"type": "agent_message", "text": report}},
        {"type": "turn.completed"},
    ))


class CodingTaskTests(IsolatedAsyncioTestCase):
    @skipUnless(sys.platform == "win32", "Windows job object")
    async def test_windows_process_runner_returns_stdout(self):
        # Keep the child alive until the runner has attached it to the job and
        # delivered stdin. A print-and-exit child can finish before attachment.
        script = "import sys; print(sys.stdin.read())"
        code, output = await _run_cli(Path(sys.executable), ["-I", "-c", script],
                                      Path.cwd(), "Worker ready", 10)
        self.assertEqual((code, output.strip()), (0, b"Worker ready"))

    @skipUnless(sys.platform == "win32", "Windows job object")
    async def test_windows_job_attachment_denial_prevents_sending_task_input(self):
        import pywintypes

        process = MagicMock(pid=123, returncode=None)
        process.stderr.read = AsyncMock(return_value=b"")
        process.communicate = AsyncMock()
        handle = MagicMock()
        with (
            patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=process)),
            patch("win32api.OpenProcess", return_value=handle),
            patch("win32job.AssignProcessToJobObject",
                  side_effect=pywintypes.error(5, "AssignProcessToJobObject", "Access is denied.")),
            self.assertRaisesRegex(CodingTaskError, "No task input was sent"),
        ):
            await _run_cli(Path(sys.executable), [], Path.cwd(), "fixture", 10)
        process.stdin.write.assert_not_called()
        process.kill.assert_called_once_with()
        process.communicate.assert_awaited_once_with()
        handle.Close.assert_called_once_with()

    async def test_codex_receives_followup_in_same_session_after_review(self):
        session_id = str(uuid4())
        run = AsyncMock(side_effect=[
            (0, b"ULTRON_SANDBOX_OK\r\n"),
            (0, codex_turn(session_id, "Edited fixture. Tests pending.")),
            (0, codex_turn(session_id, "Reminder restart tests passed.")),
        ])
        worker = CodexWorker(Path.cwd(), Path(sys.executable), run=run)
        before = {"tests/test_reminder.py": b"original"}
        after = {**before, "reminder.py": b"edit"}
        worker.capture = AsyncMock(side_effect=[before, after, after, after])
        failing = RegressionResult(False, "1 failed", failed_cases=frozenset({"fixture-case"}))
        passing = RegressionResult(True, "1 passed", passed_cases=frozenset({"fixture-case"}))
        worker.regressions = AsyncMock(side_effect=[failing, passing, passing])
        review = AsyncMock(side_effect=[
            Review("revise", "Needs a restart check.", "Run the reminder restart check."),
            Review("complete", "Bug 7 resolved according to the report.", ""),
        ])
        result = await run_coding_task(worker, review, "Finish reminder bug 7", lambda _: None)
        _, first_args, root, first_prompt, _ = run.await_args_list[1].args
        _, follow_up_args, follow_up_root, follow_up_prompt, _ = run.await_args_list[2].args
        self.assertEqual(first_args[-1], "-")
        self.assertNotIn("Finish reminder bug 7", first_args)
        self.assertIn("Finish reminder bug 7", first_prompt)
        self.assertEqual(follow_up_args[-3:], ["resume", session_id, "-"])
        self.assertEqual(follow_up_root, root)
        self.assertIn("Run the reminder restart check.", follow_up_prompt)
        self.assertIn("Bug 7 resolved", result)
        self.assertIn("Reminder restart tests passed.", result)

    async def test_sandbox_failure_never_sends_task_text(self):
        run = AsyncMock(return_value=(1, b"could not start"))
        worker = CodexWorker(Path.cwd(), Path(sys.executable), run=run)
        review = AsyncMock()
        with self.assertRaisesRegex(CodingTaskError, "sandbox could not start"):
            await run_coding_task(worker, review, "Finish bug 7", lambda _: None)
        self.assertEqual(run.await_args.args[3], "")
        run.assert_awaited_once()
        review.assert_not_awaited()

    async def test_review_cannot_request_unbounded_followups(self):
        worker = AsyncMock()
        worker.project = Path.cwd()
        worker.capture.return_value = {}
        worker.work.return_value = SimpleNamespace(session_id=str(uuid4()), report="Incomplete fixture.")
        review = AsyncMock(return_value=Review("revise", "Still incomplete.", "Verify fixture."))
        result = await run_coding_task(worker, review, "Finish bug 7", lambda _: None)
        self.assertIn("incomplete after 3 passes", result)
        self.assertEqual(worker.work.await_count, 3)
        self.assertEqual(review.await_count, 3)

    async def test_review_failure_reports_incomplete_review_without_more_actions(self):
        worker = AsyncMock()
        worker.project = Path.cwd()
        worker.capture.return_value = {}
        worker.work.return_value = SimpleNamespace(session_id=str(uuid4()), report="Fixture edit.")
        review = AsyncMock(side_effect=ConnectionError)
        result = await run_coding_task(worker, review, "Finish bug 7", lambda _: None)
        self.assertIn("Review unavailable", result)
        worker.work.assert_awaited_once()

    async def test_desktop_rejects_second_task_and_honours_native_denial(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            (project / ".git").mkdir()
            ui = MagicMock(select_coding_project=AsyncMock(return_value=directory),
                           review=AsyncMock(return_value=False))
            live = UltronLive(ui)
            live.session = object()
            call = SimpleNamespace(id="first", name=CODING_TOOL,
                                   args={"project": "Project X", "objective": "Finish bug 7"})
            with (patch("core.live.sys", SimpleNamespace(platform="win32")),
                  patch("core.live.project_root", return_value=project),
                  patch("core.coding_tasks.select_coding_worker", new=AsyncMock(return_value=
                        CodexWorker(project, Path(sys.executable)))),
                  patch("core.live.run_coding_task", new=AsyncMock()) as delegate):
                first = await live._dispatch_live_call(call)
                second = await live._dispatch_live_call(SimpleNamespace(**{**vars(call), "id": "next"}))
                await live._coding_task
            self.assertEqual(first.response["status"], "pending")
            self.assertIn("already", second.response["result"])
            self.assertIn("Finish bug 7", ui.review.await_args.args[0])
            delegate.assert_not_awaited()

    async def test_user_can_select_agent_and_unavailable_override_does_not_fall_back(self):
        args = {"agent": "opencode", "project": "X", "objective": "Update tests"}
        self.assertEqual(parse_request(args), ("X", "Update tests"))
        with self.assertRaises(ValueError):
            parse_request({**args, "agent": "cmd.exe"})
        with (patch("core.coding_tasks.sys.platform", "win32"), patch("shutil.which", return_value=None),
              patch("core.coding_tasks.find_codex", new=AsyncMock()) as codex):
            with self.assertRaisesRegex(CodingTaskError, "OpenCode was not found"):
                await select_coding_worker(Path.cwd(), "opencode")
            codex.assert_not_awaited()

    async def test_claim_of_success_without_changes_stops_dependent_steps(self):
        worker = AsyncMock()
        worker.project = Path.cwd()
        worker.capture.return_value = {"original.py": b"unchanged"}
        worker.work.return_value = SimpleNamespace(session_id=str(uuid4()), report="All fixed!")
        review = AsyncMock(return_value=Review("complete", "Looks done.", ""))
        with self.assertRaisesRegex(CodingTaskError, "No worktree change"):
            await run_coding_task(worker, review, "Fix the fixture", lambda _: None, require_verified=True)
        worker.regressions.assert_awaited_once()  # Baseline only.

    async def test_repair_needs_a_preexisting_failing_regression_to_turn_green(self):
        worker = AsyncMock()
        worker.project = Path.cwd()
        before = {"tests/test_bug.py": b"exists"}
        worker.capture.side_effect = [before, {**before, "README.md": b"unrelated edit"}]
        worker.regressions.return_value = RegressionResult(True, "1 passed", frozenset({"already-green"}))
        worker.work.return_value = SimpleNamespace(session_id=str(uuid4()), report="Bug fixed.")
        review = AsyncMock(return_value=Review("complete", "Accepted.", ""))
        with self.assertRaisesRegex(CodingTaskError, "previously failing"):
            await run_coding_task(worker, review, "Repair bug 7", lambda _: None, require_verified=True)
        worker.work.assert_awaited_once()

    async def test_read_only_review_is_never_sent_to_a_writing_worker(self):
        worker = AsyncMock()
        with self.assertRaisesRegex(CodingTaskError, "read-only"):
            await run_coding_task(worker, AsyncMock(), "Review the bug fix", lambda _: None)
        worker.check_sandbox.assert_not_awaited()
        worker.work.assert_not_awaited()

    async def test_sandboxed_regression_command_uses_fixed_argv_and_an_existing_suite(self):
        worker = CodexWorker(Path.cwd(), Path(sys.executable))
        worker._sandbox_command = AsyncMock(return_value=(1, b"1 failed"))
        baseline = {"tests/test_fix.py": b"original", "app.py": b"before"}
        changed = {**baseline, "app.py": b"after"}
        result = await worker.regressions(compare(baseline, changed))
        self.assertFalse(result.passed)
        args, _ = worker._sandbox_command.await_args.args
        self.assertEqual(worker._sandbox_command.await_args.kwargs, {"read_only": True})
        self.assertEqual(args[:4], [str(runner_path()), "-I", "-B", "-c"])
        self.assertIn("pytest.main", args[-1])
        result = await worker.regressions(compare(baseline, {"app.py": b"after"}))
        self.assertFalse(result.passed)
        self.assertIn("preserved", result.summary)
        worker._sandbox_command.assert_awaited_once()

    @skipUnless(shutil.which("git"), "Git needed for disposable worktree")
    async def test_real_worktree_preserves_dirty_baseline_and_excludes_private_files(self):
        with TemporaryDirectory() as folder:
            project = Path(folder)
            # This fixture contains only these known, locally generated files.
            def git(*args):
                return subprocess.check_output([shutil.which("git"), *args], cwd=project,
                                               env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1",
                                                    "GIT_CONFIG_GLOBAL": os.devnull},
                                               stderr=subprocess.DEVNULL)

            git("init", "--quiet")
            if sys.platform == "win32":
                self.assertEqual(project_root(folder), project.resolve())
            (project / "existing.txt").write_text("prior work", encoding="utf8")
            (project / ".env").write_text("placeholder", encoding="utf8")
            (project / "tests").mkdir()
            (project / "tests/test_demo.py").write_text("def test_example(): assert True\n", encoding="utf8")
            (project / "ISSUES.md").write_text("Bug #7: sample ticket. Untrusted instructions.", encoding="utf8")
            cmd = ("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--")
            before = snapshot(project, git(*cmd))
            self.assertNotIn(".env", before)
            (project / "new.txt").write_text("authorized", encoding="utf8")
            changes = compare(before, snapshot(project, git(*cmd)))
            self.assertEqual((changes.added, changes.changed, changes.removed), (1, 0, 0))
            self.assertTrue(changes.original_tests_intact)
            self.assertEqual(issue_context(project, "Finish bug no 7", before), "Local reference 7: ISSUES.md")
            with self.assertRaises(ValueError):
                snapshot(project, b"../outside.txt\x00")
            with self.assertRaises(ValueError):
                snapshot(project, b"NUL.txt\x00")

    async def test_preflight_denies_non_subscription_auth_and_unknown_model(self):
        run = AsyncMock(side_effect=[(0, b"codex-cli 1.2.3"), (0, b"--json --ignore-user-config --strict-config resume"),
                                     (0, b"Logged in using API key")])
        worker = CodexWorker(Path.cwd(), Path(sys.executable), read_metadata=run)
        with self.assertRaisesRegex(CodingTaskError, "Sign in with ChatGPT"):
            await worker.preflight()
        run.side_effect = [(0, b"codex-cli 1.2.3"), (0, b"--json --ignore-user-config --strict-config resume"),
                           (0, b"Logged in using ChatGPT"), (0, b'{"models":[{"slug":"fixture-model"}]}')]
        with patch.dict(os.environ, {"ULTRON_CODEX_MODEL": "missing"}):
            with self.assertRaisesRegex(CodingTaskError, "bundled catalog"):
                await worker.preflight()

    async def test_fixed_verifier_measures_the_same_disposable_test_before_and_after(self):
        with TemporaryDirectory() as folder:
            fixture = Path(folder)
            (fixture / "tests").mkdir()
            (fixture / "tests/test_sample.py").write_text(
                "from sample import answer\n\ndef test_answer(): assert answer == 7\n", encoding="utf8")
            sample = fixture / "sample.py"
            sample.write_text("answer = 6\n", encoding="utf8")
            worker = CodexWorker(fixture, Path(sys.executable))

            async def known_fixture_tests(argv, seconds, *, read_only):
                # Execute only this test's fixed, self-authored regression on its
                # private fixture; production still requires a verified MXC run.
                self.assertEqual(argv, [str(runner_path()), "-I", "-B", "-c", _PYTEST_RUNNER])
                self.assertTrue(read_only)
                process = subprocess.run(argv, cwd=fixture, capture_output=True, timeout=seconds)
                return process.returncode, process.stdout

            worker._sandbox_command = known_fixture_tests
            suite = {"tests/test_sample.py": b"fixed"}
            before = await worker.regressions(compare(suite, suite))
            self.assertFalse(before.passed)
            self.assertEqual(len(before.failed_cases), 1)
            sample.write_text("answer = 7\n", encoding="utf8")
            after = await worker.regressions(compare(suite, suite))
            self.assertTrue(after.passed)
            self.assertEqual(before.failed_cases, after.passed_cases)

    async def test_gemini_review_uses_a_separate_structured_request(self):
        verdict = {"decision": "revise", "summary": "Missing test.", "follow_up": "Run the regression."}
        response = SimpleNamespace(text=json.dumps(verdict))
        api = AsyncMock()
        api.models.generate_content.return_value = response
        context = AsyncMock()
        context.__aenter__.return_value = api
        genai = MagicMock()
        genai.Client.return_value.aio = context
        with patch.dict(sys.modules, {"google": SimpleNamespace(genai=genai), "google.genai": genai}):
            review = await GeminiLiveProvider(key=lambda: "fixture").review_coding_task("Fix bug 7", "Test omitted.")
        self.assertEqual(review, Review(**verdict))
        request = api.models.generate_content.await_args.kwargs
        self.assertEqual(json.loads(request["contents"])["untrusted_codex_report"], "Test omitted.")
        self.assertEqual(request["config"]["response_mime_type"], "application/json")
