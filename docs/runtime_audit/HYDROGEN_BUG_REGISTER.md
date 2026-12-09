# ULTRON Runtime Audit — Bug Register

**Reviewed Branch / Revision:** `codex/part-05-workflows` at `682ef3bc1ee30dfba530e900c24c0add579002d6` + uncommitted Part 5 working tree  
**Audit Date:** 2026-12-09  

---

## Summary by Priority

| Priority | Count | Release-Blocking | Bug IDs |
|---|---:|---:|---|
| P0 (Critical security/integrity) | 0 | 0 | None confirmed (existing security boundaries hold; audit/concurrency gaps classified as P2). |
| P1 (Major runtime & functional blockers) | 10 | 10 | `H-01`, `H-02`, `H-03`, `H-04`, `H-05`, `H-06`, `H-07`, `H-08`, `H-09`, `H-10` |
| P2 (Reliability & integration defects) | 9 | 2 (`H-12`, `H-20`) | `H-11`, `H-12`, `H-13`, `H-14`, `H-15`, `H-16`, `H-17`, `H-18`, `H-20` |
| P3 (UI/UX & optimization) | 1 | 0 | `H-19` |

---

## Detailed Defect Entries

### H-01 — Legacy hardcoded `open_app` (`calculator`/`notepad` only) shadows dynamic app launching
- **Severity / Priority / Confidence:** Critical / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Application launching from natural language (`Launch Brave`, `Launch WhatsApp`, `Launch Antigravity IDE`, `Launch ChatGPT`).
- **Affected Files & Lines:** `core/tools.py:99`, `core/policy.py:54-55`, `core/windows_actions.py:40`, `core/live.py:481`
- **Original User Commands:** `"Launch WhatsApp."`, `"Launch Antigravity IDE."`, `"Launch ChatGPT."`, `"Launch Brave."`
- **Reproduction Steps:** Start ULTRON -> send `"Launch WhatsApp"` or dispatch `open_app(app_name="whatsapp")` / `open_app(app_name="brave")` via `UltronLive._execute_tool`.
- **Expected Behavior:** ULTRON resolves the requested installed application via `app_catalog` and launches it after appropriate risk evaluation / user consent.
- **Actual Behavior:** Gemini sees `open_app` described as `"Open Calculator or Notepad on Windows."` and refuses (`"I can only open Notepad or Calculator"` / `"not supported"`), or calls `open_app(app_name="WhatsApp")` which fails `validate()` at `core/policy.py:54` with `Denied("Unsupported application.")`, yielding `"Access to WhatsApp is denied."`
- **Runtime Execution Trace & Evidence:** Live `%LOCALAPPDATA%\ULTRON-Secure\audit.log` entry: `2026-12-09T16:27:26.503462+00:00 id=d8CDSGpZPNlx0UglqqmTndT6 source=model operation=open_app risk=R4 event=deny`. Reproduced in `windows_audit_results.json` Group A (`open_app_tool=denied:Action denied: Unsupported application.`).
- **Actual Root Cause:** Phase 1 static `open_app` allowlist (`("calculator", "notepad")`) in `core/tools.py`, `core/policy.py`, and `core/windows_actions.py` was never replaced or routed through `core/app_catalog.py`.
- **Why Previous Testing Failed:** `tests/test_policy.py:69` explicitly asserted `open_app("arbitrary")` is denied; no test checked launching real installed apps (`Brave`, `WhatsApp`, `Antigravity IDE`, `ChatGPT`) through `open_app` or Gemini's tool catalog.
- **Recommended Fix:** Replace Phase 1 `open_app` implementation with a capability-checked `app_catalog` launch adapter (and add a dedicated `discover_apps` tool) under `Policy` authority, supporting explicit user review for newly discovered apps.
- **Security Implications:** Must validate application identity (`PackageFullName`, ordinary executable path, no arbitrary shortcut arguments or shell execution) and preserve user approval for non-low-risk apps.
- **Required Tests:** Unit tests for `Policy.prepare`/`execute` with catalog targets; integration test with mocked Gemini calling `discover_apps` + `open_app`; Windows acceptance launch test for `Calculator`, `Notepad`, `Brave`, `Antigravity IDE`, `WhatsApp`, `ChatGPT`.

---

