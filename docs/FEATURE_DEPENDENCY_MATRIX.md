# Feature dependencies and reverse interactions

| Producer | Direct dependencies | Reverse interactions tested or pending |
|---|---|---|
| Desktop Live and model tools | Native approval authority, current session, operation registry, DPAPI/environment | Session replacement, emergency cancellation and direct-call rejection tested with synthetic provider. |
| Dashboard pairing and reconnect | Local issuer, entropy, monotonic clock, same-origin frontend | Restore, revocation, expiry, cookie-only misuse, socket close and repeated failed PINs tested. |
| Phone microphone and chat | Capability, private provider session, capture/playback browser APIs | Device worker cancellation, fragmented replies, clean stream end and state reset. Real audio hardware pending. |
| Workspace and AI review | NTFS protected directory, SQLite, typed names, quotas, digest checks | Upload → native promotion → approved AI read, trash/restore and stale approvals. NTFS acceptance pending. |
| Network changes | Uvicorn, selected interface, TLS bundle, DPAPI, native HUD | Listener startup failure preserves previous device service. Mobile trust and Windows rebind pending. |
| Telemetry and privacy | psutil, Qt signals, desktop state → scoped status sockets | Threshold recovery and cooldown, telemetry filtering and HUD state updates. Real device indicators pending. |
| Setup and wake | Windows Python, hashed wheel lock, project venv, per-user instance guard | Headless consent denial, disabled legacy installer. Native batch and microphone trial pending. |

## Phase 2 dependency changes

| Consumer | Dependency | Reverse interaction |
|---|---|---|
| Qt HUD | Runtime submission and status methods | Reentrant management is refused while the Qt event loop continues processing. Stop cancels active runtime submissions. |
| Desktop runtime | LiveProvider, SessionAudio, DesktopServices and MemoryReader | Current desktop session owns its provider and PCM queues. EOF clears the session and revokes pending approvals. |
| Paired phone | Dashboard capabilities and separate LiveProvider.phone entry | Active device revocation cancels its job and closes sockets. Provider phone config has no tool declarations or desktop context. |
| Tool dispatcher | Static catalogue, Policy, workspace and guarded desktop platform | Approval, expiry, exact argument/resource binding and cancellation still govern the same operations. |
| Windows launcher | Installer readiness marker, isolated Python and hashed runtime lock | Failed package installation or a changed lock disables launcher readiness until setup completes. |
| Local development | Hash-locked Python test group | Linux tests run without native Windows libraries or paid provider calls. Native Windows and physical phone checks are separate. |

### Phase 2 review interaction

Policy now owns each dispatched worker's deadline, cancellation signal and mutating reservation. The native and SQLite adapters check the signal before an effect. The dispatcher can return an indeterminate result while Policy retains the claimed worker, and it uses the same audit ID after settlement. Provider reconnect and stop invalidate outstanding claims. Dashboard scopes, file quotas and device revocation remain independently enforced. [Test evidence](TEST_REPORT.md#phase-2-independent-review)

## Phase 3 dependency checks

| Boundary | Direct effect and reverse check | Evidence |
|---|---|---|
| QR/PIN and scopes ↔ dashboard WebSockets, uploads and command ingress | Authenticated devices keep independent workers. Revocation cancels the worker and reconnect requires current proof and capability. Microphone disconnect ends only the active stream and keeps accepted chat order. | ASGI pairing, expiry, revocation, malformed frames, queue and transfer tests. Actual Edge reconnect on loopback. |
| Desktop and phone PCM ↔ Gemini, wake, tools and HUD | Both Live session types end started audio streams. Only the native capture owner holds the Windows mutex. A tool pause cannot drop a mic stream-end event. The phone provider stays tool-free. | Native mutex, offscreen Qt, fake PCM and separate provider-config tests. Device switching and physical indicators are pending. |
| Gemini reconnect ↔ briefing, tool policy and credential state | Invalid key stops automatic connection attempts while the HUD waits for reconfiguration. Model errors and throttling choose their existing retry paths. Reconnect cannot restore expired authority or replay a previously issued tool ID. The briefing remains eligible if cancelled before the send. | Provider handshake, tool, briefing and integration tests. Live reconnect timing remains pending. |
| Policy ↔ browser handoffs, messaging drafts, file/document tools and developer drafts | Review and resource identity remain enforced at dispatch and again before effects. A workspace draft never starts an interpreter. Losing a phone device cannot grant access to desktop content. | Policy, synthetic Windows adapter and workspace integration tests. Actual host handoffs remain pending. |
| Stored data ↔ settings, reminders, startup and API credentials | Scope and storage formats carry forward. A corrupt reminder list leaves dashboard pairing and commands usable. A completed reminder stays completed after reload. Windows DPAPI and SQLite fixture checks remain independent of browser storage. | Node, Edge, native Windows and Python data tests. Native clock/time-zone and multi-tab reminder behavior remain pending. |
| Windows environment ↔ app launch, capture, storage and audio | Native mutex and private-file checks passed with temporary fixtures. Qt and synthetic Win32 approval checks exercised the platform interface. | Real UI focus, camera, mic, audio, process/telemetry and desktop handoffs remain pending. |
| Network and setup ↔ provider, dashboard TLS, installer and browser | Local Edge binds to a loopback test listener. Native private TLS assets reopen under Windows. Simulated installation checks the hashed lock and launch marker. | TLS trust on the intended phone, real Gemini, Windows setup/rollback and hosted CI remain pending. |
| Monitoring ↔ foreground notices and lifecycle | System telemetry remains aggregate and throttled. Tests cover cooldown, notification filtering and repeated stop. | Physical desktop notifications and long-running proactive timing remain pending. |

## Phase 4 validation

| Boundary | Verified interaction | Outstanding interaction |
|---|---|---|
| Installer ↔ launchers, wheel lock and existing environments | Clean/repeat install, one setup at a time, changed-lock refusal, move/restore and normal readiness. | Running instances must close before maintenance. Test offline deployment only if it becomes a supported distribution mode. |
| HUD ↔ Windows profile, local data, state and shutdown | Actual offscreen WebEngine renders the local page, forwards an inert command and restores a synthetic reminder across process restart. Profile stays in existing private application storage. | Interactive accessibility, crash recovery and visible GPU behavior. |
| Dashboard ↔ paired sockets, monitor and revocation | Independent synthetic delivery, handled socket close and unchanged route/WS checks. Real Edge loopback reconnect. | Actual phone TLS/WSS trust, audio and sessions under real load. |
| CI ↔ source layout, dependency locks and package | Commit pin validation, advisory query, dependency consistency and repeated byte-for-byte in-memory source package. | Hosted runner verification, approved license and distribution terms. |
