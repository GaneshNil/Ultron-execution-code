# Baseline bug register

Evidence locations refer to c414b08. The static baseline tests inspect source and filenames. No vulnerable legacy executable was launched. Additional review findings, root causes, tests and dispositions have individual IDs in the review matrix.

| ID / severity | Baseline evidence, expected and actual behavior | Resolution and verification | Residual |
|---|---|---|---|
| B01 critical | dashboard/server.py:486 and :738 issued privileged tokens through public bootstrap or loopback socket. Pairing should precede access. | Explicit one-time native challenge, origin/host and session proof. Anonymous-route and socket regressions. | Mobile trust acceptance pending. |
| B02 high | dashboard/server.py:586 cleared remembered devices while existing tokens, sockets and jobs stayed authorized. | Revoke active sessions, close sockets, cancel worker and reject stale queued work. ASGI revoke/expiry tests. | Already delivered data cannot be recalled. |
| B03 critical | config/certs/jarvis.key and ultron.key were distributable private keys. dashboard/server.py:799 selected an all-interface listener and certificate presence determined transport. | Remove tracked identities, generate DPAPI-protected per-install identity, require TLS for explicit LAN. Distribution and TLS tests. | Old keys remain in historical commits and installations. |
| B04 critical | actions/desktop.py:87 executed generated Python. actions/dev_agent.py:227 and :283 installed and ran generated projects. actions/code_helper.py:197 ran host code. | Typed adapters, inert drafts and denied unrestricted entry points. Direct-import and model-dispatch tests. | Isolated execution worker deferred. |
| B05 high | main.py:447 accepted model parameters at privileged handlers. Remote data entered the desktop session at :836. | Exact approvals, resource digests and separate tool-free phone sessions. Mutation, replay, stop and injection tests. | Same-user process compromise outside application boundary. |
| B06 high | dashboard/server.py:658 opened a path after a collision check. actions/file_controller.py:470 and file_processor.py:708 exposed host filenames and archive processing. | Scoped quota-limited SQLite transfers, no automatic execution/extraction. Ownership, links, quota and trash tests. | Native DACL acceptance pending. |
| B07 high | actions/system_monitor.py:148 attempted process termination by name. Missing os import at the first PID lookup could crash monitoring. | Notification-only sustained alerts with recovery/cooldown. Monitor fixtures and static gate. | No termination facility offered. |
| B08 high | dashboard/server.py:100 requested firewall/elevation changes. ULTRON_SETUP.py:72 downloaded/extracted unpinned code. core/installer.py:68 offered runtime package installs. | No runtime firewall or install path. Explicit project-local hashed wheels. Source and dependency checks. | Windows installation trial pending. |
| B09 high | ui.py:129 and memory/config_manager.py:46 wrote live provider credentials in plaintext. | Verified DPAPI migration under lock and atomic replace. Dummy-key recovery tests. | Rotate credentials exposed in previous backups. |
| B10 high | ui.py enabled local-to-remote WebEngine access, dashboard HUD loaded third-party scripts, main.py:447 logged raw arguments. | Exact local HUD resources, restrictive script CSP, redacted audit. Browser test and private-marker assertions. | Real Windows Qt deployment pending. |

[Review findings and dispositions](REVIEW_RESOLUTION_MATRIX.md) · [Test commands and outcomes](TEST_REPORT.md)

## Phase 2 runtime defects

Evidence refers to the Phase 1 handover revision `d7a17aa`. Reproductions use inert responses, temporary files and simulated resources. The Phase 2 test report records the exact commands.

| ID / severity | Expected and baseline evidence | Resolution and test | Residual / status |
|---|---|---|---|
| P2-01 medium | End-of-stream should unwind the desktop task group. The outer loop in main.py:444 immediately reentered receive after an empty iterator. | Raise a connection failure on an empty receive iteration and clean up audio and permission state. Fake desktop round trip tests a tool response followed by EOF. | Real SDK disconnection behavior pending. Fixed in portable tests. |
| P2-02 medium | Playback should propagate cancellation and release the stream after any in-flight write. main.py:515 started the stream outside its cleanup block and caught CancelledError alongside RuntimeError. | Session-owned context and shielded write cleanup. Tests cover write failure, output bounds, interruption and session teardown. | Native audio driver stalls can exceed the desktop join deadline. |
| P2-03 medium | A failed install or changed runtime lock should prevent ordinary launch. Batch launchers only checked for the Python executable. | Lock fingerprint marker written after verified install and pip check. Tests cover failed install, changed lock and repeat invocation. | Native Windows install pending. |
| P2-04 medium | Listener and desktop UI submissions should have one lifecycle owner. main.py:177 and :646 split candidate adoption, rotation and shutdown across callers. | Serialize swaps, cancel candidate startup failures, retire old device authority, track UI submissions and latch emergency stop. Tests cover failed and successful swaps, partial startup and repeated stop. | Actual Windows bind/switch acceptance pending. |
| P2-05 low | The core should import without desktop/provider SDKs. main.py:11 loaded Qt, PortAudio and Gemini eagerly. | Bootstrap stays lazy and the provider and audio implementations load at their own boundary. Clean 3.11 import and fake dependency tests. | Fixed. |
| P2-06 release dependency | The configured preview Gemini model has a published March 31, 2027 shutdown date. | Centralized model selection and preserved the current model. Treat a provider-approved target-model trial as a release planning dependency. | Deferred pending authorized compatibility and service test. [Google deprecation notice](https://ai.google.dev/gemini-api/docs/deprecations#live-api-preview-models) |

### Phase 2 independent review follow-up

The independent review traced the late mutation to `d1a135d:core/tool_dispatch.py` where the deadline cancelled the await. Against that revision, an in-memory regression returned timeout before a deliberately delayed fixture wrote a row. The policy now tracks the worker through settlement and supplies a check immediately before built-in effects. Windows calls that have entered the OS retain an indeterminate outcome until they settle. The review also confirmed timeout misclassification, missing audit correlation, global authority and narrow quality gates. Individual evidence and dispositions are in the review matrix. [Phase 2 review findings](REVIEW_RESOLUTION_MATRIX.md#phase-2-independent-review)