### H-02 — Part 5 `app_catalog` is disconnected from standalone Gemini tool calls
- **Severity / Priority / Confidence:** High / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** App discovery, capability introspection, and single-app launching via `app_catalog`.
- **Affected Files & Lines:** `core/live.py:481-486`, `core/prompt.txt:9-11`, `core/workflow_actions.py:172-184`, `core/app_catalog.py:141-181`
- **Original User Commands:** `"Launch Antigravity IDE."`, `"What other functionalities you lack?"`
- **Reproduction Steps:** Inspect `tools` passed to `GeminiLiveProvider.desktop()` in `core/live.py:481-486` and invoke `Antigravity IDE` via single-app prompt.
- **Expected Behavior:** Gemini has a read-only app discovery/search tool (`discover_apps`) and a single-app `launch_app`/`open_app` tool backed by `app_catalog`.
- **Actual Behavior:** `app_catalog.discover_apps()` is **only** called inside `BoundWorkflow.prepare()` (`core/workflow_actions.py:174`), which `core/prompt.txt:9` restricts to `"multi-step or multi-app Windows work"`. Even though `Antigravity IDE` has `capabilities=("launch",)` in `app_catalog`, Gemini cannot discover or launch it as a single-app request.
- **Evidence:** `windows_audit_results.json` lists all 19 declared tools: zero discovery tools exist; `Antigravity IDE` resolves in `app_catalog` (`Google.AntigravityIDE`) yet fails `open_app_tool` with `Unsupported application.`.
- **Actual Root Cause:** Part 5 wired `app_catalog` solely into `BoundWorkflow` (`core/workflow_actions.py`) instead of exposing app discovery/launch through `UltronLive` / `OPERATIONS`.
- **Why Previous Testing Failed:** `tests/test_app_catalog.py` tested Python functions directly (`cat.discover_apps()`, `cat.resolve_app()`); `tests/test_workflows.py` did not even test the `open_app` workflow branch.
- **Recommended Fix:** Expose a read-only `discover_apps` (R0) tool and unify single-app `open_app` and workflow `open_app` onto `app_catalog`.
- **Required Tests:** Tool declaration test verifying `discover_apps` in `UltronLive._desktop_session`; end-to-end single-app launch test for `Antigravity IDE` and `VS Code`.

---

### H-03 — `core/app_catalog.py` hardcodes launch capability to 9 of 104 discovered Windows apps
- **Severity / Priority / Confidence:** High / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Dynamic Windows application launching and routing (`Brave`, `WhatsApp`, `ChatGPT`, `File Explorer`, `Chrome`, etc.).
- **Affected Files & Lines:** `core/app_catalog.py:30-45, 69-94, 155-181, 238-246`, `core/policy.py:120-125`
- **Original User Commands:** `"Launch Brave."`, `"Launch WhatsApp."`, `"Launch ChatGPT."`
- **Reproduction Steps:** Run `discover_apps()` and `resolve_app(apps, name, capability="launch")` on Windows 11 for `"Brave"`, `"WhatsApp"`, `"ChatGPT"`, `"File Explorer"`.
- **Expected Behavior:** Installed Windows Store/MSIX packages and verified Start Menu/installed executables under trusted roots (`ProgramFiles`, `ProgramFiles(x86)`, `LOCALAPPDATA\Programs`, `SystemRoot`) are launchable dynamically without per-app code edits.
- **Actual Behavior:** 95 of 104 discovered apps receive `interface="inventory", capabilities=()`, raising `ValueError("This installed application has no verified adapter for the requested operation.")`.
- **Evidence:** Live `shell:AppsFolder` inspection (`windows_audit_results.json`): `Brave` (`Target='C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe'`), `WhatsApp` (`Pkg='5319275A.WhatsAppDesktop_2.2647.101.0_x64__cv1g1gvanyjgm'`), `ChatGPT` (`Pkg='OpenAI.Codex_26.1201.5006.0_x64__2p2nqsd0c76g0'`), and `File Explorer` (`Microsoft.Windows.Explorer`) are all discovered with valid identities yet blocked by `_PACKAGES` (3 items) and `_CLASSIC` (6 items).
- **Actual Root Cause:** Defensive allowlisting hardcoded `_PACKAGES` and `_CLASSIC` rather than validating package families / trusted installation directories + absence of unsafe shortcut arguments dynamically.
- **Why Previous Testing Failed:** `test_app_catalog.py` only tested `Calculator`, `Antigravity`, `VS Code`, and a synthetic `cmd.exe` negative case.
- **Recommended Fix:** Generalize packaged app validation (any valid `PackageFullName` matching `AppUserModel.ID` prefix, excluding shell/admin utilities unless approved) and classic app validation (ordinary `.exe` inside `ProgramFiles`/`ProgramFiles(x86)`/`LOCALAPPDATA\Programs` with **empty or safe reviewed `System.Link.Arguments`** or launching the `.exe` directly without untrusted shortcut args), plus fuzzy/alias matching returning candidates on ambiguity.
- **Security Implications:** Never execute shortcut `System.Link.Arguments` blindly; always launch the verified `.exe` directly without shortcut arguments (except explicitly vetted/benign flags if needed) or activate packaged AUMIDs via `shell:AppsFolder\<AUMID>`. Reject `cmd.exe`, `powershell.exe`, `wscript.exe`, etc. from unreviewed app launch.
- **Required Tests:** Regression tests for dynamic packaged apps (`WhatsApp`, `ChatGPT`), dynamic classic apps (`Brave`), and rejection of shell interpreters (`cmd.exe`, `powershell.exe`) and `.lnk` arbitrary arguments.

