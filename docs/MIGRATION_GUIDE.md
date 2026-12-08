# Phase 1 to Phase 2 migration

- Keep the same ordinary Windows account and checkout. Rerun explicit setup for the launch marker. The production Windows lock and primary provider configuration are carried forward.
- Preferences remain in config/api_keys.json with the existing current-user DPAPI envelope. Runtime settings validate types and display JARVIS/HUNNY aliases as ULTRON while retaining the original disk values, custom names, and unknown preferences. Earlier plaintext credentials use the existing atomic migration. [Credentials](SECURITY_AUDIT_REPORT.md)
- Workspace files, notes, browser reminders and legacy long-term memory retain their existing formats and scope. The workspace now reads notes in one SQLite snapshot. User notes remain untrusted prompt context. Export and backend reminder behavior remain Phase 3 work.
- Treat the on-disk formats as version 1 contracts. Preferences write under the process reentrant lock and platform file lock. Legacy long-term memory is read-only. Workspace commits use locked SQLite transactions and resource digests when needed. Browser reminders remain origin-local. Future schema changes need explicit version stamps, readers for the previous version and an atomic downgrade or recovery plan. No new stored version marker is required for this extraction.
- Existing Gemini tool names and result payloads remain. Consumers can optionally read status and code. Native monitor, microphone, capture and managed dashboard entry points keep their Phase 1 authority.

## Phase 3 compatibility and data recovery

Phase 3 carries forward DPAPI preferences, SQLite workspace data, legacy memory and the origin-local `ultron_reminders` format. The legacy memory reader accepts a UTF-8 byte-order mark without rewriting the file. Existing reminder IDs and extra fields are preserved. A list with invalid records can show readable rows while pausing edits and alarms. If browser storage becomes unreadable or blocks writes, keep a copy of the existing origin's stored data before repairing it, then reload. The dashboard displays the storage error and the user's original value remains available for recovery.

Pending phone input is session memory. After a conversation ends, the device must submit any unsent chat again. The phone retains its pairing until revocation, expiration or listener shutdown. The existing Live model remains selected by default. The SDK adapter uses the discrete audio and video input fields, verified with the locked package. [Gemini Live API reference](https://aistudio.google.com/api-reference/live#BidiGenerateContentRealtimeInput)

## Phase 4 transition

The Windows HUD creates `%LOCALAPPDATA%\ULTRON-Secure\hud` on first use of the persistent profile. The earlier off-the-record profile had no durable native reminder data to import. Keep current browser, credential, SQLite and memory data in their existing locations. Preserve the checkout path and back up the HUD profile under the existing access controls before relocating it. A normal restart from the same checkout was verified.

The setup lock coordinates processes and is derived state. The readiness marker and wheel lock format carry forward. Retain DPAPI backups protected under the original account. [Windows setup](WINDOWS_SETUP.md)
