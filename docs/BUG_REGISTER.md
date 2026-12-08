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
