# Part 5 Windows remediation results

Tested on Windows 11 build 26300 with the checkout’s x64 CPython 3.11.9. Branch `codex/part-05-workflows` was at `682ef3bc1ee30dfba530e900c24c0add579002d6` plus local changes. The eight Hydrogen reports in this folder describe the pre-remediation baseline. This report describes the subsequent implementation and tests.

## What worked on this PC

- **A complete coding workflow** ran under one native approval. The signed-in Store Codex CLI changed only `sample.py` in a disposable Git repository. Its original failing assertion passed with the same case identity. Gemini accepted the report and local checks. A fresh read-only Codex session inspected the implementation and test, identified the exact assertion and produced a review. Ultron compared ordinary worktree hashes before and after that review. The workflow reported two of two steps completed.
- **Six app commands** went through Ultron’s desktop command handler, local permission UI and Windows window verification. The snapshot contained 107 inventory entries and 54 eligible launch targets. Registration eligibility describes what Ultron can launch. The per-app results below identify the six windows actually exercised.
- **Documents discovery and editor handoff** used the actual Windows Documents Known Folder. An isolated directory contained two projects and one matching source file. Ultron returned both project references, preserved the choice, and verified a VS Code window for the chosen project after native approval.
- **Eight real Gemini Live selections** used typed utterances and the production desktop tool schema. Each session stopped at the first proposed tool call. The model received the utterance and schemas. The execution trials used real native approval, Windows tools and the production dispatcher, with a local session endpoint collecting status messages.
- **The full automated suite** passed 212 Python tests, 69 subtests and seven JavaScript tests. Coverage with branches enabled was 76.51% overall and 88.84% for the security group.
- **Emergency stop** interrupted an approved Brave step while its worker was active. The dependent report was cancelled, the worker drained and the Workspace contained zero output files.

## Implementation by file

| Area | Affected files | Change |
| --- | --- | --- |
| Installed apps and policy | `core/app_catalog.py`, `core/windows_actions.py`, `core/tools.py`, `core/policy.py`, `core/tool_dispatch.py` | Enumerate and revalidate registered targets, resolve aliases, verify package or process identity and show R2 launch previews. Broker session-scoped filesystem requests and Part 5 operations through correlated policy and audit events. |
| Scoped files and projects | `core/filesystem.py`, `core/workflow_actions.py`, `core/workflows.py`, `core/live.py`, `ui.py` | Resolve Known Folders and locally chosen roots. Exclude private paths and linked descendants. Bind opaque item references and read previews to file identity. Validate coding and IDE targets before handoff. |
| Coding and review | `core/coding_tasks.py`, `core/coding_evidence.py`, `core/live_provider.py` | Discover the installed Store CLI, verify MXC, hash a bounded checkout, run fixed read-only regressions with the base interpreter, obtain structured Gemini feedback and run a fresh read-only review. Surface bounded service diagnostics. |
| Session and HUD | `core/live.py`, `core/workflow_controller.py`, `core/desktop_context.py`, `core/prompt.txt`, `core/window_observation.py`, `actions/proactive.py`, `ui.py`, `dashboard/static/app.html`, `dashboard/static/app.js` | Track pending tool work and teardown, report actual capabilities, restore command state, serialize approval dialogs, handle picker cancellation, label reconstructed images, fix activity timing and remove misleading HUD controls. |
| Verification | `tests/test_runtime_remediation.py`, `tests/test_app_catalog.py`, `tests/test_coding_tasks.py`, `tests/test_window_observation.py`, `tests/test_phase3_live.py`, `tests/test_workflows.py`, `tests/windows_coding_smoke.py`, `tests/windows_live_acceptance.py` | Exercise Win32, Qt, policy, scoped browsing, provider interruption, regression identity, CLI isolation, real account-backed calls and emergency stop. Existing dashboard, workflow, packaging and browser suites also ran. |
| Operator guides and cleanup | `docs/WINDOWS_SETUP.md`, `docs/APPLICATION_CAPABILITY_MATRIX.md`, `docs/CODING_AGENT_INTEGRATION_GUIDE.md`, `docs/PART_05_HANDOVER.md`, `docs/SCREEN_INTELLIGENCE_DESIGN.md` and this report | Updated the current host capabilities, Windows setup and verification procedure. Removed the requested root `summary.txt` fixture. Other local Part 5 changes remain in the checkout. |

## Audit defect resolutions

