# Phase 1 permissions

The exact tool names, string fields, timeout and descriptions live in `core/policy.py::OPERATIONS`. Declarations are generated from that table. Unknown names, unknown fields, unsupported values and missing scopes fail closed. Unsupported legacy entry points fail before reaching their original handlers.

| Risk | Active authority and scope |
|---|---|
| R0 | Desktop model may read aggregate CPU, RAM, uptime and process count. Background measurement cannot terminate processes. |
| R1 | Fixed Calculator/Notepad launches and one-step volume operations. Native permission setting can allow these for the run. |
| R2 | New inert workspace files and reviewed memory changes. Existing memory value and new arguments are available in the preview. HUD controls pairing, sharing scopes, promotion and trash. |
| R3 | Browser destinations and search terms, WhatsApp drafts, document contents sent to Gemini, capture and file transfers. Native user action or exact local confirmation is required. Final message sending stays in the messaging application. |
| R4 | Arbitrary shell, generated programs, package installation from tools, shutdown, broad destructive storage operations and security changes are unavailable. |

Model approvals expire after 45 seconds, are consumed on attempted use and are invalidated by session teardown and emergency stop. Read approvals bind the selected bytes by SHA-256. Workspace rows are namespaced and case-insensitive. Draft APIs retain earlier public names as compatibility aliases. The native Workspace picker lists files without putting the entire file inventory into a Gemini conversation.

Phone capability selection occurs in the native pairing dialog. Status, chat, microphone and files have distinct checks. Pending uploads bind device, digest, byte count and filename, with a post-dialog session check. Revocation invalidates proofs, sockets and pending provider input. Emergency stop latches until restart, cancels Live and phone work, invalidates grants and closes capture. A launched application, transmitted frame, committed write or accepted external handoff may already have taken effect. A timeout does not undo a Windows handoff.

Audit records contain timestamp, correlation ID, source, fixed operation, risk and outcome. On Windows they rotate under the private application directory. Conversation text appears in the appropriate device UI. Filenames, tool arguments, PINs, secrets and media are excluded from security logs.

## Phase 2 registry contract

Each static operation records its input fields, output schema, source, risk, dependencies, optional native capability and resource owner, timeout, cancellation and audit behavior. The dispatcher adds result status and code. A native OS handoff reports the accepted handoff. The app cannot guarantee a later screen state or message send. The Windows platform adapter accepts the internal authority only after a policy claim. The app exposes no automatic extension loader. [Extension guide](EXTENSION_DEVELOPMENT_GUIDE.md)
