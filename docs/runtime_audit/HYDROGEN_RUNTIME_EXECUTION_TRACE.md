# ULTRON Runtime Audit — Live Runtime Execution Traces

**Reviewed Revision:** `codex/part-05-workflows` (`682ef3bc1ee30dfba530e900c24c0add579002d6` + uncommitted Part 5 working tree)  
**Purpose:** Step-by-step trace through the actual 16-stage runtime pipeline for each observed user failure, related Part 5 flows, and working baseline commands.

---

## Actual Live Execution Pipeline (Adapted from Implementation)

```mermaid
flowchart TD
    U["1. User Voice (SessionAudio) or Typed Command (app.js CMD:)"]
    IN["2. UltronLive._on_text_command / _receive_desktop"]
    DIR{"Exact match in _DIRECT_COMMANDS / _DIRECT_SEARCH?"}
    GEM["3. Gemini Live Session (core/live_provider.py)"]
    SYS["4. System Prompt (core/desktop_context.py + core/prompt.txt)"]
    TDEC["5. 19 Tool Declarations (15 OPERATIONS + 4 Part 5)"]
    EXE["6. UltronLive._execute_tool(call)"]
    DISP["7a. core/tool_dispatch.dispatch_tool (15 legacy tools)"]
    PART5["7b. Part 5 Direct Branches (workflow / coding / note / observe)"]
    POL["8. core/policy.py (validate, review, claim, execute)"]
    WIN["9a. core/windows_actions.py (calc/notepad/volume/URLs) or Workspace SQLite"]
    CAT["9b. core/app_catalog.py / coding_tasks.py / window_observation.py"]
    RES["10. ToolReply -> send_tool_response -> Gemini -> Audio/HUD"]

    U --> IN --> DIR
    DIR -->|"Yes (e.g. open calculator)"| DISP
    DIR -->|"No (all natural language)"| GEM
    SYS --> GEM
    TDEC --> GEM
    GEM --> EXE
    EXE --> DISP --> POL --> WIN --> RES
    EXE --> PART5 --> CAT --> RES
```

---

## Trace 1: `"Launch WhatsApp."` (Confirmed in Live `audit.log`)

1. **User Input:** Voice/text `"Launch WhatsApp."` -> sent to Gemini Live (`_send_bound_text` / `SessionAudio`; no match in `_DIRECT_COMMANDS`).
2. **Gemini Understanding & Capability Check:** Gemini sees `open_app(app_name)` and attempts to call `open_app(app_name="WhatsApp")`.
3. **Tool Dispatch:** `UltronLive._dispatch_live_call` (`core/live.py:326`) -> `_execute_tool` (`core/live.py:261`) -> `dispatch_tool` (`core/tool_dispatch.py:24`).
4. **Policy Validation (FAILURE STAGE):** `policy.prepare("open_app", {"app_name": "WhatsApp"}, ...)` -> `validate()` (`core/policy.py:54`):
   `if name == "open_app" and args["app_name"] not in ("calculator", "notepad"): raise Denied("Unsupported application.")`
5. **Audit & Reply:** `Policy.prepare` logs `audit("deny", "model", "open_app", 4, correlation)` — **verified directly in `%LOCALAPPDATA%\ULTRON-Secure\audit.log` at `2026-12-09T16:27:26.503462+00:00`**. `dispatch_tool` returns `{"result": "Action denied: Unsupported application.", "status": "error", "code": "denied"}`.
6. **Gemini Response:** `"Access to WhatsApp is denied."`
7. **Even if routed via `plan_desktop_workflow`:** `BoundWorkflow.prepare()` -> `app_catalog.resolve_app(apps, "WhatsApp")` -> `WhatsApp` (`5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App`) is discovered in `shell:AppsFolder` (`inventory` only) with `capabilities=()`, raising `ValueError("This installed application has no verified adapter...")`.

---

## Trace 2: `"Launch Brave."`

1. **User Input:** `"Launch Brave."` -> does not match `_DIRECT_COMMANDS` -> sent to Gemini Live.
2. **System Prompt & Tool Inspection (FAILURE STAGE):** Gemini inspects `open_app` description: `"Open Calculator or Notepad on Windows."` (`core/tools.py:99`). No `discover_apps` tool exists, and `core/prompt.txt:9` scopes `plan_desktop_workflow` to `"multi-step or multi-app"` work.
3. **Model Refusal (or `open_app` Denial):** Gemini refuses directly without a tool call (`"I cannot launch the Brave application, sir. I can only open Notepad or Calculator."`), or if it calls `open_app("brave")`, `Policy.prepare` denies it at `core/policy.py:54`.
4. **Secondary Failure if Routed to `app_catalog`:** `Brave` (`ID='Brave'`, `Target='C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe'`) is present in `shell:AppsFolder`, but missing from `_CLASSIC` (`core/app_catalog.py:35-42`), so `resolve_app` rejects it with `no verified adapter`.

---

## Trace 3: `"Launch Antigravity IDE."`

1. **User Input:** `"Launch Antigravity IDE."` -> sent to Gemini Live.
2. **Tool Routing Gap (FAILURE STAGE):** `Antigravity IDE` **is** in `core/app_catalog.py::_CLASSIC` (`Google.AntigravityIDE`, `capabilities=("launch",)`), **but** Gemini has no standalone `app_catalog`-backed launch tool or discovery tool. Seeing `open_app` (`"Open Calculator or Notepad on Windows."`) vs `plan_desktop_workflow` (`"For multi-step or multi-app Windows work"`), Gemini concludes Antigravity IDE is unsupported and responds: `"I cannot launch this application, sir. The requested application is not supported."`
3. **Secondary Failure if Called via `plan_desktop_workflow`:** Even if `plan_desktop_workflow` were invoked, `launch_app` calls `_visible_window(fresh)` -> `_window_pids()` (`core/app_catalog.py:186-197`), which omits `return True` and fails/returns `False` on Windows 11!

