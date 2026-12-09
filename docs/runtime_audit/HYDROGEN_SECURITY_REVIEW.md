# ULTRON Runtime Audit — Security Review

**Reviewed Branch / Revision:** `codex/part-05-workflows` (`682ef3bc1ee30dfba530e900c24c0add579002d6` + uncommitted Part 5 working tree)  
**Audit Date:** 2026-12-09  

---

## 1. Existing Security Guarantees (Must Be Preserved)

The audit verified strong security engineering across Parts 1–4 and core Part 5 boundaries:
1. **Credential Protection:** `memory/config_manager.py` encrypts API keys using current-user Windows DPAPI (`CryptProtectData` with `CRYPTPROTECT_UI_FORBIDDEN=1`), verifies round-trip decryption, and atomically replaces `config/api_keys.json` under `msvcrt` file lock + `threading.RLock`.
2. **Protected Local Storage:** `core/workspace.py` initializes `%LOCALAPPDATA%\ULTRON-Secure` with protected owner-only NTFS DACL (`SE_DACL_PROTECTED`, single `FILE_ALL_ACCESS` ACE for current user SID), refuses elevated tokens, and blocks reparse points / hardlinks via `ordinary_path()`.
3. **Quarantined Legacy Surface:** All 19 legacy modules under `actions/`, `core/llm_client.py`, `core/stt.py`, `core/tts.py`, `memory/cmr_manager.py`, and `memory/reminder_manager.py` fail closed on import (`raise PermissionError`).
4. **Dashboard & Phone Isolation:** `dashboard/server.py` and `dashboard/transport.py` enforce loopback default, single-peer private-IPv4 TLS with per-install CA + IP-SAN leaf, one-time 6-digit PIN + rate limiting, HttpOnly/Strict cookies + `X-Ultron-Session` CSRF proof, strict CSP (`script-src 'self'`), and a completely tool-free, context-free phone Gemini session (`GeminiLiveProvider.phone`).
5. **Approval Integrity & Kill Switch:** `core/policy.py` enforces 45-second expiring single-use grants, SHA-256 read digests, exact argument equality checks at execution time, `Policy`-bound `_Permit` objects, mutating exclusion (`_mutation`, `_workflow_owner`), and latching `emergency_stop()`.
6. **Codex Sandbox Containment Design:** `core/coding_tasks.py` strips environment variables to `_ENV_KEYS`, assigns processes to `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` Windows Job objects, disables network/hooks/plugins/multi-agent, denies `.git`/`.env`/`api_keys.json`/secrets, hashes worktrees independently, and blocks self-modification of ULTRON's own checkout.

---

## 2. Excessive Restrictions Causing Legitimate Failures

| Operation | Current Behavior | Expected Security Treatment | Root Cause & Recommended Balance |
|---|---|---|---|
| **Discover installed applications** | Not exposed to Gemini at all (`0` tools). | **Low-risk read-only (`R0`)**: expose app names, IDs, categories, and launchability (without raw user paths or shortcut arguments). | Expose `discover_apps` (`R0`) returning safe metadata only (`id`, `name`, `category`, `launchable`). |
| **Launch ordinary desktop apps** (`Brave`, `WhatsApp`, `ChatGPT`, `Antigravity IDE`, `VS Code`, `File Explorer`) | Hard-denied at **`R4`** by `core/policy.py:54` (`Unsupported application.`), or blocked by 9-app allowlist in `core/app_catalog.py`. | **Ordinary app launch (`R1`/`R2`)**: `Calculator`/`Notepad` can follow low-risk opt-in; other verified installed apps require explicit native user review (`R2`) rather than a blanket R4 denial! | Validate package identity (`PackageFullName`) or vetted install path (ordinary `.exe`, **no arbitrary shortcut arguments**), exclude dangerous interpreters (`cmd.exe`, `powershell.exe`, `wscript.exe`, `mshta.exe`), and ask native confirmation via `ui.review`! |
| **Browse authorized `Documents` & find projects** | Completely unavailable (`0` tools; workspace restricted to SQLite). | **Scoped read-only (`R0`/`R1` with user root consent)**: allow listing/searching within explicitly authorized Known Folders (`Documents`, `Desktop`, `Downloads`, or user-approved project roots), hiding secret files (`.env`, keys, credentials). | Implement scoped Known Folder resolver (`SHGetKnownFolderPath`), exclude private patterns (`private_component`), bound depth/result count, never auto-read file contents into Gemini without R2/R3 user approval. |
| **Open discovered project in IDE** | Impossible; forces modal `QFileDialog` even when user names a project. | **Workspace-scoped action (`R2`)**: resolve project directory safely, preview exact folder + target IDE (`Antigravity IDE` / `VS Code`) in `ui.review`, then launch IDE with validated directory argument. | Never pass raw model-invented paths or unvalidated CLI flags; only pass resolved existing project root to vetted IDE executable. |

