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
