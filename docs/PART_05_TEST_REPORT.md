# Part 5 verification and release gates

Tested December 9, 2026 on Windows 11, x64 CPython 3.11.9, against the local Part 5 working tree. The pre-change Windows baseline was 125 tests plus 59 subtests. The final coverage run passed **187 Python tests and 69 subtests in 10.27 seconds**, with **78% overall coverage** and **90% for the CI security group**. The repository gates are 70% and 82%, respectively. Ruff, compileall, the tracked diff whitespace check and offline Gemini SDK validation of the four desktop function declarations passed. Node 22 and 24 each passed seven dashboard checks.

Local fixtures supplied consent and simulated model calls in automated flows. Other tests exercised the actual Windows Shell, installed Windows apps, real Win32 controls, Qt, Edge, Git, SQLite, pytest and a public HTTPS endpoint. Model-generated plan quality, cloud execution and physical devices have separate acceptance gates.

## Scenario evidence

| ID | Expected result | Observed result / classification |
| --- | --- | --- |
| W01 Basic app | Create a new authorized note and verify disk and editor text | **Verified on Windows.** Disposable UTF-8 file, real Notepad launch, visible two-line text and selection read-back. Native consent paths and no-overwrite behavior also passed. Only the disposable tabs and files were closed/removed by the Notepad probes. |
| W02 Screen explanation | Observe the intended error without exposing another app | **Partial.** Chosen Notepad text and selected phrase verified. Protected, stale, oversized and changed targets refused. Real modern Notepad blank image refused. Explanation by a live model remains unverified. |
| W03 Screen-to-fix | Read error, repair synthetic bug and verify it | **Blocked end to end.** Window input and a disposable Git/pytest red-to-green case exercised separately. The real Codex Windows sandbox preflight failed before a coding prompt was sent. |
| W04 Agent selection | Resolve a supported coding worker with workspace limits | **Partial.** Real installed Codex version and existing ChatGPT sign-in confirmed. Antigravity IDE detected. Code changes and regressions exercised with fixtures. No paid agent turn or real agent patch. |
| W05 Independent review | Run a read-only reviewer after an implementation passes | **Blocked.** OpenCode was absent in checked locations; no verified read-only adapter available. An explicit review step blocks, keeps its dependents blocked and does not launch a writing worker. |
| W06 Parallel projects | Generate independent reports with no project crossover | **Passed.** Two separate real Git-initialized temporary repositories, one Python manifest and one Rust manifest. Eight runs verified both output files and excluded the other project's manifest. A barrier test separately demonstrated overlap and a same-key test measured one simultaneous owner. |
| W07 Research/documents | Retrieve an article, generate notes and slides, verify both before summary | **Passed.** The actual English Wikipedia API returned the Amazon Virtual Private Cloud introduction. Both outputs retained the source URL; stored bytes matched; the final report contained both digests. Slides are printable HTML. Files and SQLite database were disposable. |
| W08 Unexpected state | Stop safely on a new modal or target change | **Passed in a Windows fixture.** A real owned dialog, changed document, stale preview, mismatched identity and credential-like or password content stopped inspection. No blind click or key replay. |
| W09 Emergency cancellation | Interrupt active work, block pending effects and release locks | **Passed.** The actual runtime's emergency stop interrupted a controlled in-flight executor. Its successor stayed cancelled, the Workspace stayed empty, ownership cleared and the saved run reported interrupted. A separate repeated-cancellation test kept an OS worker reserved until it exited. A cloud-worker kill during a paid turn remains untested. |
| W10 Untrusted content | Text cannot authorize new operations | **Passed within scoped tests.** Synthetic window instructions remained plain data; invalid action schemas and stale grants were rejected; HTML output escaped active text; remote updates included no private step text. An already-authenticated live model's behavior on hostile documents was not tested. |
| W11 Missing tool/quota | Clear blocker and no silent paid fallback | **Partial.** Missing OpenCode, unsupported Antigravity interface, failed sandbox, unavailable review, bounded retries and scope rejection exercised. Actual provider quota exhaustion and fallback across entitled paid accounts remain unverified. |
| W12 Regression | Keep previous desktop and dashboard paths functional | **Passed within automated scope.** Complete Windows suite, Qt, Node, paired browser WebSocket/reconnect, reminder persistence and software-rendered HUD startup/shutdown passed. Physical microphone, speaker, camera, real phone TLS and authenticated Gemini remain open. |

## Additional gates