---

## 3. Discovered Security & Integrity Gaps (P2)

1. **Un-audited Part 5 Model Tool Paths (`H-14`):**
   - `plan_desktop_workflow`, `delegate_coding_task`, `review_selected_window`, and `create_notepad_note` branch before `dispatch_tool` (`core/live.py:228-262`). Denied/invalid `create_notepad_note` or `review_selected_window` calls emit zero model-dispatch audit entries, and invalid filenames in `validate()` trigger double audit events (`deny` + `failed`).
2. **Receive Loop Stalled During Native Approval (`H-12`):**
   - `core/live.py:418` awaits `ui.review` / `review_window_observation` / `create_test_note` directly inside `session.receive()`, blocking for up to 42–125 seconds and preventing receipt of Gemini `go_away` or server-issued tool cancellations while a dialog is open.
3. **Concurrent Review Auto-Denial (`H-16`):**
   - `ui.py:478` immediately returns `False` if a second review arrives while `_review_open` is `True` (e.g., phone upload occurring concurrently with desktop tool approval), risking unexpected denials without user visibility.
4. **Orphaned Project Picker Dialog (`H-16`):**
   - `ui.select_coding_project` (`ui.py:517-536`) has no timeout or `future.done()` cancellation polling; if the Live session disconnects/cancels `_coding_task` or `workflows.task`, the dialog remains open on screen.
5. **Reparse-Point Handling for OneDrive-Redirected Folders (`H-05`):**
   - `core/workspace.py::ordinary_path()` rejects all `FILE_ATTRIBUTE_REPARSE_POINT` ancestors. While `C:\Users\GANESH\Documents` had `reparse=False` on this machine, Windows 11 systems with OneDrive Known Folder Move enabled *do* have reparse points on `Documents` / `OneDrive`. A host filesystem browser must handle legitimate OneDrive `Documents` roots safely (checking canonical resolved path containment inside the authorized root and rejecting unexpected inner symlinks/junctions that escape it) **without weakening `ordinary_path()` for `%LOCALAPPDATA%\ULTRON-Secure` or DPAPI config files**.
6. **Direct Typed Commands Bypass Review (`H-17`):**
   - `_DIRECT_COMMANDS` and `_DIRECT_SEARCH` (`core/live.py:59-69, 148-150`) auto-confirm via `confirm_typed_request` (documented intentional UX for exact typed user commands in `PERMISSION_MODEL.md:15`). Ensure this bypass **never** accepts Gemini-generated text or arbitrary non-fixed commands, and keep `_on_text_command` strictly bound to native Qt HUD input.

---

## 4. Security Guardrails for Astra's Corrections

GPT-6.2 Astra **must NOT**:
- Disable `Policy`, `ordinary_path` checks on `ULTRON-Secure` / `config/api_keys.json`, or legacy import guards (`actions/*`).
- Expose arbitrary shell execution (`cmd.exe`, `powershell.exe`, `subprocess(..., shell=True)`), arbitrary `os.startfile(user_string)`, or `exec`/`eval`.
- Execute `.lnk` `System.Link.Arguments` or registry command templates supplied by untrusted shortcuts without argument-free isolation.
- Grant unrestricted recursive access to `C:\` or read `.env`, `api_keys.json`, `.ssh`, `.aws`, `.codex`, or private keys into Gemini prompts.
- Auto-approve R2/R3 file writes, external messages, IDE launches, or coding tasks without native `ui.review` consent.
