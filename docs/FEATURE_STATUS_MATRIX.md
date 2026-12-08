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

## Phase 3 feature inventory

The status applies to the listed scope. Windows-native results, fake-provider results and pending device acceptance are described separately.

| Surface / entry point | Status | Behavior, dependencies and acceptance evidence |
|---|---|---|
| Startup, one desktop instance, runtime shutdown | WORKING_WITH_LIMITATIONS | `main.py` uses an account-scoped mutex, saved preferences and readiness checks. Native mutex and synthetic startup, partial failure and shutdown passed. An ordinary project-local setup and re-launch remain pending. |
| Native HUD, typed chat, review, interruption and Stop | WORKING_WITH_LIMITATIONS | Qt and the local dashboard assets provide the HUD. Offscreen Qt and mock-provider tests cover review, mic forwarding and cancellation. Visual fidelity, accessibility and repeated interactive startup/shutdown need native acceptance. |
| Gemini desktop Live | WORKING_WITH_LIMITATIONS | Configured preview model, local key, PCM, transcripts and typed input. Fakes cover 401/404/429, EOF, duplicate tool IDs, reconnect, briefing and structured replies. Approved live key/model, offline and interrupted-turn behavior on real service remain pending. |
| PC mic, playback and wake word | WORKING_WITH_LIMITATIONS | PortAudio and optional consented Windows wake console. PCM, output backpressure and stream resume use fakes. A real account-scoped Windows mutex passed contention and release. Physical device absence, change, driver recovery and wake handoff are pending. |
| Screen and camera | IMPLEMENTED_NOT_VERIFIED | Native HUD previews a single frame, then requires sharing with the same desktop session. SDK JPEG routing used a fixture. Check Windows indicators, timeout, cancellation and explicit sharing. Live model-driven capture and continuous camera integration stay unavailable. |
| Tool registry, approvals and audit | VERIFIED_WORKING | Static schemas, trusted native review, resource digests, expiry and cancellation gates passed with synthetic execution. Includes malformed tools, direct-call denial and approval invalidation on stop/session change. This result covers application policy enforcement. |
| Calculator/Notepad and volume | WORKING_WITH_LIMITATIONS | `open_app` and `desktop_control` permit fixed launches and single volume operations. Policy and adapter tests used fakes. Actual Win32 effects require explicit consent and disposable windows. |
| Browser/search/weather/YouTube/flights | WORKING_WITH_LIMITATIONS | `browser_control`, `web_search`, `weather_report`, `youtube_video` and `flight_finder` are approved allowlisted URL handoffs. Policy-tested targets use fakes. Playwright verified the ULTRON dashboard in a separate local browser. The historical interactive site automation is DISABLED_FOR_SECURITY. |
| Message drafts | WORKING_WITH_LIMITATIONS | `send_message` allows an approved WhatsApp draft followed by manual sending. Argument/target enforcement uses fake handoffs. Native draft acceptance requires a test recipient and user authorization. |
| Workspace, files and documents | WORKING_WITH_LIMITATIONS | `file_controller`, `file_processor`, `read_draft`, HUD promotion/share/trash/restore and authenticated transfers use scoped SQLite records. Synthetic tests cover limits, digests and stale reviews. Arbitrary host traversal and active/archive document processing are DISABLED_FOR_SECURITY. |
| Developer drafts | WORKING_WITH_LIMITATIONS | `dev_agent` and `code_helper` produce inert text files in the workspace for review. Policy and temporary data tests passed. Generated code execution and package installation are DISABLED_FOR_SECURITY. Isolated-worker execution remains BLOCKED. |
| Local dashboard, pairing and session status | VERIFIED_WORKING | Windows Edge with a clean profile passed QR-fragment pairing, an authenticated WebSocket and reconnect over loopback. ASGI fixtures cover PIN rate limits, scope, expiry, upload/download and active revocation. |
| Phone chat, PCM and LAN TLS | WORKING_WITH_LIMITATIONS | Private tool-free Gemini conversations, bounded device queues, DPAPI-backed identity and pinned peer. Synthetic provider and native local TLS-material tests passed. Intended phone trust, audio and actual LAN bind/switch need acceptance. |
| Reminders | WORKING_WITH_LIMITATIONS | Browser-origin scheduler persists completion, supports snooze/done/delete and handles corrupt storage. Windows Edge and Node checks passed for creation/reload and fixture recovery. A running page is required. Cross-tab arbitration, background OS delivery and time-zone change remain open. |
| Memory and credentials | WORKING_WITH_LIMITATIONS | The read-only legacy JSON snapshot accepts Windows UTF-8 exports with a byte-order mark. The historical constants are 380 and 2,200 characters. The legacy formatter independently caps output at 2,000 characters, and the separate SQLite reference-note context has a 2,200-character budget. Windows DPAPI migration/reopen and temporary preferences passed. Inspect/delete for legacy memory remains deferred. |
| Briefing, monitoring and proactive mode | WORKING_WITH_LIMITATIONS | Startup uses the desktop context, `system_status` returns aggregates and the notification-only monitor uses sustained thresholds. Fixtures cover briefing reconnect and cooldown. Native notifications, physical telemetry and long-running timing remain pending. |
| Legacy controls and other platforms | DISABLED_FOR_SECURITY / DEFERRED | Global keyboard/mouse, power/registry controls, process termination, game updater, runtime installer, automatic scheduling and arbitrary command execution retain their security restrictions. Full Linux integration, alternate local LLM, legacy STT/TTS and dormant CMR remain deferred. |

[Phase 3 dependency checks](FEATURE_DEPENDENCY_MATRIX.md#phase-3-dependency-checks) · [Release acceptance](TEST_PLAN.md#phase-3-acceptance)

## Phase 4 release dispositions

| Feature | Status | Current evidence |
|---|---|---|
| Project-local Windows install, readiness and reversible environment removal | VERIFIED_WORKING | Clean and repeat locked wheel install, missing/changed-lock refusal and restoration passed in a temporary Windows checkout. Launching the HUD from the installed runtime passed with synthetic input. |
| Native HUD and reminders | WORKING_WITH_LIMITATIONS | Real Windows WebEngine showed the local HUD, forwarded an inert command and restored a reminder in a second process. Extended visible operation, accessibility and crash recovery remain unverified. |
| Dashboard status, auth and pairing | VERIFIED_WORKING | Real Windows Edge loopback and synthetic HTTP/WS, queue and independent fan-out tests passed. Actual LAN peer behavior is outside this verified scope. |
| Provider, media, native Windows effects and phone | BLOCKED | Existing mock evidence remains valid. A live Gemini trial, real mic/camera/wake behavior, target-phone trust/audio, and controlled launch, volume, link and message-draft handoffs remain required. |
| Generated execution and broad legacy controls | DISABLED_FOR_SECURITY | Workspace source generation remains inert. No approved isolated runner is available for generated execution. |
| Linux desktop, local inference and hosted checks | DEFERRED / IMPLEMENTED_NOT_VERIFIED | Linux shared-core CI is configured. Hosted execution has no new Phase 4 evidence. The Linux desktop adapter and local inference stay deferred. |
