# ULTRON architecture

ULTRON is a Windows-first modular desktop application. At the Phase 1 review baseline, main.py held 826 lines covering composition, provider I/O, device buffers, authority, the ASGI listener and retry state. Phase 2 reduces main.py to 79 lines. The runtime owns desktop coordination, and dedicated modules own the provider, PCM streams, tool dispatch and dashboard lifecycle.

```mermaid
flowchart TD
    HUD["Native Qt HUD and local input"] --> Runtime["Desktop runtime"]
    Runtime --> Audio["Session-owned PCM queues and PortAudio"]
    Runtime --> Desktop["Gemini desktop session"]
    Runtime --> Services["Native management and listener lifecycle"]
    Desktop --> Dispatch["Tool dispatcher and static registry"]
    Dispatch --> Policy["Scoped policy and one-use approvals"]
    HUD --> Policy
    Policy --> Win["Fixed Windows adapter"]
    Policy --> Workspace["Private SQLite workspace"]
    Services --> Gateway["Loopback or authorized TLS dashboard"]
    Phone["Paired phone"] --> Gateway
    Gateway --> Remote["Separate tool-free Gemini phone session"]
    Gateway --> Workspace
    Runtime --> Memory["Desktop memory snapshot and validated preferences"]
    Policy --> Audit["Redacted rotating audit log"]
    Gateway --> Audit
```

## Ownership and dependency direction

- **Bootstrap** owns the single-instance handle, Qt and the engine thread. It initializes protected Windows audit storage before the runtime. The workspace closes after the engine loop and its executor settle.
- **Runtime** owns the desktop Live task group, monitor and native submissions. It binds sends to the current session. Stop latches policy, invalidates grants, cancels tasks and releases the listener. The engine instance is single-use after stop.
- **Audio** owns bounded microphone and playback queues per session. Hardware bindings load lazily, device callbacks cross to the engine loop, and playback waits for a started native write before closing the stream. Long driver stalls can outlast the GUI join deadline.
- **Desktop services** serialize listener swaps and TLS rotation. A candidate listener must start before the old one is retired. HTTP and WebSocket authority, rates, scopes, device expiry, and file-approval behavior remain in dashboard/server.py.
- **Tools** expose static declarations to the desktop provider. Policy owns validation, expiry, review, claim, in-flight mutation tracking and correlated audit. Files are scoped by workspace namespace and digest. Windows handoffs require approved actions and a supported capability. The adapter opens fixed apps, volume controls or a fixed destination with encoded parameters.
- **Providers** expose separate desktop and phone entry points. A phone gets no desktop context, declarations, session reference or credentials from the desktop state. The API key remains in the provider adapter. Legacy local providers and unrestricted adapters remain disabled.
- **Data** remains in the existing preferences, legacy memory, browser local storage and private workspace. Read-side alias normalization and a consistent SQLite read snapshot require no file rewrite. [Migration guide](MIGRATION_GUIDE.md)

Windows-specific facilities include pywin32 namespaced instance ownership, NTFS ACL and reparse handling, DPAPI and msvcrt locks, Win32 application/volume handoff, Windows shell HTTPS associations, Qt screen/camera, and Windows batch/venv setup. System metrics use psutil. Qt capture remains native, locally previewed and outside model tool authority. Arbitrary windows, mouse, keyboard, process mutation and settings remain outside the implemented adapter contract.

[Trust boundaries](THREAT_MODEL.md) · [Permissions](PERMISSION_MODEL.md) · [Architecture decision](adr/0001-modular-runtime.md)

## Release validation boundaries

The Windows HUD uses a private profile for native reminders. Qt closes the profile after the engine worker stops on normal shutdown. Its local asset allowlist remains at the page's request boundary. The phone browser retains its own origin-local store. Device status uses bounded fan-out with a fresh authorization check for each active socket. Installer and launcher readiness share a project-local OS lock and fingerprint the same copied requirements bytes. [HUD profile decision](adr/0002-windows-hud-profile.md) · [Platform acceptance](RELEASE_READINESS_REPORT.md)
