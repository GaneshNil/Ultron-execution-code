# ULTRON Runtime Audit — Feature Status Matrix (Parts 1–5)

**Reviewed Branch / Revision:** `codex/part-05-workflows` (`682ef3bc1ee30dfba530e900c24c0add579002d6` + uncommitted Part 5 working tree)  
**Audit Date:** 2026-12-09  

---

## Maturity Scale & Status Taxonomy

| Level | Meaning |
|---|---|
| Level 0 | Feature not implemented |
| Level 1 | Feature exists only in documentation |
| Level 2 | Source code exists |
| Level 3 | Component is connected to the running application |
| Level 4 | Automated tests pass |
| Level 5 | Feature is independently verified through actual Windows usage |

---

## Comprehensive Feature Comparison Matrix

| Phase / Area | Feature Promised | Previous Claimed Status | Independently Verified Level | Verified Status Classification | Observed Evidence & Gaps |
|---|---|---|---|---|---|
| **Startup & Env** | Standard-user launcher (`START_ULTRON.bat`, `START_ULTRON.pyw`, Start Menu `.lnk`) | VERIFIED_WORKING (Part 4/5) | **Level 5** | `VERIFIED_WORKING` | `Ultron.lnk` points to `.venv\Scripts\pythonw.exe -E -s START_ULTRON.pyw`; `ULTRON_SETUP.py --check` exits `0`. (`pythonw` stdout works, `.venv` lacks dev/test tools). |
| **Part 1–3 Security** | DPAPI credential storage (`memory/config_manager.py`) & NTFS protected `ULTRON-Secure` directory | VERIFIED_WORKING | **Level 5** | `VERIFIED_WORKING` | Real `%LOCALAPPDATA%\ULTRON-Secure` created with protected ACLs; DPAPI tests pass; key configured cleanly without plaintext leaks. |
| **Part 1–4 Dashboard** | Paired mobile dashboard, QR/PIN auth, TLS LAN, session revocation, local browser reminders | VERIFIED_WORKING | **Level 5** (loopback) | `PARTIALLY_WORKING` | Real Windows Edge loopback pairing/WS/reminders (`browser_smoke` exit `0`) and 7 Node tests pass. Physical mobile phone LAN/TLS trust & phone audio remain `NOT_VERIFIED`. |
| **Part 1–4 Native HUD** | PyQt6 WebEngine HUD, persistent reminders, Command chat, toolbar controls | WORKING_WITH_LIMITATIONS | **Level 5** (offscreen) | `PARTIALLY_WORKING` | `windows_hud_smoke` seed & restore pass (`exit 0`). Defects: HUD freezes in `THINKING` on offline/failed command (`H-13`), phone-only buttons shown on desktop (`H-19`), GLES3 warnings in software mode. |
| **Part 2–3 Gemini Live** | Desktop voice/text Gemini Live session & tool-free phone session | WORKING_WITH_LIMITATIONS | **Level 4** (mocked) / **Level 3** (live) | `PARTIALLY_WORKING` | `google-genai 2.34.0` schemas validate (19 tools); live `audit.log` confirms `youtube_video`/`web_search` tool calls succeeded. Receive loop stalls during 42–125s UI dialogs (`H-12`). |
| **Part 5A App Discovery** | Dynamic discovery of installed Windows applications & CLI agents | VERIFIED_WORKING for discovery (105 entries) | **Level 2** | `DISCONNECTED_FROM_RUNTIME` | `discover_apps()` enumerates 104 `shell:AppsFolder` entries locally, **but is never exposed to Gemini as a tool** (`H-02`). `_cli_apps()` finds 0 CLIs on default host (`H-07`). |
| **Part 5A App Launching** | Dynamic launch of authorized installed apps (Brave, WhatsApp, ChatGPT, Antigravity, VS Code, Calculator, Notepad, etc.) | PARTIALLY_IMPLEMENTED / VERIFIED_WORKING (Calculator) | **Level 2** | `INCORRECTLY_IMPLEMENTED` & `INCORRECTLY_RESTRICTED` | Legacy `open_app` rejects everything except Calculator/Notepad (`H-01`); `app_catalog` restricts launch to 9 of 104 apps (`H-03`); `_window_pids` omits `return True`, crashing real Calculator launch & failing Antigravity detection (`H-04`). Only exact typed `_DIRECT_COMMANDS` (`open calculator`/`open notepad`) work via legacy `System32` path (`H-17`). |
| **Filesystem & Projects** | Resolve `Documents` (incl. OneDrive), browse folders, search files/projects, find Git repos, open projects in IDE | Not addressed in Part 5 | **Level 0** | `NOT_IMPLEMENTED` | Zero filesystem browsing or Known Folder tools exist (`H-05`). `file_controller`/`file_processor`/`read_draft` only access SQLite blobs (`workspace.sqlite`). |
| **Part 5B Screen Intel** | Understand active window, read errors, interact with UI elements, Notepad notes & frame capture | PARTIALLY_IMPLEMENTED / Verified (Notepad) | **Level 3** (Notepad) / **Level 0** (other apps) | `PARTIALLY_WORKING` | Real Windows 11 Notepad text read-back & `EM_SETSEL` passed; `document_frame` (`WM_PRINTCLIENT`) refused blank frame (`H-11`). Zero support for any other app/dialog/UIA; camera stream `NotImplementedError`. |
| **Part 5C Coding Agents** | Discover & route across Codex, Antigravity, OpenCode; execute sandboxed edits & verify tests | PARTIALLY_IMPLEMENTED (Codex blocked by host MXC) | **Level 2** | `INCORRECTLY_IMPLEMENTED` | `find_codex()` fails on `WindowsApps` (`H-07`); `_cli_settings()` invalid `":minimal"` quoting broke MXC sandbox (`H-08`); `git` & `.venv` `pytest` fail inside MXC (`H-09`); Antigravity & OpenCode adapters hard-reject (`H-10`). |
| **Part 5C Independent Review** | Read-only cross-agent code review (`review_project`) | BLOCKED (in matrix) / Advertised in `prompt.txt` | **Level 1** (stub) | `NOT_IMPLEMENTED` | Unconditionally marks `review_project` unavailable in `BoundWorkflow.prepare()` (`H-10`), while `prompt.txt:16` instructs Gemini to use it (`H-06`). |
| **Part 5D Workflows** | DAG validation, sequential dependencies, parallel execution, shared resource locks | VERIFIED_WORKING (on fixtures) | **Level 4** (smoke) / **Level 3** (live) | `PARTIALLY_WORKING` | Real concurrency (`0.165s` parallel vs `0.332s` serialized) and Wikipedia->Workspace report/slides (`windows_workflow_smoke`) verified. Live app/coding steps fail (`H-03`/`H-04`/`H-08`) and require manual `QFileDialog` (`H-05`). |
| **Part 5E Controls & Recovery** | Plan preview, pause/resume/cancel, SQLite crash recovery, emergency stop | VERIFIED_WORKING | **Level 4** | `PARTIALLY_WORKING` | Emergency stop, pause/resume, cancellation, and SQLite interrupted history work in tests. Concurrent reviews silently deny; `select_coding_project` dialog lacks timeout/cleanup (`H-16`); Part 5 bypasses `OPERATIONS` audit (`H-14`). |
| **Browser & Messaging** | Allowlisted Google/YouTube/Wikipedia/Flights & manual WhatsApp `wa.me` draft | WORKING_WITH_LIMITATIONS | **Level 5** (search) / **Level 4** (draft) | `PARTIALLY_WORKING` | `web_search` and `youtube_video` verified in live `audit.log`; `send_message` opens `wa.me` browser draft (not WhatsApp app launch); Playwright/browser interaction inside web apps disabled. |
| **Proactive & Wake Word** | Background proactive check-ins & consented wake-word launcher | WORKING_WITH_LIMITATIONS | **Level 4** (unit) | `PARTIALLY_WORKING` | Mutex guard works; `--wake-word` leaves mic muted; proactive ignores text input & miscalculates silence duration (`H-18`). |
| **Legacy Controls** | Arbitrary shell, generated Python execution, process termination, global input | DISABLED_FOR_SECURITY | N/A | `INTENTIONALLY_RESTRICTED` | Properly quarantined (`raise PermissionError` on import); must remain blocked unless safely sandboxed. |