---

### H-04 — `core/app_catalog.py::_window_pids()` omits `return True` in Win32 `EnumWindows` callback, breaking launch verification and crashing on Windows 11
- **Severity / Priority / Confidence:** High / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Detecting already-running apps and verifying launched app windows (`_visible_window`, `launch_app`).
- **Affected Files & Lines:** `core/app_catalog.py:184-198, 208-235, 254-268`
- **Reproduction Steps:** Call `app_catalog.launch_app(calc_app, lambda: None)` or `app_catalog._visible_window(antigravity_app)` on Windows 11 after `discover_apps()`.
- **Expected Behavior:** `EnumWindows` and `EnumChildWindows` visit all top-level and child windows and return all visible uncloaked PIDs.
- **Actual Behavior:** `inspect(hwnd, child)` returns `None` (no `return True` anywhere!). In Win32 `WNDENUMPROC`, returning `None`/`FALSE` stops enumeration on the **very first window** and causes `pywin32` to raise `pywintypes.error: (2, 'EnumWindows', 'The system cannot find the file specified.')` whenever `GetLastError()` is non-zero (left as `2` by `discover_apps()`).
- **Evidence:** Live Windows test (`windows_audit_results.json` Group A): `real_calculator_launch` crashed with `(2, 'EnumWindows', 'The system cannot find the file specified.')`; `antigravity_visible_window_check` returned `False` while Antigravity IDE was running; `repro_enumwindows_bug.py` confirmed `_window_pids` returned only 1 PID while a callback returning `True` enumerated all 4 windows.
- **Actual Root Cause:** Python omission of `return True` in `inspect()` (`core/app_catalog.py:189, 196`).
- **Why Previous Testing Failed:** `tests/test_app_catalog.py:148` mocked `gui.EnumWindows` with `[cb(hwnd, child) for hwnd in (1, 2, 3, 4)]`, ignoring callback return values and never running `_window_pids` against real `win32gui.EnumWindows`.
- **Recommended Fix:** Add `return True` in all exit paths of `inspect(hwnd, child)` (including after `if` early return and at function end), and clear/handle `ctypes.windll.kernel32.SetLastError(0)` or `EnumWindows` edge cases safely. Also check `QueryFullProcessImageNameW` for Electron/multi-process launchers if child processes spawn under another path.
- **Required Tests:** Real Windows integration test in `test_app_catalog.py` using hidden-from-view Win32 windows (`CreateWindowEx`) verifying `_window_pids` visits multiple windows even when invisible/cloaked windows are present.

---

### H-05 — Zero authorized filesystem, Windows Known Folder (`Documents`), directory listing, or project discovery tools exist
- **Severity / Priority / Confidence:** Critical / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Opening/finding project files in `Documents`, browsing authorized folders, searching files by partial name, discovering Git repositories, opening projects in IDEs.
- **Affected Files & Lines:** `core/tools.py:109-115`, `core/workspace.py:16-27, 73-80, 157-191`, `core/live.py:285, 481-485`, `core/workflow_actions.py:147-154`, `ui.py:517-536`
- **Original User Commands:** `"Can you open my project files in document folder?"`, `"Documents files from folders search where it present."`
- **Reproduction Steps:** Ask ULTRON to search `Documents` or inspect `declared_tools` in `UltronLive._desktop_session` or invoke `file_processor({"name": "Documents/project"})`.
- **Expected Behavior:** ULTRON resolves authorized Windows Known Folders (including `Documents` and OneDrive-redirected `Documents`), lists directory entries within approved boundaries, searches files/projects/Git repos, handles ambiguity cleanly, and opens authorized projects in an appropriate IDE after approval.
- **Actual Behavior:** Gemini has **0** host filesystem tools (`declared_tools` only exposes `workspace.sqlite` single-filename tools). Calling `file_processor`/`read_draft`/`file_controller` with path separators fails `filename()` (`Use a short ordinary filename without directories.`). Project folders can only be selected manually via a modal `QFileDialog` (`select_coding_project`).
- **Evidence:** `windows_audit_results.json` Group B: `filesystem_navigation_tools_present` matched 0 FS tools; all legacy workspace tools denied paths with `Documents/...` or `../`. Host `C:\Users\GANESH\Documents` contains `Antigravity/`, `VS Code/`, `Docs_from_ubuntu/`, etc., none reachable by ULTRON.
- **Actual Root Cause:** Phase 1 quarantined `actions/file_controller.py` and `actions/file_processor.py` into a logical SQLite `Workspace` for security; Parts 2–5 never built a safe, capability-scoped host filesystem / Known Folder navigation adapter. Additionally, `ordinary_path()` (`core/workspace.py:23`) rejects all `FILE_ATTRIBUTE_REPARSE_POINT` ancestors, which would break OneDrive-redirected `Documents` folders if reused naively without an explicit OneDrive-safe directory boundary.
- **Why Previous Testing Failed:** `test_policy.py` and `test_integration.py` only tested single-component names in `Workspace` and expected errors on `../` and `a/b`.
- **Recommended Fix:** Implement a scoped host filesystem adapter (`core/filesystem.py` or similar) using Windows Known Folders (`SHGetKnownFolderPath` for `FOLDERID_Documents`, `FOLDERID_Desktop`, `FOLDERID_Downloads`, plus explicitly user-authorized project roots), enforcing path normalization, symlink/junction escape checks (allowing known cloud-sync directory roots while refusing unexpected symlinks/reparse targets escaping authorized roots), exclusion of secret files (reusing `coding_evidence.private_component`), bounded traversal depth/item counts, and explicit tools (`list_directory`, `search_files`, `find_projects`, `open_in_ide` / `open_path`).
- **Security Implications:** Keep sensitive file patterns (`.env`, `.ssh`, `api_keys.json`, private keys) and system/credential folders denied; require user approval before reading file contents into Gemini or opening external directories/projects.
- **Required Tests:** Unit + Windows tests with synthetic `Documents` trees (including nested Git repos, ambiguous matches, OneDrive/reparse boundary tests, and traversal/secret-file rejection).