| Finding | Status | Change and evidence |
| --- | --- | --- |
| H-01 | Verified | Standalone `open_app` resolves eligible installed apps. All six original app commands reached verified Windows windows. |
| H-02 | Verified | Gemini receives an R0 `discover_apps` tool. Real Gemini Live chose discovery or launch for every named app. |
| H-03 | Verified on this host | Package family and app ID checks, install-root validation, script-host exclusions, argument-free activation and registration rechecks yielded 54 eligible targets. Classic and packaged launches passed. |
| H-04 | Fixed and tested | Win32 callbacks explicitly continue on all paths. Created visible and hidden test windows and set a nonzero last-error value. The callback visited both visible windows. The original early-stop symptom did not reproduce on this binding during the baseline comparison. |
| H-05 | Verified within scope | R0 metadata searches, native R2 editor handoff and R3 digest-bound UTF-8 reads. Real Documents returned two projects. Regression tests checked linked descendants, traversal, protected files, expired references and content changes between preview and read. |
| H-06 | Verified | The runtime constructs the actual desktop declarations in one place. SDK schema validation and named-tool consistency passed. Live Gemini selected `find_projects` and `search_files` for the original Documents examples. |
| H-07 | Verified | Store package discovery found Codex without a CLI on the Start-menu PATH. The inventory also found the VS Code and Antigravity IDE launchers. The real CLI passed sign-in and interface preflight. |
| H-08 | Verified | Corrected MXC permission keys and bounded stderr classification. MXC startup, denied protected reads and denied read-only writes passed under the production interpreter. |
| H-09 | Verified | A bounded Python walker and isolated runner work without Git on the normal Windows user PATH. Both production `python.exe` and `pythonw.exe` passed the smoke check. Tests distinguish same-named functions in different modules. |
| H-10 | Verified for Codex | A fresh read-only reviewer produced findings against the repaired checkout and preserved its content hashes. Antigravity IDE supports interactive launch. OpenCode and unattended Antigravity have no verified adapter on this PC. |
| H-11 | Verified within scope | Foreground app/title sharing requires native review and rejects protected windows. A real Win32 synthetic control exercised the blank-paint fallback. Exact text and frame approval tests passed. Physical multi-monitor capture remains untested. |
| H-12 | Verified | The receive loop schedules and tracks bounded tool batches. A pending review was cancelled during a provider interruption and go-away. Stop and closed-session tests checked cleanup. |
| H-13 | Verified | Failed sends and offline text input reset the HUD to MUTED or LISTENING. Both paths passed regression tests. |
| H-14 | Verified | Part 5 dispatcher and background workflow events carry the originating correlation ID. An invalid workspace filename produced one denial. The real approved stop and coding trials recorded correlated outcomes. |
| H-15 | Verified | Verified installed apps request native approval at the applicable tier. Basic opt-in remains restricted. Cancellation returns an explicit reason, and an absent Chrome registration produced an actionable result. |
| H-16 | Verified | Overlapping reviews queue. Cancelled awaiters and expired project pickers release Qt dialogs. Two concurrent review requests ran in order and the live Qt picker closed after cancellation. |
| H-17 | Verified within scope | Native note operations preserve observation errors. Typed app commands use registered launch adapters. Selected-window tests and the six real launch checks passed. |
| H-18 | Verified for timing | Typed commands update activity. Proactive messages measure time from actual user activity. The regression measured 30 minutes of silence. Wake-word startup retains explicit desktop microphone activation. |
| H-19 | Verified | Phone-only controls and simulated radar targets were removed from the desktop HUD. Qt seed/restore, local command forwarding and Edge browser checks passed. The repository root has no `summary.txt`. |
| H-20 | Verified for listed gates | Full automated gates, two production interpreter modes, real Windows apps, public HTTP research, Gemini Live intent selection, native consent, paid coding/review and emergency stop were exercised. Hardware and provider limits appear below. |

## Windows acceptance observations

| Command or fixture | Live result |
| --- | --- |
| Launch Brave | Verified the existing registered Brave window. Gemini first selected discovery. |
| Launch WhatsApp | Activated the registered package and verified its visible window. Gemini proposed launch. |
| Launch Antigravity IDE | Verified the existing editor window. Gemini first selected discovery. |
| Launch ChatGPT | Verified the existing packaged window. Gemini first selected discovery. |
| Launch Calculator | Activated the package and verified its visible window. Gemini proposed launch. Calculator was closed at a later inventory check. |
| Launch File Explorer | Activated Explorer and verified a file-browser window. Gemini proposed launch. |
| Launch Google Chrome | The live catalog had no matching launchable registration. Ultron returned a missing-app result. |
| Open my project files in the Documents folder | Actual Gemini Live selected `find_projects`. The execution fixture listed two projects and VS Code opened the selected one. |
| Search Documents for a synthetic filename | Actual Gemini Live selected `search_files`. Scoped execution found one matching `sample.py` in the disposable fixture. |
| Public article and project workflows | Eight two-project runs verified separate reports. Public Wikipedia research produced dependent notes, slides and a joined summary. The repeatable benchmark uses a test consent callback for its isolated fixtures. |
| Active workflow stop | The real native approval and production shutdown path yielded `launch=interrupted`, `report=cancelled`, with zero Workspace files. The harness supplied an idle provider transport and disabled its test server listener. |

## Reproduce the release checks

Run in PowerShell from the checkout. The existing Windows test kit supplies test-only Python packages to the production interpreter. The application lockfiles and production dependencies were unchanged. The two `-E -s` CLI and live trials ignore the test package path.

