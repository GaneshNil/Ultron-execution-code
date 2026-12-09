# Part 5 Windows handover

**Ready for a controlled local trial of supported Windows workflows.** Ultron can plan a task, show the exact proposed actions, run independent steps concurrently, check their outputs and report incomplete work. On the tested PC, the installed Codex CLI fixed a disposable bug in the Windows sandbox. The configured Gemini review service evaluated synthetic regression evidence. Unattended coding currently uses Codex. The [remediation report](runtime_audit/REMEDIATION_RESULTS.md) records the end-to-end results.

## Start and try it

1. Close the old Ultron instance and reopen **Ultron** from the Start menu on this PC. The prepared checkout also has `START_ULTRON.bat`. On a fresh supported Windows x64 installation, follow the existing setup procedure first. [Windows setup](WINDOWS_SETUP.md)
2. Open **Command** or turn on **PC mic** in the native toolbar. Give one objective. For example, “Research the English Wikipedia article Amazon Virtual Private Cloud, make vpc-notes.txt and vpc-slides.html, then give me a summary.” This example retrieves the article and produces a printable HTML presentation. It uses the existing Gemini Live connection.
3. Read the native plan. Check the proposed app, each project directory, external destination and output name. Approve once to start the listed work. For the coding command “Fix bug 7 in Project X and run its regression test,” choose the root of a separate checkout containing the issue description and test. The agent and any provider usage appear in the approval. [Coding setup and failure conditions](CODING_AGENT_INTEGRATION_GUIDE.md)
4. Open **Workflow** for status and evidence. Pause holds pending steps. Cancel stops issuing work. **Emergency stop** stops the runtime. **Workspace** previews results and exports eligible documents to new local files. To work with a specific Notepad document, use **Inspect window**. **New note** previews exact text and a new file destination before opening it in Notepad. [Supported screen controls](SCREEN_INTELLIGENCE_DESIGN.md)
5. Name an app to override automatic selection. `ULTRON_CODING_AGENT` sets the coding preference. The Workflow checkbox controls autonomous work for this session. Set `ULTRON_DISABLE_WORKFLOWS=1` before launching to keep workflows and coding delegation disabled. `ULTRON_WORKFLOW_WORKERS=1` selects serial execution. [App discovery and supported operations](APPLICATION_CAPABILITY_MATRIX.md)

## Architecture and delivery

The previous runtime offered single-operation tools, a protected Workspace, a previewed frame and one pending Codex task. Part 5 adds installed-app discovery, selected-window observation, bounded task graphs, project/foreground/output reservations, local verification, cancellation and a redacted crash journal. It reuses the native approval authority, asyncio loop, read-only status channel and SQLite store. The existing package and dependency locks are unchanged. [Initial audit and milestones](PART_05_INITIAL_AUDIT.md) · [Architecture, permissions, locking, extension and Linux considerations](adr/0003-windows-workflow-execution.md)

| Milestone | Delivered and verified | Outstanding |
| --- | --- | --- |
| 5A Application discovery | 107 entries, 54 eligible launch targets and six named apps verified through the desktop pipeline | Other apps require their own interaction and completion checks. |
| 5B Screen and computer use | Real Notepad text read-back and selection, verified new text file, protected-field and stale-window refusal | This host's modern Notepad returned a blank frame and the adapter declined sharing it. A classic Edit fixture rendered correctly. |
| 5C Agent routing | Store Codex discovery, verified MXC, real disposable edit and matching red-to-green regression | Antigravity IDE supports interactive launch. OpenCode and unattended Antigravity require separately verified adapters. |
| 5D Orchestration | Validated graph, dependency ordering, finite queue, two independent project reports, conditional failure reports | Planning quality for open-ended natural-language tasks over a live account remains unmeasured. |
| 5E Controls and recovery | Local plan preview, pause/resume/cancel, active emergency stop, process ownership, private journal and scoped phone progress | Restart recovery is informational. A fresh plan and review are required for further effects. |
| 5F Verification | Actual Windows apps, synthetic projects, public research, paired Edge, native Qt, offline SDK, package and regression checks | Live Gemini audio, real phone LAN/TLS, mixed-DPI hardware and extended graphics performance. |

### Verification and failure behavior

The user can choose one or two independent checkouts, and the scheduler serializes overlapping roots. Available CPU and RAM can reduce admission to one step. A failed launch, missing reviewer or unverified repair leaves its successors blocked. Independent branches may still finish. An approved failure-report branch receives just dependency states. A transient public article lookup can retry once. The worker can seek up to three coding passes within the approved task. Unknown-effect writes and launches receive no automatic retry.

