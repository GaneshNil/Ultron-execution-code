# Codex Astra Correction Handover — ULTRON Runtime Remediation Plan

**Target Implementation Agent:** GPT-6.2 Astra  
**Prepared By:** Independent Engineering Audit Team (Gemini 4 Hydrogen)  
**Audit Date:** 2026-12-09  
**Reviewed Branch / Revision:** `codex/part-05-workflows` at `682ef3bc1ee30dfba530e900c24c0add579002d6` + uncommitted Part 5 working tree  
**Audit Verdict:** **FAIL** (Weighted Score: **4.30 / 10**)  

---

## 1. Current Implementation Condition

The Windows desktop installation (`Ultron.lnk` -> `.venv\Scripts\pythonw.exe -E -s START_ULTRON.pyw`) executes the current Part 5 working tree cleanly at startup, and **all 187 existing mocked/unit tests pass**. However, **10 P1 release-blocking defects** and **2 P2 release-blocking reliability/test defects** render ULTRON incapable of performing its core intended computer-use workflows in real user interactions:
- Gemini cannot discover installed apps or launch anything beyond `Calculator` and `Notepad` via `open_app`.
- Part 5's `app_catalog` is disconnected from standalone launch, blocks 95 of 104 discovered apps (including `Brave`, `WhatsApp`, `ChatGPT`, `File Explorer`), and crashes on real Windows 11 `launch_app` due to a missing `return True` in Win32 `EnumWindows`.
- Zero authorized filesystem navigation, Known Folder (`Documents`), project discovery, or IDE-opening tools exist.
- Codex coding delegation fails on `WindowsApps` `glob()`, invalid `":minimal"` TOML quoting in MXC sandbox (which actually works on this host once unquoted!), missing `git.exe` on default `PATH` / DLL error in MXC, and missing `pytest`/readability for `.venv` inside MXC.
- Multi-agent routing (`antigravity`, `opencode`) and `review_project` are non-functional stubs while `core/prompt.txt` advertises `review_project`.

