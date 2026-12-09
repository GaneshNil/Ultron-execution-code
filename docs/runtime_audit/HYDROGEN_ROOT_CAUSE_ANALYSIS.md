# ULTRON Runtime Audit — Root Cause Analysis

**Reviewed Branch / Revision:** `codex/part-05-workflows` at `682ef3bc1ee30dfba530e900c24c0add579002d6` + uncommitted Part 5 working tree  

---

## 1. Is the Running App Stale? (Startup & Environment Investigation)

**Conclusion: NO — the running ULTRON app is NOT stale.**  
Investigation of Windows startup paths confirms that the user's running instance executed the exact latest Part 5 code:
- Start Menu (`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Ultron.lnk`) and Desktop (`%USERPROFILE%\Desktop\Ultron.lnk`) both target `C:\Users\GANESH\Documents\Antigravity\Ultron-execution-code\.venv\Scripts\pythonw.exe` with args `-E -s "...\START_ULTRON.pyw"` and working directory `C:\Users\GANESH\Documents\Antigravity\Ultron-execution-code`.
- No duplicate checkout of `START_ULTRON.bat` exists under `$env:USERPROFILE`.
- `%LOCALAPPDATA%\ULTRON-Secure\audit.log` proves the live desktop session ran tonight (`2026-12-09T16:11Z`–`16:30Z` UTC / `21:41`–`22:00` IST) and generated `source=model operation=open_app risk=R4 event=deny` at `16:27:26Z`.

Therefore, all observed failures originate inside the **current Part 5 source code and runtime configuration**, not an older installation.

---

## 2. Six Underlying Root Causes Explaining All Observed Failures

### RC-1: Incomplete Replacement of Phase 1 Legacy Tools (`open_app` and SQLite-Only File Tools)
When Phase 1 locked down ULTRON (`c414b08` -> `f466729`), it reduced `open_app` to `("calculator", "notepad")` and confined all file operations to `%LOCALAPPDATA%\ULTRON-Secure\workspace.sqlite`.  
When Part 5 added `core/app_catalog.py` and `core/workflows.py`, it **never updated or replaced `core/tools.py::OPERATIONS`**, `core/policy.py:54`, or `core/windows_actions.py:40`. Instead, Part 5 simply appended 4 new tool declarations (`delegate_coding_task`, `review_selected_window`, `create_notepad_note`, `plan_desktop_workflow`) onto the existing 15 legacy declarations in `core/live.py:481-485`.

**Impact across user symptoms:**
- `"Launch Brave"` -> Gemini sees `open_app` `"Open Calculator or Notepad on Windows."` and refuses (`"I can only open Notepad or Calculator"`).
- `"Launch WhatsApp"` -> Gemini calls `open_app(app_name="WhatsApp")` -> `core/policy.py:54` raises `Denied("Unsupported application.")` -> `audit.log` logs `risk=R4 event=deny` -> Gemini replies `"Access to WhatsApp is denied."`
- `"Launch Antigravity IDE"` / `"Launch ChatGPT"` -> Gemini sees `open_app` allows only Calculator/Notepad and `plan_desktop_workflow` is instructed `"For multi-step or multi-app Windows work"` (`core/prompt.txt:9`), so Gemini refuses single-app launches even though `Antigravity IDE` IS launchable in `app_catalog.py`!

---

### RC-2: Missing Model-Facing App Discovery and Host Filesystem Tools
Part 5 built `app_catalog.discover_apps()`, but **never exposed any app discovery tool to Gemini** (`0` discovery tools in the 19 `declared_tools`). Gemini cannot check what is installed or what aliases/IDs exist before answering or planning.

