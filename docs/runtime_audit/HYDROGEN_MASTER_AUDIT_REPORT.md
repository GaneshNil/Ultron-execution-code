# ULTRON Runtime Audit — Master Audit Report

**Audit Date:** 2026-12-09  
**Reviewed Repository:** `C:\Users\GANESH\Documents\Antigravity\Ultron-execution-code`  
**Reviewed Branch / Git Revision:** `codex/part-05-workflows` at `HEAD` `682ef3bc1ee30dfba530e900c24c0add579002d6` (*Improve Windows reliability, command handling, and speech playback*, Phase 4) plus the **uncommitted Part 5 working tree** (13 modified tracked files, `+768/-28` lines; 22 untracked source/test/doc files plus `summary.txt`).  
**Audited By:** Independent Engineering Audit Team (Gemini 4 Hydrogen)  
**Final Verdict:** **FAIL**  
**Weighted Project Rating:** **4.30 / 10**

---

## 1. Executive Summary

An independent, evidence-based audit of the ULTRON implementation (Parts 1–5) was performed against the repository source code, documentation, Git history, Windows 11 execution environment, live audit logs (`%LOCALAPPDATA%\ULTRON-Secure\audit.log`), installed applications, and safe diagnostic tests.

The audit **confirms all seven user-observed failures** from the running desktop application and establishes that the live installation is **not running a stale checkout** (`Ultron.lnk` in both Start Menu and Desktop launches the exact Part 5 working tree under `.venv\Scripts\pythonw.exe -E -s START_ULTRON.pyw`). Rather, the user-facing failures stem from **architectural disconnection, hardcoded legacy restrictions, missing filesystem navigation tools, and untested Win32/CLI integration defects** inside the Part 5 working tree itself.

Specifically:
1. **Hardcoded Phase 1 `open_app` tool (`Calculator`/`Notepad` only)** remains exposed in `core/tools.py` and `core/policy.py`, shadowing Part 5's `app_catalog` and triggering `risk=R4 event=deny` (`Unsupported application.`), directly confirmed in the user's real session log (`2026-12-09T16:27:26Z`).
2. **Part 5's `core/app_catalog.py` is disconnected from standalone launch/discovery**: Gemini has no `discover_apps` or standalone `launch_app` tool, `core/prompt.txt` restricts `plan_desktop_workflow` to multi-step/multi-app requests, and `app_catalog.py` itself hardcodes launch capability to **only 9 of 104 discovered apps** — excluding installed **Brave**, **WhatsApp**, **ChatGPT**, and **File Explorer**.
3. **Win32 `EnumWindows` callback bug in `core/app_catalog.py::_window_pids()`** omits `return True`, halting enumeration after window #1 and crashing `launch_app()` on Windows 11 with `pywintypes.error: (2, 'EnumWindows', 'The system cannot find the file specified.')` (observed directly during live Calculator testing and Antigravity window checks).
4. **Zero authorized filesystem/project navigation tools exist**: all file tools (`file_controller`, `file_processor`, `read_draft`) are restricted to `%LOCALAPPDATA%\ULTRON-Secure\workspace.sqlite` with single-component filenames, and no tool resolves Windows Known Folders (`Documents`), lists directories, searches files, or opens projects in IDEs.
5. **Codex coding delegation fails on four independent host/runtime defects**, including a broken `WindowsApps` `glob()` in `find_codex()`, invalid TOML key quoting (`":minimal"`) hidden by `stderr=DEVNULL` that caused the Windows MXC sandbox to fail (even though MXC itself works when the quoting is fixed!), missing `git.exe` on default `PATH` / DLL failure in MXC, and missing `pytest` + sandbox `.venv` unreadability during regression checks.
6. **Multi-agent routing and independent read-only review (`review_project`) are stubs/hardcoded denials**, and screen intelligence is restricted to Win32 `Edit`/`RichEdit` controls inside Microsoft Notepad (where `WM_PRINTCLIENT` returns blank frames on Windows 11 Notepad).

ULTRON retains **strong local security foundations** (DPAPI secret storage, NTFS protected user directory ACLs, one-time dashboard pairing/TLS/CSP, one-use approval tokens, digest-bound reads, and emergency stop), which must be preserved while correcting the functional and integration defects.

---

## 2. Current Project Condition & Environment Verification