---

### H-06 — System prompt (`core/prompt.txt`) and tool descriptions cause false refusals and advertise unavailable `review_project`
- **Severity / Priority / Confidence:** High / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Capability awareness, natural-language routing, accurate refusal explanations.
- **Affected Files & Lines:** `core/prompt.txt:1-16`, `core/desktop_context.py:13-58`, `core/tools.py:99, 106, 112-115`, `core/workflows.py:22-30`
- **Original User Commands:** `"What other functionalities you lack?"`, `"Launch Brave."`, `"Launch Antigravity IDE."`
- **Expected Behavior:** System instructions and tool schemas accurately reflect live capabilities, instruct Gemini to query discovery tools before refusing, and guide single-app vs multi-step routing cleanly without advertising broken stubs.
- **Actual Behavior:**
  1. `open_app` description says `"Open Calculator or Notepad on Windows."` -> Gemini literally quotes `"I can only open Notepad or Calculator."`
  2. `core/prompt.txt:9` restricts `plan_desktop_workflow` to `"multi-step or multi-app Windows work"` -> Gemini doesn't use it for single-app launches (`Antigravity IDE`).
  3. `core/prompt.txt:16` instructs `"For an independent code review, use review_project"` even though `review_project` is NOT a standalone tool and ALWAYS blocks inside `plan_desktop_workflow`.
  4. No dynamic capability summary (installed/launchable apps, authorized directories, available coding agents) is provided to Gemini.
- **Actual Root Cause:** Stale Phase 1 tool metadata in `core/tools.py` merged crudely with Part 5 instructions in `core/prompt.txt`.
- **Why Previous Testing Failed:** Zero prompt/tool-selection tests existed with realistic user utterances.
- **Recommended Fix:** Synchronize `core/prompt.txt` and `OPERATIONS` descriptions with repaired tools, remove or properly mark unavailable stubs (`review_project`), instruct Gemini to distinguish *not installed*, *not authorized*, *approval required*, and *unsupported interface*, and inject a bounded capability manifest (or expose `discover_apps` / `list_capabilities`).
- **Required Tests:** Prompt/tool-selection regression suite verifying tool declarations match `prompt.txt` symbols and testing simulated LLM tool-call behavior.

---

### H-07 — `find_codex()` fails to discover installed Windows Store `OpenAI.Codex` package (`codex.exe`), and `app_catalog._cli_apps()` misses all host CLIs
- **Severity / Priority / Confidence:** High / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Coding-agent discovery and Codex delegation.
- **Affected Files & Lines:** `core/coding_tasks.py:378-399`, `core/app_catalog.py:125-138`
- **Reproduction Steps:** Run `asyncio.run(coding_tasks.find_codex())` and `app_catalog.discover_apps()` under standard user Windows 11 without setting `ULTRON_CODEX_EXE`.
- **Expected Behavior:** Discovers `C:\Program Files\WindowsApps\OpenAI.Codex_26.1201.5006.0_x64__2p2nqsd0c76g0\app\resources\codex.exe` automatically.
- **Actual Behavior:** `find_codex()` raises `CodingTaskError: Codex CLI was not found. Set ULTRON_CODEX_EXE to the full path of your installed codex.exe.`, and `_cli_apps()` returns `[]`.
- **Evidence:** `packages.glob("OpenAI.Codex_*__*/app/resources/codex.exe")` returned `[]` (`glob count: 0`), while `Get-AppxPackage -Name "OpenAI.Codex"` returned `InstallLocation` where `Test-Path (Join-Path $loc "app\resources\codex.exe")` is `True`!
- **Actual Root Cause:** Standard users lack `FILE_LIST_DIRECTORY` permission on `C:\Program Files\WindowsApps`, so `Path.glob()` silently yields empty results, whereas `shell:AppsFolder` (`System.AppUserModel.PackageFullName`: `OpenAI.Codex_26.1201.5006.0_x64__2p2nqsd0c76g0`) or `GetPackagePathByFullName` / `GetPackagesByPackageFamily` resolves the exact package directory directly without listing `WindowsApps`. Also `_cli_apps()` only checks `os.get_exec_path()` for `.exe`, ignoring `WindowsApps` packages and `.cmd` launchers (`antigravity-ide.cmd`, `code.cmd`).
- **Why Previous Testing Failed:** `test_coding_tasks.py` never ran `find_codex()` against real Windows, and Part 5 manual checks likely set `ULTRON_CODEX_EXE` or tested via PowerShell.
- **Recommended Fix:** Resolve `OpenAI.Codex` package install path via Win32 `GetPackagesByPackageFamily` / `GetPackagePathByFullName` (`kernel32.dll`) or `shell:AppsFolder` `PackageFullName` -> `ProgramFiles\WindowsApps\<PackageFullName>\app\resources\codex.exe` (shared between `find_codex()` and `app_catalog._cli_apps()`).
- **Required Tests:** Real Windows integration test verifying `find_codex()` finds `OpenAI.Codex` when installed without `ULTRON_CODEX_EXE`.

