# Windows workflow execution and recovery

## Decision

Keep Gemini Live as the conversational planner. It proposes a dependency graph in a function call. A local parser accepts at most twelve steps from a closed vocabulary. It rejects unknown fields, invalid names, duplicate outputs, missing dependencies and cycles before starting work. The native controller binds project labels to folders selected by the user, resolves eligible installed apps, and shows each operation, argument, dependency, destination and verification criterion. Only a locally approved plan can reserve the desktop mutation slot.

This extends the existing asyncio loop, native permission boundary and protected SQLite Workspace. It requires no additional agent framework, database service or background listener. One active plan per desktop instance also keeps resource ownership and shutdown inspectable. The phone connection retains its own separate, tool-free model session.

The native low-risk permission setting can authorize plans consisting solely of verified registered Calculator and Notepad launches. Every other plan requires a native plan preview and approval.

## Execution and resource ownership

| Operation | Interface | Resource and verification |
| --- | --- | --- |
| Inspect project | Fixed local metadata inspector | A user-selected ordinary Git root and a fixed list of top-level build manifests. No project code runs. |
| Coding task | Capability-selected coding adapter | Selected checkout, installed agent and sandbox. Existing failures must turn green for repairs; the worker records local change and test evidence. |
| Independent review | Reserved read-only capability | Reports blocked until a verified read-only reviewer is available. No write-enabled fallback. |
| Open app | Windows Shell or a registered executable | Exclusive foreground reservation. Recheck registered identity and verify a corresponding visible window. |
| Research topic | Fixed HTTPS GET to English Wikipedia | Sends only the approved article title, with a bounded response and a source URL. One retry for transient network/service errors. |
| Write report / make slides | Private Workspace | Create a unique text, Markdown or printable HTML file. Compare bytes after saving and report the SHA-256 digest. Escape all slide content. |

Ready steps run in proposal order up to the local concurrency limit. Priority comes from the order of simultaneously eligible steps. A predecessor must complete verification before its normal dependents run. A separately approved failure report can receive predecessor state labels after failure. It receives no error text. An unselected failure branch is skipped. Dependency content can enter document bodies only. It cannot supply an executable, project, new action, permission, recipient or follow-up prompt.

Foreground operations share one reservation. Exact or nested project roots share pairwise locks. Output names use case-insensitive locks. Two independent roots or documents can run together. The existing permission engine rejects conflicting single-operation mutations during the workflow. A worker thread retains its reservation until its OS call returns, including during repeated cancellation. Registered app launch verifies identities immediately before activation. APIs with uncertain effects are never automatically replayed.

The default cap is two steps. Set `ULTRON_WORKFLOW_WORKERS=1` for serial operation. Below 3 GiB available memory or at 85% or higher sampled CPU utilization, admission drops to one. Running tasks finish or respond to cancellation. The cap and thresholds are conservative defaults; two simultaneous real coding workers could not be profiled on this host.

## State, disclosure and recovery

The native Workflow panel displays the current objective, statuses and bounded verification details. Pause holds the next step. Cancel signals active children; a completed file or launched application may remain. Emergency stop prevents new effects and tears down owned jobs. Closing an approved Gemini session cancels its remaining work. Current approval does not transfer to a reconnected session.

The local journal checkpoints intent before dispatch and results after execution. The twelve most recent workflow records retain operation names, state and attempt counts under the existing Windows user-only Workspace ACL. Project paths, objective text, article contents, screenshots and worker reports stay out of this journal. After a restart, unfinished steps display as interrupted or cancelled. The user checks any existing effects and approves a new plan. Previously created immutable filenames prevent duplicate writes.

An authorized paired status socket receives only a state and two integer counts. It cannot start or cancel a plan. The approved Gemini desktop session receives terminal status and the count of verified steps. Detailed results appear in the native desktop panel. Window text follows a separate native preview and an active-session check. The screen adapter operates only on supported Notepad controls. A credential-like text filter complements target identity and user review and cannot identify every sensitive string.

## Extending an adapter

Declare the exact operation schema and deterministic success criterion in `core/workflows.py`. Bind a stable target, data destination, preview, risk and resource keys in `core/workflow_actions.py`. Put platform-specific behavior behind an adapter. Validate at the effect boundary, impose deadlines, verify the observed result, and distinguish missing capability, partial effect and failure. Add tests for consent, stale identity, cancellation, hostile input and real success on a disposable target. A launcher, model response or exit code by itself cannot certify arbitrary task completion.

The parser and scheduler are portable Python. A Fedora implementation would need equivalent user-only storage, app inventory, window observation, desktop authority and a verified process sandbox before advertising those operations.
