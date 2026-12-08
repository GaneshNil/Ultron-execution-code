"""Regression fixtures for the reviewed tool execution and native boundaries."""
import asyncio
import re
import threading
from dataclasses import replace
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, MagicMock, patch

from core.errors import Denied
from core.policy import Policy
from core.tool_dispatch import dispatch_tool
from core.tools import OPERATIONS
from core.windows_actions import WindowsDesktop, apply
from core.workspace import Workspace


class DispatchReviewTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.hud = object()
        self.workspace = Workspace(":memory:")
        self.addCleanup(self.workspace.close)
        self.session = object()

    def policy(self, handler, *, timeout=.15):
        fixture = replace(OPERATIONS["file_controller"], handler=handler, timeout=timeout)
        return Policy(hud=self.hud, registry={**OPERATIONS, "file_controller": fixture})

    async def dispatch(self, policy, name="fixture", *, operation="file_controller", review=None):
        async def approve(_, request):
            return policy.confirm_from_hud(request, self.hud)

        args = {"name": name, "content": "synthetic"} if operation == "file_controller" else {}
        call = SimpleNamespace(id="fixture", name=operation, args=args)
        return (await dispatch_tool(call, policy=policy, workspace=self.workspace,
                                   review=review or approve, session=lambda: self.session)).response

    async def test_running_side_effect_is_indeterminate_and_blocks_overlapping_writes(self):
        started, returned, release = (threading.Event() for _ in range(3))
        self.addCleanup(release.set)

        def slow_handoff(workspace, request, args, native, before_effect):
            before_effect()
            started.set()
            if not release.wait(3):
                raise RuntimeError("fixture gate was never released")
            # Represents an effect already handed off and unavailable for cancellation.
            workspace.add("desktop", args["name"], b"result")
            returned.set()
            return "completed"

        policy = self.policy(slow_handoff)
        staged_args = {"name": "staged", "content": "inert"}
        staged = policy.prepare("file_controller", staged_args, self.workspace)
        self.assertTrue(policy.confirm_from_hud(staged, self.hud))
        with self.assertLogs("ultron.security") as audit:
            try:
                first = await self.dispatch(policy)
                self.assertTrue(started.is_set())
                self.assertEqual((first["code"], first["status"], first["retryable"]),
                                 ("timeout", "indeterminate", False))
                self.assertFalse(returned.is_set())
                with self.assertRaises(Denied):
                    policy.execute(staged, staged_args, self.workspace)
                duplicate = await self.dispatch(policy)
                self.assertEqual((duplicate["code"], duplicate["retryable"]), ("busy", False))
                other = await self.dispatch(policy, "other")
                self.assertEqual(other["code"], "busy")
                status = await self.dispatch(policy, operation="system_status")
                self.assertEqual(status["status"], "ok")
            finally:
                release.set()
            self.assertTrue(await asyncio.to_thread(returned.wait, 1))
            await self.wait_for_settlement(policy)
        self.assertEqual(self.workspace.list(), [("desktop", "fixture", 6)])
        events = [re.search(r"event=(\w+)", line)[1] for line in audit.output
                  if f"id={first['request_id']} " in line]
        self.assertEqual(events, ["requested", "approved", "timeout", "completed"])

    async def wait_for_settlement(self, policy):
        async with asyncio.timeout(1):
            while policy._active:
                await asyncio.sleep(.001)

    async def test_timeout_before_sql_write_revokes_worker_and_rolls_back(self):
        before_write_event, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        policy = Policy(hud=self.hud, registry={
            **OPERATIONS, "file_controller": replace(OPERATIONS["file_controller"], timeout=.15)})
        original = self.workspace.add

        def wait_in_transaction(owner, name, data, *, before_write):
            def guard():
                before_write_event.set()
                if not release.wait(3):
                    raise RuntimeError("fixture gate was never released")
                before_write()
            return original(owner, name, data, before_write=guard)

        with patch.object(self.workspace, "add", side_effect=wait_in_transaction):
            try:
                reply = await self.dispatch(policy)
                self.assertTrue(before_write_event.is_set())
                self.assertEqual(reply["code"], "timeout")
            finally:
                release.set()
            await self.wait_for_settlement(policy)
        self.assertEqual(self.workspace.list(), [])
        self.assertEqual((await self.dispatch(policy))["status"], "ok")

    async def test_emergency_stop_preserves_cancellation_and_revokes_effect(self):
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def handler(workspace, request, args, native, before_effect):
            entered.set()
            if not release.wait(3):
                raise RuntimeError("fixture gate was never released")
            before_effect()
            workspace.add("desktop", args["name"], b"fixture")
            return "completed"

        policy = self.policy(handler, timeout=2)
        with self.assertLogs("ultron.security") as audit:
            task = asyncio.create_task(self.dispatch(policy))
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                policy.stop()
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            finally:
                release.set()
            await self.wait_for_settlement(policy)
        self.assertEqual(self.workspace.list(), [])
        self.assertTrue(any("operation=file_controller" in line and "event=cancelled" in line
                            for line in audit.output))
        self.assertEqual((await self.dispatch(policy))["code"], "denied")

    async def test_dependency_timeout_has_distinct_classification_and_audit(self):
        def handler(*unused):
            raise TimeoutError("synthetic-private-exception")

        policy = self.policy(handler)
        with self.assertLogs("ultron.security") as audit:
            reply = await self.dispatch(policy)
        self.assertEqual(reply["code"], "unavailable")
        self.assertIn("dependency", reply["result"])
        self.assertFalse(any("event=timeout" in line for line in audit.output))
        self.assertEqual(sum("event=failed" in line and reply["request_id"] in line for line in audit.output), 1)
        self.assertNotIn("synthetic-private-exception", str(audit.output))

    async def test_prepare_and_review_failures_use_one_redacted_correlation(self):
        for phase in ("prepare", "review"):
            with self.subTest(phase=phase):
                policy = self.policy(MagicMock())
                review = AsyncMock(side_effect=RuntimeError("synthetic-review-content")) if phase == "review" else None
                original = policy.prepare
                prepare = MagicMock(side_effect=RuntimeError("synthetic-prepare-content")) if phase == "prepare" else original
                with patch.object(policy, "prepare", prepare), self.assertLogs("ultron.security") as audit:
                    reply = await self.dispatch(policy, review=review)
                self.assertEqual(reply["code"], "unavailable")
                self.assertEqual(sum("event=failed" in line and f"id={reply['request_id']} " in line
                                     for line in audit.output), 1)
                self.assertNotIn("synthetic-", str(audit.output))

    async def test_unstarted_worker_cannot_claim_after_timeout(self):
        policy = self.policy(MagicMock())
        real_submit = asyncio.get_running_loop().run_in_executor
        queued = asyncio.get_running_loop().create_future()
        with patch.object(asyncio.get_running_loop(), "run_in_executor", return_value=queued) as submit:
            reply = await self.dispatch(policy)
        self.assertEqual((reply["code"], reply["status"]), ("timeout", "error"))
        self.assertEqual(reply["result"], "Action was cancelled before execution.")
        with self.assertRaises(Denied):
            await real_submit(None, submit.call_args.args[1])
        queued.cancel()
        self.assertEqual(self.workspace.list(), [])


class NativeAuthorityTests(TestCase):
    def test_direct_and_cross_policy_authority_are_denied(self):
        platform = MagicMock()
        origin, other = Policy(platform=platform), Policy(platform=platform)
        args = {"app_name": "calculator"}
        req = origin.prepare("open_app", args)
        for token in (None, object(), other._Policy__native_authority):
            with self.subTest(token=token):
                with self.assertRaises(Denied):
                    apply(req, args, token)
                with self.assertRaises(Denied):
                    apply(req, args, token, executor=origin._Policy__native_executor, before_effect=lambda: None)
        platform.launch_app.assert_not_called()

    def test_native_guard_cannot_be_reused_after_execution(self):
        platform = MagicMock()
        hud = object()
        policy = Policy(hud=hud, platform=platform)
        args = {"app_name": "calculator"}
        req = policy.prepare("open_app", args)
        policy.confirm_from_hud(req, hud)
        policy.execute(req, args, None)
        _, permit = platform.launch_app.call_args.args
        with self.assertRaises(Denied):
            permit.before_effect()
        with self.assertRaises(Denied):
            WindowsDesktop().launch_app("calculator", permit)
