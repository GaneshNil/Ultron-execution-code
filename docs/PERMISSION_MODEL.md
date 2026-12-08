# Phase 1 permissions

The exact tool names, string fields, timeout and descriptions live in `core/tools.py::OPERATIONS`. Declarations are generated from that table. Unknown names, unknown fields, unsupported values and missing scopes fail closed. Unsupported legacy entry points fail before reaching their original handlers.

| Risk | Active authority and scope |
|---|---|
| R0 | Desktop model may read aggregate CPU, RAM, uptime and process count. Background measurement cannot terminate processes. |
| R1 | Fixed Calculator/Notepad launches and one-step volume operations. Native permission setting can allow these for the run. |
| R2 | New inert workspace files and reviewed memory changes. Existing memory value and new arguments are available in the preview. HUD controls pairing, sharing scopes, promotion and trash. |
| R3 | Browser destinations and search terms, WhatsApp drafts, document contents sent to Gemini, capture and file transfers. Native user action or exact local confirmation is required. Final message sending stays in the messaging application. |
| R4 | Arbitrary shell, generated programs, package installation from tools, shutdown, broad destructive storage operations and security changes are unavailable. |

Model approvals expire after 45 seconds, are consumed on attempted use and are invalidated by session teardown and emergency stop. Read approvals bind the selected bytes by SHA-256. Workspace rows are namespaced and case-insensitive. Draft APIs retain earlier public names as compatibility aliases. The native Workspace picker lists files without putting the entire file inventory into a Gemini conversation.

The desktop Command box can run exact typed commands such as `open calculator`, `open notepad`, `volume up`, `volume down`, `mute volume`, `open wikipedia`, `search Google for AI news today` and `search YouTube for Python tutorials`. These commands use the native policy and Windows adapters. Explicit search terms go directly to the named site through the default browser. Spoken requests and text interpreted by Gemini continue to use the model approval rules.

Phone capability selection occurs in the native pairing dialog. Status, chat, microphone and files have distinct checks. Pending uploads bind device, digest, byte count and filename, with a post-dialog session check. Revocation invalidates proofs, sockets and pending provider input. Emergency stop latches until restart, cancels Live and phone work, invalidates grants and closes capture. A launched application, transmitted frame, committed write or accepted external handoff may already have taken effect. A timeout does not undo a Windows handoff.

Audit records contain timestamp, correlation ID, source, fixed operation, risk and outcome. On Windows, the application keeps the active 256 KiB file and up to two rotated copies under the private application directory. The retention limit is size-based. Conversation text appears in the appropriate device UI. Filenames, tool arguments, PINs, secrets and media are excluded from security logs.

## Phase 2 registry contract

Each static operation records its input fields, output schema, source, risk, dependencies, optional native capability and resource owner, timeout, cancellation and audit behavior. The dispatcher adds result status and code. A native OS handoff reports the accepted handoff. The app cannot guarantee a later screen state or message send. The Windows platform adapter accepts the internal authority only after a policy claim. The app exposes no automatic extension loader. [Extension guide](EXTENSION_DEVELOPMENT_GUIDE.md)

### Deadline and native permit handling

A queued request can be revoked before claim. A claimed worker checks stop and deadline before its protected effect. The dispatcher reports indeterminate results for a timed-out mutation that has started. Overlapping model mutations are denied until the worker settles, while read-only status remains available. The audit correlates the deadline and the worker's final result. A dependency's own timeout has a separate failure classification.

The native executor and permit are bound to the Policy instance. The permit matches the approved action and value and becomes unusable when its worker finishes. The process still assumes trusted application code. For the dashboard, a zero-byte upload follows the same file limits, local review, content digest and device namespace as any other approved file.