- **Host OS:** Windows 11 (x64), running under standard user `GANESH`.
- **Launcher & Entry Point:**
  - Start Menu (`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Ultron.lnk`) and Desktop (`%USERPROFILE%\Desktop\Ultron.lnk`) both invoke:
    `C:\Users\GANESH\Documents\Antigravity\Ultron-execution-code\.venv\Scripts\pythonw.exe -E -s "...\START_ULTRON.pyw"`
  - `START_ULTRON.pyw` calls `ULTRON_SETUP.check_setup(ROOT)` and then `main.main()`.
  - Only one copy of `START_ULTRON.bat` exists under `$env:USERPROFILE`.
- **Runtime Environment:** CPython `3.11.9` x64, `google-genai 2.34.0`, `PyQt6 6.12.0` / `PyQt6-WebEngine 6.140.1`, Gemini API key configured via DPAPI (`config/api_keys.json` non-secret keys empty, encrypted key active).
- **Important Environment Mismatch:** Testing tools (`pytest 9.2.0`, `ruff 0.17.6`, `coverage 7.18.0`, `playwright 1.65.3`, `mingit`, `node 22.22.3`) live only in `%TEMP%\ultron-phase03-tools\`, **not** in production `.venv` or default Windows user `PATH`. As a result, `git.exe`, `pytest`, `codex.exe`, `opencode`, and `agy` are absent or unresolvable in the real desktop runtime (`shutil.which(...) == None`).
- **Live User Runtime Evidence (`%LOCALAPPDATA%\ULTRON-Secure`):**
  - `workspace.sqlite` has 0 stored files and 0 workflow snapshots — confirming **zero workflows ever executed** during real usage.
  - `audit.log` up to `2026-12-09T16:30:21Z` (22:00 IST) shows real `youtube_video` and `web_search` approvals/completions, two `low_risk` toggles, and `16:27:26Z source=model operation=open_app risk=R4 event=deny` (reproducing the user's `"Launch WhatsApp."` failure).

---

## 3. Confirmed Major Issues

1. **H-01 / H-02 / H-03 / H-04 (P1):** Application launch and discovery pipeline is fractured across a hardcoded 2-app `open_app` tool, a disconnected 9-app `app_catalog` allowlist (out of 104 discovered apps), missing standalone Gemini tools, and a broken Win32 `EnumWindows` callback (`_window_pids` missing `return True`).
2. **H-05 (P1):** Total absence of authorized Windows Known Folder (`Documents`), directory listing, file search, project/Git discovery, and IDE-open tools.
3. **H-06 (P1):** System prompt (`core/prompt.txt`) and tool descriptions contradict Part 5 capabilities, direct Gemini to use a non-working `review_project` step, and constrain Gemini to `"Calculator or Notepad"` on single-app launches.
4. **H-07 / H-08 / H-09 / H-10 (P1):** Coding-agent delegation (`delegate_coding_task` and `coding_task`) is completely non-functional on Windows 11 due to `find_codex()` failing on `WindowsApps`, invalid TOML key quoting (`":minimal"` / `":workspace_roots"`) breaking Codex MXC sandbox (hidden by `stderr=DEVNULL`), `git.exe`/`pytest` failures inside `.venv`/MXC, and stubbed Antigravity/OpenCode/review adapters.
5. **H-11 – H-20 (P2):** Blocking UI review dialogs stall the Gemini Live WebSocket receive loop (`core/live.py:418`), HUD `THINKING` state freezes on failed/offline text commands, Part 5 tools bypass `OPERATIONS`/`dispatch_tool` audit logging, concurrent reviews silently deny, Notepad `WM_PRINTCLIENT` fails blank on Win 11, and 187 mocked tests missed all critical Windows runtime defects.

---

## 4. Actual Architecture Assessment

```mermaid
flowchart TD
    USER["User Voice or Text Command"] --> HUD["PyQt6 WebEngine HUD / app.js (CMD: title IPC)"]
    HUD -->|"Exact match: open calculator/notepad, volume, search Google/YouTube"| DIRECT["UltronLive._run_typed_command (Bypasses Gemini)"]
    HUD -->|"Natural language"| GEMINI["Gemini Live Session (gemini-2.5-flash-native-audio-preview-12-2025)"]
    PROMPT["core/prompt.txt + desktop_context.py"] --> GEMINI
    TOOLS["19 Declared Tools: 15 Legacy OPERATIONS + 4 Part 5 Tools"] --> GEMINI
    GEMINI -->|"Single app launch -> open_app (Calculator/Notepad ONLY)"| DISPATCH["core/tool_dispatch.py -> Policy"]
    DISPATCH --> LEGACY_WIN["core/windows_actions.py (calc.exe / notepad.exe / wa.me / URLs)"]
    DISPATCH --> SQLITE["core/workspace.py (SQLite blobs ONLY — NO Documents/host FS)"]
    GEMINI -->|"Multi-step -> plan_desktop_workflow"| WF["WorkflowController (Bypasses tool_dispatch.py!)"]
    WF --> WF_ACT["BoundWorkflow: app_catalog (9/104 apps + broken EnumWindows), Wikipedia, Workspace, stub review_project"]
    GEMINI -->|"delegate_coding_task"| CODING["core/coding_tasks.py (Bypasses tool_dispatch.py!)"]
    CODING -->|"Modal QFileDialog + broken find_codex + broken MXC quoting"| CODEX["Codex CLI (Blocked before execution)"]
    GEMINI -->|"review_selected_window / create_notepad_note"| OBS["core/window_observation.py (Notepad Edit/RichEdit ONLY)"]
