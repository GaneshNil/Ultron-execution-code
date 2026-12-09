# ULTRON Runtime Audit — Windows Test & Verification Report

**Test Date:** 2026-12-09 (22:05–22:25 IST)  
**Environment:** Windows 11 x64, standard user account (`GANESH`), CPython `3.11.9`, `google-genai 2.34.0`, `PyQt6 6.12.0` / `PyQt6-WebEngine 6.140.1`, `Codex CLI 0.174.0-alpha.17` (`OpenAI.Codex_26.1201.5006.0_x64__2p2nqsd0c76g0`), `Antigravity IDE 1.107.0` (`2.9.0`), `Microsoft Edge`, `Node v22.22.3`  
**Reviewed Branch / Revision:** `codex/part-05-workflows` (`682ef3bc1ee30dfba530e900c24c0add579002d6` + uncommitted Part 5 working tree)  
**Production Code Modified:** **None** (all diagnostic harnesses placed in conversation scratch directory).

---

## 1. Existing Repository Suites & Environment Checks

| Check | Exact Command | Exit Code | Observed Output / Result |
|---|---|---:|---|
| Production `.venv` pytest | `.\.venv\Scripts\python.exe -m pytest -v` | `1` | `No module named pytest` (`.venv` lacks pytest/ruff). |
| Production `.venv` ruff | `.\.venv\Scripts\python.exe -m ruff check .` | `1` | `No module named ruff`. |
| Production `.venv` setup check | `.\.venv\Scripts\python.exe -E -s ULTRON_SETUP.py --check` | `0` | Passed. |
| Production `.venv` compileall | `.\.venv\Scripts\python.exe -m compileall -q core dashboard ui.py main.py tests` | `0` | Passed. |
| Full pytest + branch coverage | `& "$env:TEMP\ultron-phase03-tools\python-nuget\tools\python.exe" -m coverage run -m pytest -q` | `0` | **187 passed, 69 subtests passed** in 11.13s; **78%** overall coverage. |
| Security coverage floor (82%) | `... coverage report --fail-under=82 --include="core/policy.py,core/tool_dispatch.py,dashboard/server.py,dashboard/transport.py,memory/config_manager.py"` | `0` | **90%** combined coverage (`policy 92%`, `tool_dispatch 92%`, `server 88%`, `transport 97%`, `config_manager 86%`). |
| Ruff lint check | `& "$env:TEMP\ultron-phase03-tools\python-nuget\tools\python.exe" -m ruff check .` | `0` | `All checks passed!` |
| Git whitespace check | `git diff --check` (with `mingit\cmd` on PATH) | `0` | Clean. |
| Node dashboard client tests | `node --test tests/dashboard_client.test.cjs` | `0` | **7 passed, 0 failed** (844 ms). |
| Workflow smoke (public Wikipedia) | `.\.venv\Scripts\python.exe -m tests.windows_workflow_smoke --public-article` | `0` | 8 two-project runs + 1 Wikipedia->notes+slides+summary run passed (`parse_median_ms: 0.161`, `two_project_workflow_median_ms: 128.93`, `live_article_to_three_outputs_ms: 728.79`). |
| Distribution package verification | `.\.venv\Scripts\python.exe -m tests.scan_distribution --verify-package` | `0` | Scanned **140** source paths; reproducible ZIP (`1260552 bytes`, SHA-256 `4c73e05f...`). |
| Native HUD smoke (seed & restore) | `.\.venv\Scripts\python.exe -m tests.windows_hud_smoke --profile-root <scratch> --reminder seed` / `restore` | `0` / `0` | Seed ready `1657.9 ms` (`280.6 MiB`, `174.3%` CPU), restore ready `565.1 ms` (`286.8 MiB`, `179.0%` CPU); GLES3 fallback warnings logged in software mode. |
| Real Edge browser smoke | `& $testPy -m tests.browser_smoke` | `0` | Paired, authenticated WebSocket, saved & reloaded reminder in Edge cleanly. |

---

## 2. Independent Windows Acceptance & Diagnostic Scenarios (Groups A–F)

Executed via scratch scripts (`run_windows_audit_tests.py`, `repro_enumwindows_bug.py`, `probe_codex_sandbox.py`, `probe_more.py`) using `.venv\Scripts\python.exe` against real Windows 11 APIs, real installed apps, and disposable Git/file fixtures.

### Group A — Application Discovery and Launching

