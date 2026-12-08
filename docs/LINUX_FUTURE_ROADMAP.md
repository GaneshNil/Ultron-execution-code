# Future Linux desktop work

The Linux shared core runs provider contracts, policy, SQLite, TLS and ASGI fixtures today. A Linux desktop adapter is deferred. The current Windows contract covers fixed app launch, volume and approved links. Use the same authority and explicit capabilities when adding OS functions.

A future implementation should first establish a protected credential/storage backend and capability detection for the installed session. Validate application identity and launch destinations. Treat Wayland screen capture, global input and devices as permissioned desktop capabilities. Use supported portal and audio interfaces only after their contracts and UX are tested. Preserve ordinary-user operation, scoped phone authority, revocation and fail-closed results. Keep D-Bus, KDE, PipeWire integration and local-provider work outside Phase 2. The existing shared tests should remain runnable without a desktop service.

| Capability | Windows today | Future Linux acceptance |
|---|---|---|
| Storage and credentials | NTFS user-only directory and DPAPI | Select and verify a session-aware private credential backend, ordinary-user storage and migration. |
| Window and link handoff | Fixed Win32 actions and approved HTTPS destinations | Validate fixed application identity and approved links through the desktop. Evaluate D-Bus behavior under KDE without broad input authority. |
| Capture and audio | Native Qt preview and PortAudio capture | Validate KDE portals and PipeWire under Wayland, including denial, on-screen indicators and revocation. |
| Shared tests and release | Windows full suite and native fixtures | Run the portable CI lock first. Add native Linux tests when each platform capability is implemented. |

Phase 4 changed the shared package gate and Windows profile. The Linux desktop adapter and local inference remain deferred.