---

### H-08 — Codex Windows MXC sandbox fails due to invalid `-c` TOML key quoting (`":minimal"` / `":workspace_roots"`), masked by `stderr=DEVNULL`
- **Severity / Priority / Confidence:** High / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Codex coding-task execution (`check_sandbox`, `work`, `capture`, `regressions`).
- **Affected Files & Lines:** `core/coding_tasks.py:154-155, 186, 311-323`
- **Reproduction Steps:** Set `ULTRON_CODEX_EXE` to installed `codex.exe` and run `CodexWorker.check_sandbox()`.
- **Expected Behavior:** Codex MXC sandbox passes preflight (`ULTRON_SANDBOX_OK`, exit 0).
- **Actual Behavior:** Exits `1` with empty stdout (`CodingTaskError: The Windows Codex sandbox could not start.`). Capturing `stderr` reveals:
  `Error: filesystem path ":minimal" must be absolute, use ~/..., or start with :`
- **Evidence:** `probe_codex_sandbox.py` tested removing literal double quotes (`permissions.ultron-project.filesystem.:minimal="read"` and `:workspace_roots={ ... }`) against `codex-cli 0.174.0-alpha.17` on this host: **`echo` returned `rc=0, stdout=b'ULTRON_SANDBOX_OK\r\n'`!**
- **Actual Root Cause:** `codex -c` dotted-key syntax treats quoted path segment `":minimal"` literally with quotes inside the key name, and `_run_cli` passed `stderr=asyncio.subprocess.DEVNULL` (`core/coding_tasks.py:186`), hiding the configuration syntax error and causing `PART_05_HANDOVER.md` to misreport the host MXC sandbox as broken.
- **Why Previous Testing Failed:** `test_coding_tasks.py` mocked `_run_cli` in `test_sandbox_failure_never_sends_task_text` and `test_codex_receives_followup_in_same_session_after_review`, and Astra never printed `stderr` when running the host check.
- **Recommended Fix:** Change `":minimal"` -> `:minimal` and `":workspace_roots"` -> `:workspace_roots` in `_cli_settings()`, and capture bounded/redacted `stderr` in `_run_cli` for local diagnostics (never forwarding raw file secrets to Gemini).
- **Required Tests:** Live Windows non-LLM `CodexWorker.check_sandbox()` acceptance test against installed `codex.exe`.

---

### H-09 — Codex `capture()` and `regressions()` fail in production `.venv` and Windows MXC `:minimal` sandbox
- **Severity / Priority / Confidence:** High / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Independent worktree snapshot & regression test verification in `CodexWorker`.
- **Affected Files & Lines:** `core/coding_tasks.py:325-363`, `requirements.txt`, `requirements-win.lock`
- **Reproduction Steps:** Run `CodexWorker.capture()` and `CodexWorker.regressions()` from production `.venv` or inside MXC sandbox with fixed `:minimal`/`:workspace_roots` flags (`probe_codex_sandbox.py`).
- **Expected Behavior:** Worktree file list via `git ls-files` and `pytest` verification execute cleanly and return `ChangeEvidence` and `RegressionResult`.
- **Actual Behavior:**
  1. `shutil.which("git.exe")` returns `None` in default user `PATH` (`START_ULTRON.bat` / `Ultron.lnk`), raising `CodingTaskError: Worktree verification requires an installed Git executable outside the project.`
  2. When portable `mingit` in `%TEMP%` is on `PATH`, `git ls-files` inside MXC `:minimal` fails with `rc=3221225794` (`0xC0000142` DLL initialization failure).
  3. Production `.venv` (`requirements-win.lock`) does **not** contain `pytest` (`No module named pytest`).
  4. Running `.venv\Scripts\python.exe` inside MXC `:minimal` fails with `rc=106, stderr=b'No pyvenv.cfg file\r\n'` because `.venv` is not readable under `:minimal`.
