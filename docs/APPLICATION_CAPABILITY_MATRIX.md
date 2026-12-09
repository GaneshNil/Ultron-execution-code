# Application capability matrix

Measured on the Windows development PC on 2026-12-09. Capability checks run locally. Installation and the ability to perform an operation are separate fields in the registry.

| Application or group | Observed registration | Supported operation and evidence | Classification |
| --- | --- | --- | --- |
| Calculator | Windows packaged app | Open the exact registered app or reuse its visible window. Verified on this PC with the real Shell and Windows window manager. | VERIFIED_WORKING |
| Notepad, Paint | Windows packaged apps | Exact registered package IDs matched. Both share the tested packaged launch adapter. Individual launches were not exercised. | PARTIALLY_IMPLEMENTED |
| VS Code, Antigravity IDE | Verified registered editor executables | VS Code opened the selected synthetic project. Ultron verified the existing Antigravity IDE window. | Verified for these operations |
| Brave, WhatsApp, ChatGPT, File Explorer | Registered desktop or packaged apps | All four passed visible-window checks through the desktop command pipeline. | Verified for these operations |
| Microsoft Word, Excel, PowerPoint, Edge | Registered desktop executables | Registered identities and expected executable locations matched. Argument-free handoff is covered by fixture tests. Individual apps were not opened. | PARTIALLY_IMPLEMENTED |
| Codex CLI | Executable resolved from its registered Store package | Identified locally as a coding-agent candidate. The coding task adapter separately checks the sandbox before a requested delegation. Inventory leaves authentication unknown. | PARTIALLY_IMPLEMENTED |
| Antigravity CLI, OpenCode CLI | Neither executable found on the configured PATH | Unavailable for CLI delegation on the measured installation. | BLOCKED |
| Remaining Shell registrations | Other installed entries | Package family identity and vetted ordinary executable targets determine eligibility. Shortcut arguments are discarded. | VERIFIED_WORKING for discovery |

## Discovery and selection

Windows Shell AppsFolder supplies current-user Start and packaged application registrations. Discovery reads app name and registration ID. For a recognized desktop adapter it also checks the registered target against ordinary local files in supported install directories. User-specific path-like IDs are hashed. The registry resolves the Store Codex binary, supported IDE launchers and an explicit Codex executable setting. No authentication files are read. The registry is rebuilt for each discovery and again before launch. A desktop target's path, file identity, size and modification time are bound to the launch preview.

Exact names, IDs and the documented VS Code, Antigravity and Edge aliases can be selected. Capability-based selection filters by installed interface and operation. A user-selected eligible app wins. Ambiguous names, multiple capable candidates and unsupported operations require a choice or report an error. The adapter has one desktop operation, opening an app and locating its matching visible window. Per-app CLI workflows use their own adapters and verification.

## Verification and measurements

The remediation run found 107 entries including three CLI records. Of these entries, 54 passed the launch-adapter checks. Earlier measurements below describe the original snapshot. Three discovery samples took 730, 672 and 542 ms. One thousand warm VS Code name resolutions took 11 ms. Measurements cover this local PC and are not release thresholds.

Calculator's initial activation took approximately one second including a fresh registry lookup. During testing, Windows moved its surface from a cloaked startup window to a visible child of ApplicationFrameHost. The verifier now rejects cloaked top-level windows and checks package identity through visible children of a visible application frame. Final back-to-back requests found the existing Calculator window in 654 and 625 ms. Classic apps use an exact executable path match. These checks read process identity and window visibility without capturing window titles, private documents or screen pixels.

Run `python -m pytest -q tests/test_app_catalog.py` from the repository for fixture tests covering duplicate registrations, missing apps, removed or changed executables, ambiguous routes, early cancellation, one-shot activation, visibility and an unverified handoff. An accepted launch that produces no matching window within five seconds raises an explicit uncertainty result so dependent work can stop.

## Limits

Discovered local installation and executable presence do not establish subscription entitlement, model availability, login, memory requirements or ability to accept a coding prompt. Those fields remain unknown until the task-specific adapter verifies them. A visible window establishes that the selected app is present on the current desktop. It does not establish foreground focus or completion of work inside the app. Other desktops, elevated or protected interfaces, custom install locations and unsupported interfaces can produce an unavailable result. The catalogue uses no continuous monitoring service or background subprocess.
