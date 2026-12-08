# Feature status after review

| Feature | Status | Evidence or limitation |
|---|---|---|
| In-process authentication, scopes and workspace isolation | VERIFIED_WORKING | Synthetic ASGI, provider and SQLite regression suite. |
| Browser bootstrap, reconnect and local reminders | VERIFIED_WORKING | Linux Chromium-family desktop browser using a temporary profile. Reminders fire while that page runs. |
| Phone chat, PCM output and microphone | WORKING_WITH_LIMITATIONS | Synthetic provider and client tests. Physical mobile audio and live Gemini pending. |
| Windows LAN TLS, rotation and private storage | IMPLEMENTED_NOT_VERIFIED | Portable certificate and verification tests. Native DPAPI, DACLs, provisioning and phone trust are release gates. |
| Desktop Gemini voice, HUD, proactive mode and briefing | WORKING_WITH_LIMITATIONS | Kept provider and UI. Live service, physical devices and native desktop interactions require acceptance. |
| Open app, volume, messaging and search | WORKING_WITH_LIMITATIONS | Fixed apps, volume keys, allowlisted search destinations and manually sent message drafts. No arbitrary browser-profile control. |
| Developer agent and code helper | WORKING_WITH_LIMITATIONS | Reviewable code drafts in user workspace. Execution and dependency installation from generated content are DISABLED_FOR_SECURITY. |
| Files, memory and analysis | WORKING_WITH_LIMITATIONS | Approved byte transfers, text analysis, memory updates, promotion, trash/restore. Host tree traversal and active document parsers disabled. |
| Monitor | WORKING_WITH_LIMITATIONS | Aggregate metrics and sustained local alerts. GPU/temperature values unavailable. No process termination. |
| Camera and screen | IMPLEMENTED_NOT_VERIFIED | Native single-frame preview and explicit sharing. Model-driven capture disabled. |
| Wake word | IMPLEMENTED_NOT_VERIFIED | Explicit console consent, headless denial, user-scoped Windows instance guard. |
| OS scheduling, game updater, arbitrary keyboard/mouse and power controls | DISABLED_FOR_SECURITY | Legacy backends lack resource-scoped authority. |
| Local providers, alternate STT/TTS, dormant CRM and full Linux integration | DEFERRED | Outside supported Phase 1 runtime. |

## Phase 2 verification updates

| Feature | Status | Verified behavior and open checks |
|---|---|---|
| Shared core imports and static tool catalogue | VERIFIED_WORKING | Clean Linux CPython 3.11 import, immutable registration, synthetic tool schemas and status/error contract. |
| Runtime lifecycle and session separation | VERIFIED_WORKING | Modeled single-owner startup, partial failure, stop, listener swap, desktop EOF and tool-free phone sessions. |
| Setup validation and reproducibility | WORKING_WITH_LIMITATIONS | Hash-locked Linux verifier and simulated Windows installer. Real Windows installation and uninstall are BLOCKED. |
| Windows/Linux hosted CI | IMPLEMENTED_NOT_VERIFIED | Workflow parses and its commands passed locally where applicable. Hosted runs are pending. |
| Native Windows app, capture, microphone, credential, ACL and TLS paths | BLOCKED | Same Windows and physical device release gates as Phase 1. No simulated result clears a native gate. |
| Gemini Live deployment | IMPLEMENTED_NOT_VERIFIED | Existing model retained. Provider, config and authorization tested with fakes. Real session and successor model qualification remain open. |

### Phase 2 review updates

| Feature | Status | Verified behavior and open checks |
|---|---|---|
| Tool execution deadlines and emergency stop | VERIFIED_WORKING | Portable tests cover queued revocation, late completions, workspace rollback, structured outcomes and in-flight mutation denial. Windows effects already handed to the OS remain indeterminate until settled. |
| Native execution authority | WORKING_WITH_LIMITATIONS | Portable tests cover Policy-bound claims and rejected replay. Actual Win32 handoffs remain BLOCKED. |
| Empty file transfers | VERIFIED_WORKING | Synthetic pairing, explicit local approval, digest, zero-byte round trip and device isolation. |
| Lint and coverage enforcement | VERIFIED_WORKING | Gates pass in the locked portable environment. Hosted GitHub execution remains unverified. |