---

## Trace 4: `"Launch ChatGPT."`

1. **User Input:** `"Launch ChatGPT."` -> sent to Gemini Live.
2. **Primary Failure (Stage 5/6):** Legacy `open_app` declaration/validation rejects `"ChatGPT"` (`core/tools.py:99`, `core/policy.py:54`).
3. **Secondary Failure (Stage 10):** In `app_catalog`, `ChatGPT` is discovered from `shell:AppsFolder` as packaged app `OpenAI.Codex_2p2nqsd0c76g0!App` (`PackageFullName='OpenAI.Codex_26.1201.5006.0_x64__2p2nqsd0c76g0'`), **but** is absent from `_PACKAGES` (`core/app_catalog.py:30-34`), so `capabilities=()`.

---

## Trace 5: `"Can you open my project files in document folder?"` & `"Documents files from folders search where it present."`

1. **User Input:** Natural-language request to browse `Documents` and search/open project files -> sent to Gemini Live.
2. **Tool Inspection (FAILURE STAGE):** Gemini checks all 19 declared tools:
   - `file_controller`, `file_processor`, `read_draft` explicitly operate on `"local workspace"` (SQLite) and reject `/` or `\` in `filename()` (`core/workspace.py:73-80`).
   - `delegate_coding_task` and `plan_desktop_workflow` (`inspect_project`/`coding_task`) cannot search or list directories; they only pop up a manual native folder picker (`QFileDialog`).
   - Zero tools exist for Windows Known Folders (`Documents`), directory listing, file search, or IDE workspace opening.
3. **Result:** Gemini accurately refuses (`"I am unable to open specific file locations..."`, `"I lack the ability to browse folders."`).

---

## Trace 6: `"Launch Calculator"` via Part 5 `app_catalog.launch_app` (New Live Bug Found)

1. **Call:** `app_catalog.launch_app(resolve_app(discover_apps(), "Calculator"), check)` (`core/app_catalog.py:249`).
2. **Execution:** `discover_apps()` populates `apps` (and leaves Win32 `GetLastError() == 2`).
3. **Failure Stage (`core/app_catalog.py:257 -> 216 -> 197`):** `_visible_window(fresh)` calls `_window_pids()`, which executes `win32gui.EnumWindows(inspect, False)`. Because `inspect()` lacks `return True`, Win32 aborts enumeration after 1 window and raises `pywintypes.error: (2, 'EnumWindows', 'The system cannot find the file specified.')` before `_activate()` ever executes.

---

## Trace 7: `"Delegate coding task to Codex"` (`delegate_coding_task`)

1. **User Input -> Gemini:** Gemini calls `delegate_coding_task(project, objective, agent="auto")`.
2. **`UltronLive._propose_coding_task` (`core/live.py:264`):** Returns `"pending"` and spawns `_delegate_coding_task`.
3. **Project Selection:** User picks folder manually via `QFileDialog` (`ui.select_coding_project`).
4. **Failure 1 (`core/coding_tasks.py:386`):** `select_coding_worker` -> `find_codex()` runs `WindowsApps.glob("OpenAI.Codex_*__*/app/resources/codex.exe")`, which returns `[]` due to WindowsApps directory ACLs -> fails with `Codex CLI was not found`.
5. **Failure 2 (even if `ULTRON_CODEX_EXE` is set, `core/coding_tasks.py:154, 316`):** `check_sandbox()` runs `codex -c permissions.ultron-project.filesystem.":minimal"="read" sandbox ...`, failing with exit 1 (`Error: filesystem path ":minimal" must be absolute...`, hidden by `stderr=DEVNULL`).
6. **Failure 3 & 4 (even if TOML quoting is fixed, `core/coding_tasks.py:326, 347`):** `capture()` fails (`git.exe` missing from default `PATH` / `mingit` in `%TEMP%` exits `3221225794` in MXC), and `regressions()` fails (`.venv` lacks `pytest` and fails inside MXC with `rc=106: No pyvenv.cfg file`).

---

## Trace 8: Successful Baseline Operations (Verified Working)

- **`"open calculator"` / `"search Google for ..."` / `"search YouTube for ..."` (Exact Typed Command in HUD):** `UltronLive._send_bound_text` matches `_DIRECT_COMMANDS` / `_DIRECT_SEARCH`, bypasses Gemini, auto-confirms via `confirm_typed_request`, executes `core/windows_actions.py` (`calc.exe` or `os.startfile(https://...)`), and outputs `"Request handed to Windows."`
- **Voice/Gemini `web_search` / `youtube_video`:** Confirmed in live `audit.log` (`16:18:01Z`, `16:19:11Z`): Gemini calls tool -> `ui.review` shows confirmation dialog -> user approves -> `os.startfile` opens default browser -> `audit` logs `completed`.
- **`plan_desktop_workflow` (`research_topic` -> `write_report` -> `make_slides`):** Verified in `windows_workflow_smoke --public-article` (`exit 0`, 728.79 ms): Wikipedia HTTPS lookup succeeds, SHA-256 read-back verification passes, HTML escaping passes, workflow state checkpoints in SQLite.