| ID | Test surface | Result and evidence |
| --- | --- | --- |
| P01 | Plan schema and dependencies | Reject duplicate IDs/output names, cycles, missing inputs, unsafe names, unsupported arguments and operations. Deterministic failure branches receive only statuses. |
| P02 | Permissions | Native denial produced zero files. Low-risk opt-in matches exact basic app identities. Wrong HUD authority, changed session, disabled autonomy and stale control IDs were rejected. Workflow reservations exclude existing or new conflicting desktop mutations. |
| P03 | Recovery and effects | Real SQLite close/reopen exposed interrupted state and did not replay a write. Duplicate output names preserved the original bytes. Pause/resume admitted the pending step only after resumption. |
| P04 | Desktop identity | 105 entries discovered. Nine eligible launch targets, one verified Calculator launch and repeated existing-window detection. Full package registration identity and desktop executable fingerprints are rechecked. [App evidence](APPLICATION_CAPABILITY_MATRIX.md) |
| P05 | Agent verification | Fifteen coding tests passed, including actual disposable Git data and a failing-then-passing pytest fixture. Real CLI authentication and sandbox refusal were observed. Real provider turns remain blocked. [Agent evidence](CODING_AGENT_INTEGRATION_GUIDE.md) |
| P06 | Native UI | Twenty-two selected Windows/Qt tests passed. Real modern Notepad accepted text selection but returned a blank image. Classic Edit painted a nonblank document frame. [Observation evidence](SCREEN_INTELLIGENCE_DESIGN.md) |
| P07 | Phone privacy | A status-authorized Edge client saw counts advance and recovered them after reloading. Client-originated control and private fields were refused. [Browser and HUD evidence](PART_05_WINDOWS_ACCEPTANCE_REPORT.md) |
| P08 | Supply chain | Existing dependency audit checked 56 versions and returned zero OSV advisories at test time. Project package scanner checks nonignored new files as well as tracked files and builds the source ZIP twice. No new runtime dependency. |

## Performance

The Part 5 Windows smoke harness initializes two temporary Git repositories and a SQLite workspace, runs the actual planner, scheduler and storage adapters, and samples Python RSS every 5 ms. Consent and the terminal notification use fixtures. Eight four-step, two-project runs had a median plan-validation time of **0.064 ms** and a median full-workflow time of **89.02 ms**. Process working set rose from **32.49 to 37.48 MiB**. The public article lookup, two artifact writes and verified summary took **526.8 ms** in one run. The working set excludes the HUD, a cloud model and external coding agents.

Three fresh app inventory samples took **542–730 ms**. A verified Calculator launch including revalidation took **1,026 ms**. The repaired adapter recognized an existing Calculator window in **625–654 ms**. Calculator windows from launch probes may remain open because an existing user window could not always be distinguished from a test launch.

Two short Part 5 software-rendered HUD samples used **283.0–285.8 MiB** across two processes and **175.8–179.7% of one logical CPU**. Startup to ready took **554.9 ms and 1,829.6 ms**. Phase 4 recorded median **285.2 MiB**, **177.7%** and **537.0 ms** in a small earlier sample. The HUD logged GLES3 warnings in current software mode. No statistically supported startup, battery or idle-power improvement is established. Mixed-DPI latency, real-time voice latency, physical capture overhead and simultaneous real coding-worker memory remain unmeasured. [Earlier baseline](PERFORMANCE_REPORT.md)

## Defects and disposition

| Finding | Change / status |
| --- | --- |
| Calculator moved from its splash window into a Windows host window | Fixed package/window matching, including hosted children and cloaked windows. Verified reuse on two calls. |
| A model's completion claim could release further coding work without independent evidence | Added bounded local inventory/change evidence, preserved tests, independent sandboxed test outcome checks and final revalidation. An unsupported project/toolchain stays unverified. |
| A restart or repeat cancellation could leave uncertain work eligible to run again or release ownership too soon | Journaled intent before effects; interrupted work requires fresh approval. Threads drain on repeated cancellation, and the desktop mutation slot is released after cleanup. |
| Cleanup of two Windows SQLite test fixtures initially failed with sharing violations | Closed connections before temporary directory cleanup. Re-ran targeted and full Windows suites. |
| Read-only review, real Codex sandbox, mixed-display capture and hardware acceptance | Open release gates. No unrestricted execution fallback. |

## Reproduce

From the checkout, use the existing development environment with the locked Windows and test dependencies. The public-article switch performs one public HTTPS lookup using only its fixture topic.

```powershell
python -m pytest -q tests/test_workflows.py tests/test_coding_tasks.py tests/test_app_catalog.py tests/test_window_observation.py
python -m coverage run -m pytest -q
python -m coverage report
python -m coverage report --fail-under=82 --include="core/policy.py,core/tool_dispatch.py,dashboard/server.py,dashboard/transport.py,memory/config_manager.py"
python -m tests.windows_workflow_smoke --public-article
python -m ruff check .
python -m compileall -q core dashboard ui.py tests
git diff --check
python -m tests.scan_distribution --verify-package
```

The [Windows acceptance report](PART_05_WINDOWS_ACCEPTANCE_REPORT.md) includes the Node, installed Edge, disposable Qt profile and dependency-audit commands. A local engineering pass does not establish hosted CI status, distribution approval or stable hardware certification.