```

**Architectural Findings:**
- **Dual/Split Dispatch Path:** Phase 2 established a unified `OPERATIONS` -> `dispatch_tool` -> `Policy` -> `audit` contract (`core/tools.py`, `core/tool_dispatch.py`, `core/policy.py`). Part 5 bolted four new tools (`plan_desktop_workflow`, `delegate_coding_task`, `review_selected_window`, `create_notepad_note`) directly onto `UltronLive._execute_tool()` via `if/elif` branches, bypassing `OPERATIONS`, `dispatch_tool`, and uniform audit logging.
- **Shadowed & Stale Capability Surface:** Legacy `open_app`, `file_controller`, `file_processor`, and `read_draft` remain exposed with narrow Phase 1 descriptions and limits alongside Part 5's `plan_desktop_workflow`, causing Gemini to refuse requests or select the wrong tool.

---

## 5. Intended vs. Actual Functionality

| Intended Capability | Observed Reality | Maturity Level |
|---|---|---|
| Discover installed Windows apps & aliases | `discover_apps()` enumerates 104 `shell:AppsFolder` items, but is **not exposed to Gemini**; aliases cover only 3 apps; `_cli_apps()` finds 0 CLIs on default host. | **Level 2 / PARTIALLY_WORKING** |
| Open available & authorized apps (Brave, WhatsApp, ChatGPT, Antigravity IDE, etc.) | Direct `open_app` rejects everything except Calculator/Notepad (confirmed R4 deny in live log). `app_catalog` blocks Brave, WhatsApp, ChatGPT, File Explorer; `launch_app` crashes on Win 11 `EnumWindows` callback bug. | **Level 2 / INCORRECTLY_IMPLEMENTED** |
| Browse authorized directories & search Documents/projects | Zero tools exist. File operations are locked to isolated SQLite blobs with single-component names. | **Level 0 / NOT_IMPLEMENTED** |
| Open discovered projects in IDEs | Manual `QFileDialog` exists only inside coding/inspect flows; no tool opens a project folder in Antigravity IDE or VS Code. | **Level 0 / NOT_IMPLEMENTED** |
| Understand screen content & interact with app UIs | Only Notepad `Edit`/`RichEdit` text & `EM_SETSEL` selection work; Windows 11 Notepad frame capture returns blank; all other apps/dialogs unsupported. | **Level 3 / PARTIALLY_WORKING** |
| Select & delegate to Codex / Antigravity / OpenCode | Codex discovery (`WindowsApps` glob), MXC sandbox (`":minimal"` quoting), `git` capture, and `.venv` pytest all fail; Antigravity & OpenCode adapters hard-reject; `review_project` is a stub. | **Level 2 / INCORRECTLY_IMPLEMENTED** |
| Sequential & parallel workflows + cancellation | Scheduler (`Workflow.run`) genuinely runs independent steps concurrently and serializes shared roots; cancellation & SQLite checkpointing work for Wikipedia & Workspace reports. | **Level 4 / PARTIALLY_WORKING** |
| Security, privacy & user control | Strong DPAPI, NTFS ACLs, pairing/TLS, approval digests, emergency stop; over-restricts ordinary app launches as R4 denials. | **Level 4 / PARTIALLY_WORKING** |

---

## 6. Root Cause Summary

All seven user-reported failures and Part 5 runtime blockers collapse to **six structural root causes** (detailed in [HYDROGEN_ROOT_CAUSE_ANALYSIS.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_ROOT_CAUSE_ANALYSIS.md)):
1. **RC-1 — Legacy Tool & Prompt Retention:** Phase 1 `open_app` (`calculator`/`notepad` only) and `workspace.sqlite`-only file tools were left intact and prioritized in Gemini's tool list and `core/prompt.txt`.
2. **RC-2 — Missing Model-Facing Discovery & Filesystem Primitives:** Neither `app_catalog` discovery nor safe host filesystem/Known-Folder browsing was exposed as Gemini tools.
3. **RC-3 — Over-Narrow Static App Allowlist & Missing Win32 Return Value:** `app_catalog.py` restricted `("launch",)` to 9 hardcoded IDs out of 104, and `_window_pids()` omitted `return True` in `EnumWindows`.
4. **RC-4 — Untested Host-Path Assumptions in Coding Delegation:** `WindowsApps` ACLs block `Path.glob`, `-c` TOML quoting broke MXC sandbox (masked by `stderr=DEVNULL`), and `.venv` lacks `pytest`/MXC readability and `git.exe`.
5. **RC-5 — Stubbed Multi-Agent & Review Adapters:** Antigravity, OpenCode, and `review_project` were implemented as explicit refusal stubs rather than verified adapters.
6. **RC-6 — Mock-Heavy Verification Strategy:** Mocks replaced Win32 `EnumWindows`, `find_codex`, `_sandbox_command`, and live Gemini tool routing, allowing all 187 tests to pass while end-to-end desktop usage failed.

---

## 7. Security Assessment Summary

- **Preserved Strengths:** DPAPI credential encryption, standard-user NTFS ACL enforcement on `%LOCALAPPDATA%\ULTRON-Secure`, one-time QR/PIN pairing with CSRF proof and strict origin/host/CSP headers, per-device capability isolation, tool-free phone Gemini session, 45-second expiring single-use approvals bound by SHA-256 digests, and latching emergency stop.
- **Excessive Restrictions:** Ordinary installed desktop apps (`Brave`, `WhatsApp`, `ChatGPT`, `File Explorer`) are blocked at R4 (`Unsupported application.`) without an interactive approval path, and user-authorized `Documents` directory browsing does not exist.
- **Security/Integrity Gaps:** Part 5 tools bypass `Policy`/`dispatch_tool` audit correlation; `filename()` `ValueError` double-audits `deny` + `failed`; concurrent reviews silently return `False`; blocking UI dialogs freeze the Gemini WebSocket receive loop (preventing receipt of server-side tool cancellations). See [HYDROGEN_SECURITY_REVIEW.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_SECURITY_REVIEW.md).

---

## 8. Functional Testing Summary

Executed independently on Windows 11 (2026-12-09) without modifying production source code:
- **Existing Automated Suites:** `187 passed, 69 subtests passed` (`pytest` via `python-nuget`), `78%` overall / `90%` security branch coverage, `ruff check .` passed, `compileall` passed, `node --test tests/dashboard_client.test.cjs` (`7 passed`), `windows_workflow_smoke --public-article` passed, `scan_distribution --verify-package` passed (`140 paths`), `windows_hud_smoke` passed (`seed` & `restore`), `browser_smoke` (Edge) passed, `ULTRON_SETUP.py --check` passed.
- **Production `.venv` Check:** `pytest` and `ruff` are absent from `.venv`; `git.exe`, `codex.exe`, `opencode`, `agy` absent from default `PATH`.
- **Real Windows Diagnostic Probes:**
  - `app_catalog.discover_apps()`: 104 entries, only 9 launchable (`Brave`, `WhatsApp`, `ChatGPT`, `File Explorer` blocked).
  - `app_catalog.launch_app(Calculator)`: **FAILED** with `pywintypes.error: (2, 'EnumWindows', 'The system cannot find the file specified.')`.
  - `app_catalog._visible_window(Antigravity IDE)`: **FAILED** (`False` despite running process).
  - `repro_enumwindows_bug.py`: **CONFIRMED** `_window_pids` stops after 1 window without `return True`.
  - `window_observation` (real Win 11 Notepad): Text read & selection **PASSED**, frame capture **REFUSED (blank frame)**.
  - `coding_tasks.find_codex()`: **FAILED** without env override (`WindowsApps` `glob` returned 0).
  - `codex sandbox` probe: **CONFIRMED** MXC sandbox works (`ULTRON_SANDBOX_OK`, exit 0) once `":minimal"` quotes are removed, while `.venv` `pytest` (`rc=106: No pyvenv.cfg file`) and `%TEMP%\mingit` (`rc=3221225794`) fail inside MXC `:minimal`.
  - Full details in [HYDROGEN_WINDOWS_TEST_REPORT.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_WINDOWS_TEST_REPORT.md).

---

## 9. Regression & Testing Gap Analysis

Previous testing achieved 187 passes and 78% coverage primarily because:
1. Unit tests mocked Win32 `EnumWindows` with a list comprehension that ignored callback return values (`tests/test_app_catalog.py:148`).
2. `test_workflows.py` never exercised `BoundWorkflow`'s `open_app` or `coding_task` branches (`0%` coverage on `core/workflow_actions.py:159-184, 221`).
3. `test_coding_tasks.py` mocked `find_codex`, `preflight`, and `_sandbox_command` and ran under `python-nuget` instead of production `.venv`.
4. Zero tests verified which tools Gemini actually chooses for natural-language requests (`"Launch Brave"`, `"Search my Documents folder"`, `"Launch Antigravity IDE"`).

---

## 10. Updated Project Rating (Weighted)

| Category | Weight | Score / 10 | Weighted | Evidence Basis |
|---|---:|---:|---:|---|
| Actual user-facing functionality | 20% | 2.5 | 0.500 | Calculator/Notepad/allowlisted links/Wikipedia reports work; core app launch, Documents search, and coding delegation fail. |
| Runtime integration and tool calling | 15% | 3.5 | 0.525 | Live session & SDK schemas validate, but Part 5 disconnected from single-app launch, legacy `open_app` shadows it, no FS tools, receive loop blocks on dialogs. |
| Security and permission enforcement | 20% | 7.5 | 1.500 | Strong DPAPI, NTFS ACLs, dashboard pairing/TLS/CSP, one-use digests, emergency stop; over-restricts ordinary apps as R4 and splits Part 5 audit. |
| Application discovery and interaction | 10% | 3.0 | 0.300 | Discovers 104 apps, but allows only 9; `_window_pids` `EnumWindows` bug crashes real launch verification; no UI automation beyond Notepad text. |
| Screen intelligence | 5% | 3.0 | 0.150 | Notepad text/selection works; Win 11 frame capture blank; other apps/dialogs unsupported; camera stream `NotImplementedError`. |
| Coding-agent integration | 10% | 2.0 | 0.200 | Solid evidence design, but broken on Windows (`WindowsApps` glob, `":minimal"` quoting, missing `git`/`.venv` `pytest` in MXC); other agents/review stubbed. |
| Sequential and parallel workflows | 5% | 6.5 | 0.325 | Verified concurrent execution, resource locks, SQLite recovery, and cancellation on Wikipedia/report flows; coding/app steps fail in practice. |
| Reliability and error recovery | 5% | 5.5 | 0.275 | Bounded Live retries & worker settlement tracking work; HUD `THINKING` freezes on failed text send, `stderr=DEVNULL` hides CLI failures, silent review auto-deny. |
| Testing quality | 5% | 4.0 | 0.200 | Strong security/ASGI/JS regressions, but mocks masked `EnumWindows`, `WindowsApps` glob, MXC quoting, `.venv` gaps, and prompt-tool mismatches. |
| Architecture and maintainability | 5% | 6.5 | 0.325 | Clean Phase 2 modular boundaries & ADRs, ruff clean; Part 5 added split dispatch paths bypassing `OPERATIONS`/`dispatch_tool`. |
| **Total Weighted Rating** | **100%** | — | **4.30 / 10** | — |

---

## 11. Release Readiness Verdict

### Verdict: **FAIL**

Multiple release-blocking P1 defects prevent ULTRON from delivering its intended user-facing capabilities: dynamic app launching fails even for Calculator via `app_catalog` (and blocks Brave/WhatsApp/ChatGPT/Antigravity IDE), authorized Documents/project navigation does not exist, and Codex coding delegation fails in the production runtime before reaching the agent.

### Product Capability Classification
ULTRON currently qualifies as:
> **A limited voice assistant** (with disconnected, partially working local workflow and Notepad/SQLite-workspace prototypes) — **not** an integrated computer-use assistant or a verified autonomous multi-application agent.

---

## 12. Supporting Reports

- [HYDROGEN_BUG_REGISTER.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_BUG_REGISTER.md)
- [HYDROGEN_ROOT_CAUSE_ANALYSIS.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_ROOT_CAUSE_ANALYSIS.md)
- [HYDROGEN_RUNTIME_EXECUTION_TRACE.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_RUNTIME_EXECUTION_TRACE.md)
- [HYDROGEN_FEATURE_STATUS_MATRIX.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_FEATURE_STATUS_MATRIX.md)
- [HYDROGEN_WINDOWS_TEST_REPORT.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_WINDOWS_TEST_REPORT.md)
- [HYDROGEN_SECURITY_REVIEW.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_SECURITY_REVIEW.md)
- [CODEX_ASTRA_CORRECTION_HANDOVER.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/CODEX_ASTRA_CORRECTION_HANDOVER.md)