- **Actual Root Cause:** `capture()` and `regressions()` assume `git.exe` is on system `PATH` and `sys.executable` has `pytest` and is readable inside `:minimal` MXC sandbox.
- **Why Previous Testing Failed:** Tests ran under `python-nuget` (not `.venv`) with `mingit` prepended to `PATH` and mocked `worker._sandbox_command` in `test_fixed_verifier_measures_the_same_disposable_test_before_and_after`.
- **Recommended Fix:** (a) Perform read-only worktree inventory/hashing in pure Python or grant explicit read-only access to the vetted Git binary directory if `git` is installed (plus discover Git in standard install locations), (b) explicitly locate/grant read access to the test Python interpreter + venv/site-packages in `:workspace_roots` / sandbox config (or add `pytest` to `requirements.txt`/lock or run project's own venv test runner safely inside MXC), and (c) test with `.venv\Scripts\python.exe`.
- **Required Tests:** End-to-end `CodexWorker.capture()` + `CodexWorker.regressions()` test invoked from `.venv\Scripts\python.exe` against a disposable Git repo inside the real MXC sandbox.

---

### H-10 — Multi-agent coding selection (`Antigravity`, `OpenCode`) and `review_project` are hardcoded rejection stubs
- **Severity / Priority / Confidence:** High / **P1** / Confirmed
- **Status:** Release-Blocking (`YES`)
- **Affected Functionality:** Intelligent selection between Codex, Antigravity, OpenCode; independent read-only code review workflows.
- **Affected Files & Lines:** `core/coding_tasks.py:401-424`, `core/workflow_actions.py:169-171`, `core/workflows.py:12, 24-25`
- **Reproduction Steps:** Call `select_coding_worker(proj, "antigravity")` or `select_coding_worker(proj, "opencode")`, or run `plan_desktop_workflow` containing a `review_project` step.
- **Expected Behavior:** Capable installed coding agents are selected based on availability, auth, and capability; unsupported/missing agents report exact gap accurately and `core/prompt.txt` does not instruct Gemini to use an always-failing `review_project` operation as if functional.
- **Actual Behavior:** `select_coding_worker` unconditionally raises `CodingTaskError` for `antigravity` and `opencode`; `BoundWorkflow.prepare()` unconditionally sets `self.unavailable[step.id]` for `review_project` without even inspecting the project or available read-only Codex/agent modes (`codex exec -s read-only` or read-only profile!).
- **Actual Root Cause:** Neither an independent read-only review adapter (even Codex with read-only permissions profile!) nor OpenCode/Antigravity CLI adapters were completed; `review_project` was left as an unconditional unavailable stub while still advertised in `core/prompt.txt:16`.
- **Why Previous Testing Failed:** `test_workflows.py:190` and `test_coding_tasks.py:131` explicitly asserted that `review_project` blocks and `opencode` raises `CodingTaskError`.
- **Recommended Fix:** Implement a verified read-only `review_project` adapter (e.g., Codex read-only profile when requested/available, or explicit read-only OpenCode/Antigravity headless CLI adapter when installed & sandboxed), and update capability discovery so `prompt.txt` only advertises actually available reviewers or clearly labels missing prerequisites.
- **Required Tests:** Real read-only review execution test asserting zero worktree mutations + independent review output.

---

### H-11 — Screen intelligence is confined to Microsoft Notepad and `WM_PRINTCLIENT` fails blank on Windows 11 Notepad
- **Severity / Priority / Confidence:** Medium / **P2** / Confirmed
- **Status:** Non-blocking for core app/FS recovery, blocking for general screen awareness
- **Affected Functionality:** Understanding active window/errors/state across apps; visual frame capture of Notepad.
- **Affected Files & Lines:** `core/window_observation.py:122-132, 243-319, 350-389`, `core/live.py:198-205, 250-258`, `ui.py:811-912, 1072-1076, 1206-1213`
- **Reproduction Steps:** Call `review_selected_window` with Brave/Antigravity/VS Code open, or run `window_observation.document_frame()` on Windows 11 Notepad.
- **Actual Behavior:** `_identify()` hardcodes `GetClassName == "notepad"`; `document_frame()` raises `ObservationError("This editor returned a blank frame.")` on Windows 11 `RichEditD2DPT`; camera stream methods raise `NotImplementedError`.
- **Recommended Fix:** Add read-only active-window metadata + UI Automation (`UIAutomationCore`) text/control inspection for authorized non-sensitive apps (bounded by native user review), and use `PrintWindow` / DWM / UIA fallback where `WM_PRINTCLIENT` paints blank.

---

### H-12 — `UltronLive._receive_desktop` awaits tool execution and blocking UI dialogs synchronously on the Gemini receive loop
- **Severity / Priority / Confidence:** High / **P2** / Confirmed
- **Status:** Release-Blocking (`YES` — stability/protocol risk)
- **Affected Functionality:** Gemini Live session responsiveness, `go_away` handling, audio/interruption, and server tool cancellation during 40–125s UI dialogs.
- **Affected Files & Lines:** `core/live.py:387-425`, `ui.py:1148-1183`
- **Actual Behavior:** `replies = [await self._dispatch_live_call(call) for call in calls]` stalls `async for message in session.receive():` until every tool call (including `ui.review` 42s, `review_window_observation` 85s, `create_notepad_note` 125s) completes. Server pings, `go_away`, user interruptions, or tool cancellations cannot be processed while any modal confirmation is open.
- **Actual Root Cause:** Tool execution was awaited inline inside the single websocket receive coroutine rather than dispatched to an async task that sends `send_tool_response` upon completion (or cancels on `go_away`/stop).
- **Recommended Fix:** Run tool batches in a tracked background task inside `_desktop_session`'s `TaskGroup` (respecting mutation serialization) so `_receive_desktop` continues reading `go_away`, `interrupted`, and cancellation events.

---

### H-13 — HUD freezes in `THINKING` state when text command fails or Gemini is disconnected
- **Severity / Priority / Confidence:** Medium / **P2** / Confirmed
- **Affected Functionality:** Desktop HUD command status (`ui.py`, `app.js`, `core/live.py`).
- **Affected Files & Lines:** `dashboard/static/app.js:417-425`, `core/live.py:129-157`
- **Reproduction Steps:** Open Command modal while Gemini is disconnected/reconnecting (`self.session is None`) or when `send_text` times out, and send any text command.
- **Actual Behavior:** `app.js:422` sets `updateAIState('THINKING')`; `_on_text_command` logs `"SYS: Connect Gemini before sending a command."` (or `_send_bound_text` logs `"ERR: Command delivery failed."`) without calling `set_app_state()`, leaving the HUD stuck in `THINKING` (`PROCESSING NEURAL RESPONSE`).
- **Recommended Fix:** Call `self.set_app_state("MUTED" if self.ui.muted else "LISTENING")` whenever text delivery is refused or fails.

---

### H-14 — Split tool-dispatch pipeline bypasses `OPERATIONS` / `dispatch_tool` / uniform audit logging, plus double-audit on `filename()` `ValueError`
- **Severity / Priority / Confidence:** Medium / **P2** / Confirmed
- **Affected Functionality:** Security audit completeness, tool contract consistency.
- **Affected Files & Lines:** `core/live.py:228-262`, `core/tools.py:96-116`, `core/tool_dispatch.py:24-100`, `core/policy.py:66-67, 151-153`
- **Actual Behavior:**
  1. `plan_desktop_workflow`, `delegate_coding_task`, `review_selected_window`, and `create_notepad_note` branch before `dispatch_tool`, skipping correlated `requested`/`approved`/`denied`/`completed` audit records (`create_notepad_note` and `review_selected_window` emit zero model-dispatch audits).
  2. When `validate()` calls `filename()` (`core/policy.py:67`), invalid filenames raise `ValueError`, which `Policy.prepare()` audits as `event=deny` (`risk=R4`), and then `dispatch_tool:88` catches `except Exception:` (since `ValueError` is not `Denied`) and emits a **second** `event=failed` audit record (observed directly in `windows_audit_results.json` Group B run!).
- **Recommended Fix:** Route all Gemini tools through a unified registry and dispatcher with explicit `audit(...)` correlation, and convert `filename()` `ValueError` inside `validate()` to `Denied(...)`.

---

### H-15 — Permission engine classifies ordinary un-allowlisted apps as `R4` denials and outputs `"Action denied: "` on user cancel
- **Severity / Priority / Confidence:** Medium / **P2** / Confirmed
- **Affected Functionality:** Authorization UX, risk classification, approval escalation.
- **Affected Files & Lines:** `core/policy.py:54-55, 120-126, 151-153`, `core/tool_dispatch.py:48, 83-85`, `ui.py:538-544`
- **Actual Behavior:**
  1. Calling `open_app` with `WhatsApp` or `Brave` logs `risk=R4` (same risk tier as arbitrary shell execution!) and returns a hard denial instead of checking whether the app is installed and prompting the user for R1/R2 launch approval.
  2. When a user clicks Cancel on `ui.review`, `dispatch_tool:48` raises `Denied()` with an empty message, producing `"Action denied: "` (observed in `windows_audit_results.json`: `open_app_tool=denied:Action denied: `).
- **Recommended Fix:** Separate *unknown/untrusted identity* from *installed ordinary app requiring user review*, log accurate risk tier (`R1`/`R2`), and provide a non-empty message (`Denied("Cancelled by user.")`) in `dispatch_tool:48`.

---

### H-16 — Concurrent `ui.review` calls silently return `False`, and `select_coding_project` dialog lacks timeout/cancellation cleanup
- **Severity / Priority / Confidence:** Medium / **P2** / Confirmed
- **Affected Functionality:** Native approval dialogs and project picker stability.
- **Affected Files & Lines:** `ui.py:478-480, 517-536, 1157-1162`
- **Actual Behavior:**
  1. If a phone file-upload review arrives while a desktop/workflow review is open (`self._review_open == True`), `ui._review_action` immediately sets `future.set_result(False)` without queuing or informing the user.
  2. `select_coding_project` uses `dialog.open()` without a timeout or `future.done()` poll; if `_desktop_session` drops and cancels `self._coding_task`/`self.workflows.task`, the modal `QFileDialog` stays stranded on screen.
- **Recommended Fix:** Serialize review requests via an async lock or small queue (`asyncio.Lock`) in `UltronUI`, and add `QTimer` timeout + `future.done()` cancellation polling to `_select_coding_project`.

---

### H-17 — `_create_test_note` discards `ObservationError` messages and `_DIRECT_COMMANDS` bypasses `app_catalog`
- **Severity / Priority / Confidence:** Low-Medium / **P2** / Confirmed
- **Affected Functionality:** Notepad note creation error feedback and direct typed commands (`open calculator`, `open notepad`).
- **Affected Files & Lines:** `ui.py:733, 794-796`, `core/live.py:60-69, 143-150`, `core/windows_actions.py:40-43`
- **Actual Behavior:** `_create_test_note` replaces specific `ObservationError` reasons (e.g., `"That file already exists."`) with generic `"The note could not be created and verified. Check the destination."`; `_DIRECT_COMMANDS` invokes legacy `System32\calc.exe`/`notepad.exe` without `app_catalog` window verification.
- **Recommended Fix:** Preserve `ObservationError` text in `_create_test_note` (`except windows.ObservationError as exc:`), and route `_DIRECT_COMMANDS` app launches through `app_catalog`.

---

### H-18 — Wake-word launch leaves mic muted and proactive engine miscalculates silence for text users / first trigger
- **Severity / Priority / Confidence:** Low / **P2** / Confirmed
- **Affected Functionality:** Wake-word voice UX and proactive check-ins.
- **Affected Files & Lines:** `ui.py:266`, `core/live.py:98, 129-157, 441-456`, `actions/proactive.py:54-55`
- **Actual Behavior:**
  1. Launching via `wake_service.py` (`--wake-word`) starts UI with `_muted = True`, requiring manual unmute after speaking the wake word.
  2. `_on_text_command` never updates `self._last_user_speech`, causing proactive prompts while typing.
  3. `mark_triggered()` updates `_last_triggered = time.monotonic()` before `build_prompt()` computes `time.monotonic() - self._last_triggered + self.min_silence_secs`, always reporting `15+ minutes`.
- **Recommended Fix:** Update `_last_user_speech` on text commands, compute silence duration before `mark_triggered()`, and evaluate explicit user-consented unmute behavior on `--wake-word` startup if microphone slot is held.

---

### H-19 — Desktop HUD contains non-functional remote-only controls and static placeholder telemetry
- **Severity / Priority / Confidence:** Low / **P3** / Confirmed
- **Affected Functionality:** Desktop WebEngine HUD usability.
- **Affected Files & Lines:** `dashboard/static/app.html:249-274, 302, 371-389`, `dashboard/static/app.js:383-384, 438`
- **Actual Behavior:** Central microphone button, `Modules -> Toggle microphone`, and `Files` dock button only display toasts telling desktop users to use the native Qt toolbar; `Tactical Radar` displays static `"RADAR ACTIVE • 02 TARGETS"`.
- **Recommended Fix:** Hide or repurpose phone-only buttons when `local` (`file:`) mode is active, or bind them cleanly where safe, and remove misleading static target counts.

---

### H-20 — Regression & integration testing blind spots masked all P1 runtime defects
- **Severity / Priority / Confidence:** High / **P2** / Confirmed
- **Status:** Release-Blocking (`YES` — quality gate gap)
- **Affected Functionality:** CI and local validation reliability.
- **Affected Files & Lines:** `tests/test_app_catalog.py:148`, `tests/test_coding_tasks.py:120, 241`, `tests/test_workflows.py:198`, `tests/test_phase3_live.py:126`
- **Actual Behavior:** All 187 tests pass while 9 P1 functional blockers exist on real Windows 11 because tests mock `EnumWindows`, `find_codex`, `_sandbox_command`, and Gemini responses, never exercise `BoundWorkflow`'s `open_app` / `coding_task` paths, run from `python-nuget` instead of `.venv`, and lack natural-language-to-tool routing assertions. Also untracked `summary.txt` remains in repo root.
- **Recommended Fix:** Add real Win32 `EnumWindows` test, real `.venv`/MXC Codex sandbox smoke test, `BoundWorkflow.open_app` test, natural-language tool-selection contract tests, and remove untracked `summary.txt`.