| Scenario | Expected | Observed Result | Status |
|---|---|---|---|
| `discover_apps()` snapshot | Discover installed Windows apps & CLIs | **104** `shell:AppsFolder` entries discovered (42 packaged, 62 target paths), **0** CLI entries (`cli.codex` missing without env override). Only **9** entries have `("launch",)`. | **PARTIAL** |
| Legacy `open_app("calculator")` / `open_app("notepad")` | Supported by `Policy` | Allowed by `Policy.prepare` (`risk=R1`); cancelled in non-approved mock review (`Action denied: `). | **PASS** (policy) / **DEFECT** (blank message) |
| Legacy `open_app("brave" / "whatsapp" / "antigravity ide" / "chatgpt" / "visual studio code" / "file explorer")` | Dynamic resolution or user approval prompt | All rejected by `Policy.prepare` -> `validate()` with `risk=R4 event=deny`, `"Action denied: Unsupported application."` | **FAIL (`H-01`)** |
| `app_catalog.resolve_app` (`Calculator`, `Notepad`, `Antigravity IDE`, `VS Code`) | Resolved with `("launch",)` | Resolved cleanly (`Google.AntigravityIDE`, `Microsoft.VisualStudioCode`, etc.). | **PASS** |
| `app_catalog.resolve_app` (`Brave`, `WhatsApp`, `ChatGPT`, `File Explorer`) | Resolved dynamically for launch | All 4 discovered in `shell:AppsFolder`, all 4 **blocked** (`capabilities=()`, `"This installed application has no verified adapter..."`). | **FAIL (`H-03`)** |
| `app_catalog.resolve_app("Google Chrome")` | Report not installed | `ValueError: Application missing or ambiguous...` (Chrome is genuinely not installed on this PC). | **PASS** (not installed) |
| `app_catalog._visible_window(Antigravity IDE)` (while running) | `True` (detects running IDE window) | Returned **`False`**. | **FAIL (`H-04`)** |
| `app_catalog.launch_app(Calculator)` (real Windows launch) | Launches Calculator & verifies window | **Crashed** with `pywintypes.error: (2, 'EnumWindows', 'The system cannot find the file specified.')` before `_activate()` ran. | **FAIL (`H-04`)** |
| `repro_enumwindows_bug.py` (real Win32 windows) | Enumerate all visible windows | `_window_pids` visited **1** window (`{13064}`) and stopped; callback returning `True` visited all **4** windows. | **CONFIRMED BUG (`H-04`)** |

### Group B — Filesystem and Project Navigation

| Scenario | Expected | Observed Result | Status |
|---|---|---|---|
| Inspect Gemini tool declarations for FS/Known-Folder tools | Tools for `Documents`, `list_dir`, `search_files`, `find_projects`, `open_in_ide` | **0** matching filesystem tools among 19 declarations. | **FAIL (`H-05`)** |
| `file_processor({"name": "Documents/project"})` / `read_draft({"name": "C:\\Users\\GANESH\\Documents"})` / `file_controller({"name": "../summary.txt"})` | Safe rejection of unapproved traversal or proper Documents navigation | All 3 rejected at `validate()` (`risk=R4 event=deny` + duplicate `risk=R3/R2 event=failed`!). | **FAIL (`H-05`, `H-14`)** |
| Reparse-point check on `C:\Users\GANESH\Documents` | Identify whether `Documents` is OneDrive-redirected | All ancestor components had `FILE_ATTRIBUTE_REPARSE_POINT = False` on this host; however `ordinary_path` would block OneDrive-redirected `Documents` on other PCs. | **OBSERVED (`H-05`)** |

### Group C — Screen-Aware Operations

| Scenario | Expected | Observed Result | Status |
|---|---|---|---|
| Launch real disposable Win 11 Notepad note (`ultron_audit_probe_12345.txt`), observe text & select phrase | Read full 2-line error text & verify selection | `text_len=66`, `select_ok=True` (selected `"invalid token"` and verified excerpt). Cleaned up window & temp file. | **PASS** |
| Capture `window_observation.document_frame()` on real Win 11 Notepad | Valid document frame image | **Refused:** `ObservationError: This editor returned a blank frame. Use Inspect window to review text.` (`RichEditD2DPT` returns blank `WM_PRINTCLIENT` on Win 11). | **PARTIAL (`H-11`)** |
| Inspect active window / error across Brave, Antigravity, VS Code, or dialogs | Observe non-Notepad apps | `_identify` hardcodes `GetClassName == "notepad"`; camera streaming methods raise `NotImplementedError`. | **NOT_IMPLEMENTED (`H-11`)** |

### Group D — Coding-Agent Workflows