```powershell
$prod = '.\.venv\Scripts\python.exe'
$kit = Join-Path $env:TEMP 'ultron-phase03-tools'
$extra = Join-Path $kit 'python-nuget\tools\Lib\site-packages'
$env:QT_QPA_PLATFORM = 'offscreen'
$env:ULTRON_RENDER_MODE = 'software'
& $prod -E -s ULTRON_SETUP.py --check
& $prod -m compileall -q core dashboard ui.py main.py tests
$env:PYTHONPATH = $extra
& $prod -m coverage run -m pytest -q --tb=short
& $prod -m coverage report --fail-under=70 --precision=2 --format=total
& $prod -m coverage report --fail-under=82 --include='core/policy.py,core/tool_dispatch.py,dashboard/server.py,dashboard/transport.py,memory/config_manager.py' --precision=2 --format=total
& $prod -m ruff check .
git diff --check
node --test tests/dashboard_client.test.cjs
```

Each command above exited **0**. The coverage thresholds were 70% overall and 82% for the security group.

```powershell
$profilePath = Join-Path $env:TEMP 'ultron-remediation-350b0064-03c3-485e-8471-4d8f08fb7095'
& $prod -m tests.windows_workflow_smoke --public-article
& $prod -m tests.windows_hud_smoke --profile-root $profilePath --reminder seed
& $prod -m tests.windows_hud_smoke --profile-root $profilePath --reminder restore
$env:PYTHONPATH = (Join-Path $kit 'browser-deps') + ';' + $extra
$env:ULTRON_TEST_BROWSER = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
& $prod -m tests.browser_smoke
& $prod -m tests.scan_distribution --verify-package
```

Each command above exited **0**. The workflow median was 106.47 ms for two projects. Public article to three outputs took 1,979.6 ms. The HUD became ready in 741.3 ms on seed and 653.8 ms on restore. The software renderer emitted GPU fallback messages and used about 188–189% of one logical CPU during the short offscreen idle samples. Edge passed pairing, authenticated WebSocket, reminder and reconnect checks. The package verifier scanned the source tree and verified two byte-identical in-memory ZIP builds.

Run these isolation checks in a new PowerShell window. Resetting PATH to the standard Windows launch environment exercises Store Codex discovery and the Git-independent inventory.

```powershell
$prod = '.\.venv\Scripts\python.exe'
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
& $prod -E -s -m tests.windows_coding_smoke
$app = Start-Process -FilePath (Resolve-Path '.\.venv\Scripts\pythonw.exe') -ArgumentList '-E','-s','-m','tests.windows_coding_smoke' -WindowStyle Hidden -Wait -PassThru
$app.ExitCode
```

Both processes exited **0** on the final implementation. The fixed sandbox runner could read its own test runtime, refused the synthetic private files and refused a write in read-only mode. The smoke also observed the same test case fail and then pass.

## Reproduce the live trials

Use a fresh interactive PowerShell session with Git available for disposable repository setup. The coding command uses the configured Gemini key and signed-in Codex account. These trials use real desktop approvals. The project harness deletes its own temporary fixture when the run finishes. Applications started or reused during testing may stay open.

```powershell
& .\.venv\Scripts\python.exe -E -s -m tests.windows_live_acceptance --apps Brave WhatsApp "Antigravity IDE" ChatGPT Calculator "File Explorer" "Google Chrome" --project
& .\.venv\Scripts\python.exe -E -s -m tests.windows_live_acceptance --intents
& .\.venv\Scripts\python.exe -E -s -m tests.windows_live_acceptance --coding
& .\.venv\Scripts\python.exe -E -s -m tests.windows_live_acceptance --stop
```

Each of the four scenarios above completed with exit **0** during acceptance. The first combined coding attempt exited **1** when the original Gemini review alias timed out. A standalone `--review` trial exited **1** when its approval closed. Two subsequent approved combined trials exited **0**, including a repeat with the final regression runner. Each changed one fixture file, passed the previously failing case, obtained Gemini acceptance and finished the independent read-only review.

## Remaining limits and operator decisions

- The previous `gemini-flash-latest` alias returned a timeout and HTTP 504. A listed `gemini-2.5-flash` returned HTTP 404 on a generation request. The tested default is now `gemini-flash-lite-latest`. `ULTRON_GEMINI_REVIEW_MODEL` overrides it. Provider availability and quotas still affect new runs.
- App discovery and opening are supported across eligible registrations. Editing, reading or completing work inside an app requires an operation-specific adapter. The read-only review validates content hashes over bounded ordinary project files. Protected credential paths and Git metadata are excluded. The walker supports common ignore patterns and has entry, depth and byte limits.
- Python repair verification requires a supported preserved suite. The standard-library fallback supports unittest and simple zero-argument test functions. Complex pytest fixtures and other languages require a supported runner.
- The real Known Folder and a synthetic inner-link/junction boundary were tested on this machine. A separately provisioned OneDrive tenant, a physical phone on LAN, live microphone/speaker pacing, camera, and mixed-DPI hardware were outside this run. Native volume and basic app consent remain controlled in **Permissions**.
- Exact file-content sharing, new app launches, editor handoffs and coding retain native consent. The screen fallback reconstructs verified editor text and labels the image. A visible editor window with the requested name is the handoff evidence. It cannot certify a later edit or distinguish two identically titled windows.
- The checkout includes earlier uncommitted Part 5 work. This remediation was left local on its existing branch. No release artifact was published.