An installed executable by itself only establishes discovery. Selecting `opencode` or `antigravity` for a coding task cannot silently substitute another service. For repairs the worker requires existing failing tests to turn into passes and preserves baseline test files. The read-only Codex reviewer checks the worktree again after its turn. Physical voice, camera, free-form app interaction and unattended authentication require separate validation.

### Change inventory

| Area | Paths |
| --- | --- |
| Planning and state | Added `core/workflows.py`, `core/workflow_actions.py`, `core/workflow_controller.py`. Updated `core/policy.py`, `core/workspace.py`, `core/live.py`, `core/prompt.txt`. |
| Apps, screen, coding | Added `core/app_catalog.py`, `core/window_observation.py`, `core/coding_evidence.py`. Extended the already-local `core/coding_tasks.py`, `tests/test_coding_tasks.py` and `ui.py`. Kept existing provider and launcher work in `core/live_provider.py`, `START_ULTRON.pyw` and `docs/WINDOWS_SETUP.md`. |
| Authorized phone display | Updated `dashboard/server.py`, `dashboard/static/app.html`, `dashboard/static/app.js`, `tests/test_dashboard.py` and `tests/dashboard_client.test.cjs`. |
| Tests and guidance | Added test modules for the app catalog, window observation and workflows, `tests/windows_workflow_smoke.py`, the Part 5 audit, architecture decision, app/screen/coding guides, Windows acceptance, test report and handover. Updated the README. No tracked files removed. |

### Recovery and rollback

For a reversible runtime rollback, disable autonomous work in **Workflow**. To keep it disabled across restarts, launch from a PowerShell session with `$env:ULTRON_DISABLE_WORKFLOWS = '1'`. Existing notes and workflow history remain in the protected Workspace. For a source rollback, close Ultron, keep this checkout with its uncommitted work, and open a separate checkout of the recorded prior revision `682ef3bc1ee30dfba530e900c24c0add579002d6`. That committed revision predates the local launcher/coding changes listed in the audit. Switching a branch alone keeps local file edits. Do not reset a checkout that contains work you want to preserve.

### Release assessment

The scores below record the original pre-remediation baseline. Consult the [remediation results](runtime_audit/REMEDIATION_RESULTS.md) for current Windows evidence. Scores use a five-point engineering scale. One means design only, two means partial or blocked runtime support, three means working in a bounded local trial, four means independently exercised across representative local cases, and five would require sustained target-device and release acceptance.

| Category | Score | Evidence limiting or supporting the rating |
| --- | ---: | --- |
| Application discovery | 4 | Real inventory, identity changes and duplicate handling. Unrecognized registrations remain inventory-only. |
| Screen intelligence | 3 | Real Notepad text and selection, synthetic protected/changed controls. Limited window coverage. |
| Application interaction | 3 | Verified Calculator and Notepad. Other launch targets lack individual interaction acceptance. |
| Task planning | 3 | Validated graph, conditional branches and malformed-input tests. Live model planning remains open. |
| Application routing | 3 | Capability and preference checks with explicit missing/ambiguous results. |
| Coding-agent integration | 2 | Local evidence pipeline works on fixtures. No verified real agent edit on this machine. |
| Workflow orchestration | 4 | Successful fan-out/join, independent artifacts, blocked branches, cancellation and recovery. |
| Concurrency safety | 4 | Shared-resource tests, mutation exclusion and repeated-cancellation cleanup. No live two-agent load test. |
| Security | 3 | Scoped execution, tested permission boundaries, redacted device status and standard-user storage. Assurance is limited to the exercised interfaces. |
| Reliability | 3 | Regression checks and failure handling passed. Real provider/hardware combinations remain open. |
| Performance | 3 | Measured local scheduling and HUD memory. Short software-render CPU remains high. |
| Testing | 4 | Python, Qt, Node, Edge, native Windows apps and a public HTTP source. Paid/live services and hardware still pending. |
| Extensibility | 3 | New step types can reuse the declarative vocabulary and isolated platform adapters. Fedora has no tested backend. |
| Maintainability | 3 | No new service or package dependency. Native Windows controls and provider CLIs need ongoing compatibility tests. |
| Overall readiness | 3 | Local Windows preview. Stable release and general unattended coding remain gated by the blockers above. |

See the scenario-by-scenario acceptance evidence, reproducible commands, performance observations, bug register and remaining release gates. [Engineering test report](PART_05_TEST_REPORT.md) · [Windows browser and HUD evidence](PART_05_WINDOWS_ACCEPTANCE_REPORT.md)