Similarly, across Parts 1–5, **zero tools were implemented to navigate the host Windows filesystem**:
- No Windows Known Folder resolution (`FOLDERID_Documents`, `Desktop`, `Downloads`, OneDrive-redirected paths).
- No bounded `list_directory` or `search_files` / `find_projects` tools.
- No `open_in_ide` / authorized `open_file` tool.
- `file_controller`, `file_processor`, and `read_draft` hard-reject `/` and `\` via `core/workspace.py::filename()`, strictly operating on SQLite rows.
- `inspect_project` and `delegate_coding_task` require the user to manually click a folder in a modal `QFileDialog` (`ui.select_coding_project`).

**Impact across user symptoms:**
- `"Can you open my project files in document folder?"` -> Refused honestly because no host folder/file tool exists.
- `"Documents files from folders search where it present."` -> Refused honestly because ULTRON lacks folder browsing.
- `"What other functionalities you lack?"` -> Honest summary of the actual tool gap.

---

### RC-3: Over-Restrictive Static App Allowlist & Win32 `EnumWindows` Bug in `core/app_catalog.py`
Even when `app_catalog` IS reached via `plan_desktop_workflow`:
1. **9-of-104 static allowlist:** `_app()` (`core/app_catalog.py:69-94`) grants `capabilities=("launch",)` **only** to 3 UWP IDs (`_PACKAGES`: Calculator, Notepad, Paint) and 6 classic executables (`_CLASSIC`: Antigravity IDE, VS Code, Word, Excel, PowerPoint, Edge). The remaining **95 installed applications** — including `Brave` (`C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe`), `WhatsApp` (`5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App`), `ChatGPT` (`OpenAI.Codex_2p2nqsd0c76g0!App`), and `File Explorer` (`Microsoft.Windows.Explorer`) — are forced to `interface="inventory", capabilities=()` and rejected by `resolve_app()`.
2. **Broken `EnumWindows` callback:** `_window_pids()` (`core/app_catalog.py:186-197`) omits `return True` in `inspect(hwnd, child)`. Win32 stops enumeration after the very first window and raises `pywintypes.error: (2, 'EnumWindows', 'The system cannot find the file specified.')` whenever `GetLastError()` is `2` (which `discover_apps()` routinely leaves set). Live testing confirmed this broke even **Calculator** (`launch_app`) and **Antigravity IDE** (`_visible_window`) on Windows 11!

---

### RC-4: Untested Real-Environment Assumptions in `core/coding_tasks.py`
Four compounding environment defects break Codex coding delegation in the real desktop runtime:
1. **`WindowsApps` glob failure:** Standard Windows users cannot enumerate `C:\Program Files\WindowsApps`, so `Path.glob("OpenAI.Codex_*__*/app/resources/codex.exe")` returns `[]` even when `OpenAI.Codex_26.1201.5006.0_x64__2p2nqsd0c76g0\app\resources\codex.exe` is installed and executable.
2. **Invalid `-c` TOML quoting + suppressed `stderr`:** `_cli_settings()` passes `permissions.ultron-project.filesystem.":minimal"="read"` (`core/coding_tasks.py:154`), which Codex CLI rejects with `Error: filesystem path ":minimal" must be absolute, use ~/..., or start with :`. Because `_run_cli` sent `stderr=DEVNULL`, Part 5 mistakenly concluded that the host's MXC sandbox itself could not start. Removing the quotes yields `ULTRON_SANDBOX_OK` (`rc=0`) on this exact machine.
3. **`git.exe` unavailable in runtime & MXC:** Default desktop `PATH` has no `git.exe`, and portable `mingit` under `%TEMP%` fails with `rc=3221225794` (`0xC0000142`) inside the `:minimal` MXC sandbox.
4. **Production `.venv` incompatible with `regressions()`:** `.venv` lacks `pytest` (`requirements-win.lock` excludes it) and fails inside MXC `:minimal` with `rc=106: No pyvenv.cfg file` because `.venv` is outside `:minimal` read roots.

---

### RC-5: Stubbed Cross-Agent Adapters & Unimplemented `review_project`
`select_coding_worker()` (`core/coding_tasks.py:407-417`) hardcodes errors for `antigravity` and `opencode`, and `BoundWorkflow.prepare()` (`core/workflow_actions.py:169-171`) unconditionally marks every `review_project` step unavailable — yet `core/prompt.txt:16` still directs Gemini to use `review_project` for code reviews.

---

### RC-6: Mock-Heavy Test Suite & Split Dispatch Architecture
Part 5 retained a split architecture (legacy tools in `core/tools.py`/`dispatch_tool`, Part 5 tools in `core/live.py`/`WorkflowController`) and validated new modules via mocks of Win32 `EnumWindows`, `find_codex`, `_sandbox_command`, and `GeminiLiveProvider`, using an external `python-nuget` test interpreter rather than the `.venv` production runtime. Consequently, 187 automated tests passed while end-to-end Windows execution failed across app launches, filesystem access, and coding delegation.
