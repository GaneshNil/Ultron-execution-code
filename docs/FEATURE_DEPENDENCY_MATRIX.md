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