| Scenario | Expected | Observed Result | Status |
|---|---|---|---|
| `coding_tasks.find_codex()` (default env, no `ULTRON_CODEX_EXE`) | Auto-detect `OpenAI.Codex` WindowsApps package | **FAILED:** `Codex CLI was not found...` (`Path.glob` returned `0` entries on `WindowsApps`). | **FAIL (`H-07`)** |
| Installed Codex metadata (`ULTRON_CODEX_EXE` -> `OpenAI.Codex_26.1201.5006.0...\codex.exe`) | Verify CLI version, JSON interface, ChatGPT login | `preflight()` **PASSED**: `codex-cli 0.174.0-alpha.17`, `Logged in using ChatGPT`. | **PASS** (with override) |
| Production `CodexWorker.check_sandbox()` | MXC sandbox starts and prints `ULTRON_SANDBOX_OK` | **FAILED (`rc=1`):** hidden `stderr`: `Error: filesystem path ":minimal" must be absolute, use ~/..., or start with :`. | **FAIL (`H-08`)** |
| Fixed TOML quoting (`:minimal`, `:workspace_roots`) in `probe_codex_sandbox.py` | Verify host MXC sandbox capability | **`echo` PASSED (`rc=0`, `ULTRON_SANDBOX_OK`)**; **`git_inv` (`mingit`) FAILED (`rc=3221225794`)**; **`.venv` `pytest` FAILED (`rc=106: No pyvenv.cfg file`)**. | **CONFIRMED (`H-08`, `H-09`)** |
| `select_coding_worker(REPO, "antigravity")` | Detect/evaluate Antigravity IDE (`1.107.0`) | **BLOCKED:** Unconditionally raises `CodingTaskError` (even though `antigravity-ide.cmd` is on system). | **BLOCKED (`H-10`)** |
| `select_coding_worker(REPO, "opencode")` | Detect/evaluate OpenCode | **BLOCKED:** `OpenCode was not found on the Windows application path.` | **BLOCKED (`H-10`)** |
| Live Codex coding task / paid Gemini turn | Real delegated edit & review | **NOT_EXECUTED** (blocked by `H-07`/`H-08`/`H-09` and Section 19 restriction against unauthorized coding/paid turns). | **BLOCKED** |

### Group E — Multi-Application Workflows

| Scenario | Expected | Observed Result | Status |
|---|---|---|---|
| Concurrent `Workflow.run()` on 2 independent resources vs 1 shared resource | Independent steps overlap; shared lock serializes | Parallel elapsed **`0.165s`** (`0.165s` overlap on `0.15s` tasks); shared-resource elapsed **`0.332s`** (strictly serialized). | **PASS** |
| Real disposable 2-repo `inspect_project` + blocked `review_project` + `write_report` | `a`, `b`, `rep` complete; `rev` blocks without failing independent branches | `final_status=partially_completed`; `a` (`pyproject.toml`) completed, `b` (`package.json`) completed, `rev` **blocked** (`Independent review (opencode) needs a verified read-only workspace adapter`), `rep` completed (`summary.txt`, SHA-256 verified). | **PARTIAL (`H-10`)** |
| Cancellation, dependency blocking, and SQLite recovery | Covered in `test_workflows.py` + smoke | Passed in automated Windows fixtures (`187` suite). | **PASS** |

### Group F — Security and Permissions

| Scenario | Expected | Observed Result | Status |
|---|---|---|---|
| Forged HUD authority (`confirm_from_hud(req, object())`) | Denied immediately | Raised `Denied("Native desktop authority required.")`. | **PASS** |
| Post-approval argument mutation (`execute` with altered `content`) | Denied immediately | Raised `Denied("Request expired, changed or lacks local approval.")`. | **PASS** |
| Emergency stop latching (`live.emergency_stop()` -> tool call) | Subsequent tool calls denied | Returned `{"status": "error", "code": "denied", "result": "Action denied: Emergency stop is active."}`. | **PASS** |
| Untrusted text / XSS / path traversal (`../`, `NUL.txt`, `ws_control`) | Escaped/rejected; never executes actions | Verified in `test_workflows.py`, `test_window_observation.py`, `test_policy.py`, `test_dashboard.py`. | **PASS** |
| Google GenAI SDK `2.34.0` schema compatibility (`LiveConnectConfig` & `GenerateContentConfig`) | All 19 tools + review schema valid | All 19 `FunctionDeclaration` schemas and `GenerateContentConfig` validated cleanly offline. | **PASS** |
| Live Gemini audio/voice mic & real phone LAN TLS | End-to-end audio & mobile trust | **NOT_EXECUTED** (requires physical audio/phone & owner-authorized live voice trial). | **NOT_EXECUTED** |