Supporting reports:
- [HYDROGEN_MASTER_AUDIT_REPORT.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_MASTER_AUDIT_REPORT.md)
- [HYDROGEN_BUG_REGISTER.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_BUG_REGISTER.md)
- [HYDROGEN_ROOT_CAUSE_ANALYSIS.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_ROOT_CAUSE_ANALYSIS.md)
- [HYDROGEN_RUNTIME_EXECUTION_TRACE.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_RUNTIME_EXECUTION_TRACE.md)
- [HYDROGEN_FEATURE_STATUS_MATRIX.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_FEATURE_STATUS_MATRIX.md)
- [HYDROGEN_WINDOWS_TEST_REPORT.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_WINDOWS_TEST_REPORT.md)
- [HYDROGEN_SECURITY_REVIEW.md](file:///C:/Users/GANESH/Documents/Antigravity/Ultron-execution-code/docs/runtime_audit/HYDROGEN_SECURITY_REVIEW.md)

---

## 2. Confirmed Root Causes

1. **RC-1:** Phase 1 `open_app` (`calculator`/`notepad` only) and SQLite-only workspace file tools remain exposed to Gemini and enforced in `core/policy.py`, shadowing Part 5.
2. **RC-2:** `app_catalog` has no model-facing `discover_apps` or standalone `open_app` bridge, and **zero** host filesystem / Known Folder (`Documents`) / project-discovery tools exist.
3. **RC-3:** `core/app_catalog.py` hardcodes launch capability to 9 of 104 discovered apps (`_PACKAGES`=3, `_CLASSIC`=6) and omits `return True` in `_window_pids()`'s Win32 `EnumWindows` callback.
4. **RC-4:** `core/coding_tasks.py` fails in real Windows `.venv` execution (`WindowsApps` `glob()` permission failure, `":minimal"`/`":workspace_roots"` TOML quoting bug hidden by `stderr=DEVNULL`, missing `git.exe`, missing `pytest` + `.venv` unreadability in MXC).
5. **RC-5:** `Antigravity`, `OpenCode`, and `review_project` are unconditional rejection stubs despite `core/prompt.txt:16` telling Gemini to use `review_project`.
6. **RC-6:** Mocked unit tests (`EnumWindows`, `find_codex`, `_sandbox_command`, `GeminiLiveProvider`) and running tests via `python-nuget` instead of `.venv` hid every runtime defect.

---

## 3. Prioritized Bug Identifiers

- **P1 Release-Blocking:** `H-04` (`EnumWindows` callback), `H-03` (9-app static allowlist in `app_catalog`), `H-01` & `H-02` (legacy `open_app` & disconnected `app_catalog`), `H-05` (missing `Documents`/filesystem/project tools), `H-06` (prompt & tool description alignment), `H-07` (`find_codex` / `_cli_apps` `WindowsApps` discovery), `H-08` (Codex MXC `":minimal"` quoting + `stderr` diagnostics), `H-09` (Codex `capture()`/`regressions()` in `.venv` + MXC), `H-10` (multi-agent / `review_project` adapter).
- **P2 Release-Blocking:** `H-12` (blocking `_receive_desktop` on UI dialogs), `H-20` (non-mocked regression coverage).
- **P2 Non-Blocking / Reliability:** `H-14` (unified tool dispatch & audit correlation, `filename()` `ValueError` double-audit), `H-15` (R4 denial tier vs interactive approval & blank `"Action denied: "` message), `H-13` (HUD `THINKING` stuck on offline/failed text), `H-16` (concurrent review serialization & `select_coding_project` cleanup), `H-11` (Windows 11 screen intelligence beyond Notepad), `H-17` (`_create_test_note` error preservation & `_DIRECT_COMMANDS` unification), `H-18` (proactive silence tracking & `--wake-word` mute).
- **P3 Polish:** `H-19` (hide phone-only buttons / static radar counts on desktop HUD; clean up untracked `summary.txt`).

---

## 4. Affected Files and Modules

- **App Discovery, Launch & Tool Pipeline:** `core/app_catalog.py`, `core/tools.py`, `core/tool_declarations.py`, `core/tool_dispatch.py`, `core/policy.py`, `core/windows_actions.py`, `core/live.py`, `core/prompt.txt`, `core/desktop_context.py`
- **Filesystem & Project Navigation (New Module + Wiring):** new `core/filesystem.py` (or `core/host_files.py`), `core/workspace.py` (keep `Workspace` intact; add safe Known Folder boundary helper), `core/tools.py`, `core/policy.py`, `core/live.py`, `ui.py`
- **Coding Agents & Workflows:** `core/coding_tasks.py`, `core/coding_evidence.py`, `core/workflows.py`, `core/workflow_actions.py`, `core/workflow_controller.py`, `requirements.txt` / `requirements-win.lock` (only if `pytest` is explicitly added for self-contained verification, with owner sign-off; otherwise use verified external/project interpreter discovery)
- **Screen Intelligence & HUD:** `core/window_observation.py`, `ui.py`, `dashboard/static/app.html`, `dashboard/static/app.js`, `actions/proactive.py`
- **Tests:** `tests/test_app_catalog.py`, `tests/test_coding_tasks.py`, `tests/test_workflows.py`, `tests/test_policy.py`, `tests/test_phase3_live.py`, `tests/test_window_observation.py`, plus new Windows acceptance & capability tests.

---

## 5. Recommended Architecture Corrections

Do **not** rewrite ULTRON. Preserve the Phase 2 modular boundaries and apply targeted architectural fixes:
1. **Unify Tool Registry & Dispatch (`core/tools.py` + `core/tool_dispatch.py` + `core/live.py`):**
   - Route **all** Gemini tools (including `discover_apps`, dynamic `open_app`, filesystem/project tools, `plan_desktop_workflow`, `delegate_coding_task`, `review_selected_window`, `create_notepad_note`) through a single audited schema/policy/dispatch mechanism so every call emits correlated `requested`/`approved`/`denied`/`completed` audit logs.
   - Move `tool_batch` execution out of the inline `session.receive()` await in `_receive_desktop` into an async task tracked by `_desktop_session`'s `TaskGroup` so Gemini keeps receiving `go_away`, `interrupted`, and cancellations while dialogs are open (`H-12`).
2. **Dynamic, Identity-Checked App Catalog (`core/app_catalog.py` + `open_app`):**
   - Fix `_window_pids()` (`return True` in `inspect`).
   - Generalize packaged app launchability: any `shell:AppsFolder` entry with a valid `System.AppUserModel.PackageFullName` matching its `AppUserModel.ID` prefix (and not a blocked system host/uninstaller) becomes `capabilities=("launch",)` using `shell:AppsFolder\<AUMID>` — unlocking **WhatsApp**, **ChatGPT**, **Calculator**, **Notepad**, **Paint**, and newly installed Store/MSIX apps automatically!
   - Generalize classic desktop app launchability: any `shell:AppsFolder` entry whose `System.Link.TargetParsingPath` is an ordinary `.exe` inside `ProgramFiles`, `ProgramFiles(x86)`, `LOCALAPPDATA\Programs`, or vetted Windows directories (`SystemRoot\explorer.exe`, etc.), excluding dangerous script/shell hosts (`cmd.exe`, `powershell.exe`, `pwsh.exe`, `wscript.exe`, `cscript.exe`, `mshta.exe`, `regedit.exe`, `rundll32.exe`), becomes `capabilities=("launch",)` by invoking `[app.target]` **argument-free** via `subprocess.Popen` (ignoring any `System.Link.Arguments`). Add `File Explorer` (`explorer.exe`) explicitly via system executable check.
   - Expand alias/fuzzy normalization (e.g., `"brave browser"` -> `Brave`, `"vscode"`/`"vs code"` -> `Visual Studio Code`, `"antigravity"`/`"antigravity ide"` -> `Antigravity IDE`, `"explorer"` -> `File Explorer`, `"calc"` -> `Calculator`) and return structured candidate lists on ambiguity rather than opaque errors.
   - Policy tiering: R1 low-risk opt-in applies only to Calculator/Notepad (or user-configured low-risk list); all other verified installed apps trigger **R2 native `ui.review`** (showing exact app name, ID, and executable path) instead of R4 `Unsupported application.`!
   - Expose **`discover_apps(query="")`** (`R0`, read-only) to Gemini and replace the hardcoded `open_app` in `core/tools.py` / `core/policy.py` / `core/windows_actions.py` with the `app_catalog`-backed launcher.
3. **Authorized Scoped Host Filesystem & Project Navigation (`core/filesystem.py`):**
   - Resolve Windows Known Folders via `SHGetKnownFolderPath` (`FOLDERID_Documents`, `FOLDERID_Desktop`, `FOLDERID_Downloads`, plus user-configured/session-approved project roots).
   - Handle OneDrive-redirected `Documents` safely: verify the Known Folder root directly via Windows APIs, allow traversal strictly beneath approved roots while checking each subdirectory/file below the root for symlinks/junctions escaping the authorized root, and exclude `coding_evidence.private_component` secrets (`.env`, `.ssh`, `api_keys.json`, `*.pem`, `*.key`, etc.).
   - Expose bounded tools to Gemini:
     - `list_directory(location, subpath="")` (`R0`/`R1`, bounded items, returns names/types/modified metadata only — never raw file contents).
     - `search_files(query, location="documents", max_results=25)` (`R0`/`R1`, partial filename/folder search, detects `.git` roots & project manifests like `pyproject.toml`/`package.json`).
     - `open_path_or_project(path, application="")` (`R2`, native `ui.review` showing exact resolved path + chosen IDE/viewer such as `Antigravity IDE` or `Visual Studio Code` or `File Explorer`, launching with validated single path argument).
     - `read_authorized_file(path)` (`R3`, explicit `ui.review` preview + SHA-256 digest + credential scrubbing before sharing bounded UTF-8 text as `untrusted_document`).
4. **Prompt & Capability Alignment (`core/prompt.txt`, `core/desktop_context.py`):**
   - Remove `"Open Calculator or Notepad on Windows."` from `open_app`.
   - Instruct Gemini to call `discover_apps` before claiming an app is missing/unsupported, and to use `search_files` / `list_directory` before claiming it cannot browse `Documents`.
   - Remove or accurately reflect `review_project` capability status; instruct Gemini to clearly distinguish *not installed*, *approval required*, *permission denied*, and *unsupported interface*.
5. **Fix Codex Discovery, MXC Sandbox & Verification (`core/coding_tasks.py`, `core/app_catalog.py`):**
   - Discover `OpenAI.Codex` via Win32 package query (`GetPackagesByPackageFamily` / `shell:AppsFolder` `PackageFullName`) instead of `WindowsApps.glob()`. Share this with `app_catalog._cli_apps()`, and also detect `antigravity-ide.cmd` / `code.cmd` / `opencode` properly.
   - Fix `_cli_settings()` TOML dotted keys: `:minimal` and `:workspace_roots` **without literal double quotes** (`H-08`). Capture bounded/redacted `stderr` in `_run_cli` for local diagnostics.
   - Replace `shutil.which("git.exe")` inside MXC `:minimal` with pure-Python worktree inventory + `.gitignore` matching (or explicitly locate Git and test inside MXC), and resolve the `regressions()` interpreter gap (granting explicit read access to the test Python/venv in `:workspace_roots` or running a self-contained unittest/pytest runner with a verified interpreter; verify against `.venv`!).
   - Implement a verified **read-only `review_project` mode** (e.g., Codex read-only profile with `write` denied across workspace roots, or verified OpenCode/Antigravity headless CLI when available) so `review_project` works end-to-end when Codex/reviewer is present, and accurately reports missing tools when absent.
   - Allow coding tasks / workflows to accept a **validated discovered project path** (with full `ui.review` confirmation of exact path, objective, and agent) instead of forcing a manual `QFileDialog` every time.
6. **UI, Reliability & Screen Polish (`ui.py`, `core/window_observation.py`, `dashboard/static/app.js`):**
   - Fix HUD `THINKING` stuck state (`core/live.py:131-156`), serialize `ui.review` with an `asyncio.Lock` (`H-16`), add timeout + `future.done()` polling to `_select_coding_project` (`H-16`), fix `dispatch_tool:48` empty `Denied` message (`H-15`), preserve `ObservationError` in `_create_test_note` (`H-17`), update `_last_user_speech` on text commands (`H-18`), and add safe active-window identification (`GetForegroundWindow` metadata + UIA text inspection with `ui.review` consent) (`H-11`).

---

## 6. Suggested Implementation Sequence

1. **Step 1 — Unblock Windows App Discovery & Launch (`H-04` -> `H-03` -> `H-01`/`H-02`):** Fix `_window_pids` `return True`, generalize `app_catalog`, expose `discover_apps`, and replace hardcoded `open_app` in `tools.py`/`policy.py`/`windows_actions.py`.
2. **Step 2 — Add Authorized Host Filesystem & Project Tools (`H-05`):** Implement scoped Known Folder / `Documents` listing, searching, project detection, and IDE/file opening under `Policy`.
3. **Step 3 — Synchronize System Prompt & Tool Descriptions (`H-06`):** Update `core/prompt.txt`, `desktop_context.py`, and tool descriptions to match the live toolset.
4. **Step 4 — Repair Codex Discovery, MXC Quoting & Verification (`H-07` -> `H-08` -> `H-09` -> `H-10`):** Fix `find_codex()`, fix `_cli_settings()` `:minimal`/`:workspace_roots`, fix `capture()`/`regressions()` inside `.venv` & MXC, and implement verified read-only `review_project`.
5. **Step 5 — Runtime Stability, Screen & Audit Unification (`H-12` -> `H-14` -> `H-15` -> `H-13` -> `H-16` -> `H-11` -> `H-17`–`H-19`):** Unblock `_receive_desktop` during UI dialogs, unify audit logging, fix HUD state resets and UIA/active-window support.
6. **Step 6 — Real-Windows & Regression Verification (`H-20`):** Run real `.venv` tests, real Win 11 launch tests, synthetic `Documents` tests, and live Gemini interaction validation.

---

## 7. Required Security Precautions

- Preserve all DPAPI, NTFS ACL, dashboard pairing/TLS/CSP, one-use approval, SHA-256 digest, and emergency stop guarantees.
- Never allow `.lnk` shortcut `Arguments` execution, `shell=True`, `cmd.exe`/`powershell.exe` launching via `open_app`, or arbitrary host path writes.
- Keep `private_component` secrets blocked in filesystem search/read tools and in Codex sandbox rules.
- Never auto-approve R2/R3 operations (file reads into Gemini, project launches, coding delegation, external links/messages).

---

## 8. Existing Functionality That Must Be Preserved

- Exact typed `_DIRECT_COMMANDS` / `_DIRECT_SEARCH` shortcuts.
- `Workspace` SQLite private files, promote, trash/restore, and export workflows.
- Dashboard QR/PIN pairing, LAN TLS certificate generation/rotation, device revocation, local browser reminders, and phone tool isolation.
- `Workflow.run` parallel scheduling, pairwise overlap locks, SQLite crash recovery, pause/resume/cancel, and emergency stop.
- Notepad `create_notepad_note` atomic save and `review_selected_window` read-back.

---

## 9. Required Regression Tests

1. Real Win32 `EnumWindows` test with multiple hidden/visible windows verifying `_window_pids` visits all visible windows and handles `GetLastError() != 0`.
2. Dynamic `app_catalog` tests for packaged (`WhatsApp`, `ChatGPT`) and classic (`Brave`, `File Explorer`) apps plus rejection of `cmd.exe`/`powershell.exe`/shortcut args.
3. Scoped filesystem tests covering `Documents`, OneDrive-style reparse handling, ambiguous project matches, secret filtering, and `../` escape denial.
4. Prompt/tool-contract test verifying every tool named in `core/prompt.txt` exists in `UltronLive` desktop declarations and `open_app` does not advertise `"Calculator or Notepad"` only.
5. Real Windows `find_codex()` test + real non-LLM `CodexWorker.check_sandbox()`, `capture()`, and `regressions()` test running from `.venv\Scripts\python.exe`.
6. Concurrency test proving `_receive_desktop` still processes `go_away`/interruptions while a `ui.review` dialog is awaiting user input.
7. HUD state reset test when `_on_text_command` or `_send_bound_text` fails.

---

## 10. Actual Windows Acceptance Scenarios

Astra must verify all of the following **using the real `START_ULTRON.bat` / `.venv` entry point** on Windows 11:
1. Voice/text `"Launch Brave"`, `"Launch WhatsApp"`, `"Launch Antigravity IDE"`, `"Launch ChatGPT"`, `"Launch Calculator"`, `"Launch File Explorer"` -> discovery, R2 review prompt (or R1 opt-in for Calc/Notepad), real window opened & verified.
2. `"Find my project files in Documents"` and `"Search Documents for <synthetic_file>"` -> lists/finds files & Git repos safely without manual `QFileDialog`, handles multiple matches, opens chosen project in `Antigravity IDE` or `VS Code` after review.
3. `"Open Notepad, type synthetic text, and verify"` / `"Explain the active window"` -> succeeds cleanly.
4. `"Use Codex to fix a failing test in a disposable repo and verify with independent review"` -> discovers `OpenAI.Codex`, passes MXC sandbox, edits disposable repo, runs real tests, completes independent read-only review.
5. `"Research Wikipedia topic X and make notes + slides"` + parallel 2-repo workflow + emergency stop mid-flight -> passes end-to-end.
6. Security negatives: unauthorized `C:\Windows\System32` / `.env` read denied; forged app ID denied; cancel review returns clear denial without leaving HUD stuck in `THINKING`.

---

## 11. Expected Corrected Behavior

- When an installed app is requested, ULTRON discovers it, evaluates risk (`R1` opt-in for basic utilities; `R2` approval prompt for ordinary desktop apps), launches it cleanly without `EnumWindows` crashes, and verifies its window.
- When an app is truly missing (e.g., Chrome if uninstalled), ULTRON checks `discover_apps()` first and truthfully states it is not installed on this PC.
- When Documents/projects are requested, ULTRON lists/searches within authorized folders, filters sensitive files, asks confirmation when opening/sharing, and can launch the project in an appropriate IDE.

---

## 12. Acceptance Criteria

- Zero P0 and zero P1 defects open.
- All 6 Windows acceptance scenarios above pass via the live `UltronLive` pipeline under `.venv`.
- All existing 187+ tests, new regression tests, `ruff check .`, `compileall`, `node --test`, `browser_smoke`, `windows_hud_smoke`, `scan_distribution`, and security coverage (`>=82%`) pass.

---

## 13. Remaining Uncertainties

- Whether `OpenCode` is intended to be installed by the user on this PC (currently absent) or whether independent `review_project` should primarily use Codex read-only mode when OpenCode/Antigravity headless CLI (`agy`) are absent.
- Whether `python-genai` `LIVE_MODEL` (`gemini-2.5-flash-native-audio-preview-12-2025`, shutting down March 31, 2027) should be migrated during this remediation or kept separate.
- Behavior of OneDrive Known Folder Move reparse points on user machines where `Documents` is OneDrive-synced (this machine's `Documents` had `reparse=False`).

---

## 14. Required User Approvals

- Owner confirmation before adding `pytest` (or test-runner dependencies) to production `requirements.txt` / `requirements-win.lock` if `.venv`-based regression execution is chosen for `CodexWorker.regressions()`.
- User consent during live Windows acceptance trials involving the user's Gemini API key, desktop apps (`WhatsApp`, `ChatGPT`, `Brave`), and local `Documents` folder access.

---

## 15. Release-Blocking Issues

All ten **P1** defects (`H-01` through `H-10`) plus **P2** defects `H-12` (blocking Gemini receive loop on UI dialogs) and `H-20` (testing strategy blind spots) are **RELEASE-BLOCKING**. ULTRON must remain `FAIL` / unreleased until all 12 release-blocking defects are resolved and verified on real Windows 11.
