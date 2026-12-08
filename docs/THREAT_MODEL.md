# Phase 1 threat model

Assets include provider keys, pairing material, conversation and memory, images/audio, documents, the user's Windows session, installed protections and unsaved work. A standard-user account and an untampered installation are prerequisites. Arbitrary Python already running as the same user can read process memory or invoke OS APIs directly. Python object identity mediates application calls and does not isolate mutually hostile plugins.

| Actor and trust crossing | Baseline likelihood / impact | Implemented control and remaining exposure |
|---|---|---|
| Unpaired LAN client or hostile web origin → dashboard | High / critical | Loopback default, private bind and exact peer, strict host/origin, TLS, one-time challenge, session proof, rate limits. NAT/forwarding and trust provisioning require deployment review. |
| Paired phone → desktop conversation or another device | High / high | Per-device scopes, separate provider connections, owned files, local transfer approval, active socket and worker revocation. A stolen cookie plus proof lasts until expiry/revocation. |
| Website, uploaded document or model → OS | High / critical | No arbitrary host execution. Fixed destinations and typed operations, expiring previews, single-use grants, immutable arguments and read digests. User can still approve sensitive data. |
| Untrusted files → filesystem or document parser | High / high | Logical filenames, immutable inserts, bounded counts/bytes, explicit promotion, native-only trash and purge. UTF-8 previews and opaque binary downloads. |
| Local user or dependency → secrets and history | Medium / high | Per-user DPAPI, protected directory ACL, no plaintext backup, bounded redacted audit. Existing backups and previous release identities require rotation. |
| Setup, generated projects or background jobs → host | High / critical | Wheel hashes, manual project-local install, blocked host runs, notification-only monitoring. Packages and OS handoffs retain authority within the user account. |
| Workload flood or abandoned sessions → availability/cost | Medium / high | Bounded input, queues, session count and timeouts, request budgets, device revocation. Paired Gemini sessions can incur usage. |

## Phase 4 boundaries

- The native HUD restricts requests to its local HTML and script. Its persistent Windows profile inherits private user-directory access controls and uses memory-only HTTP cache and cookies. Local reminder data remains sensitive user data. Device permissions and real camera/mic behavior require native acceptance.
- The installer assumes a reviewed checkout and a standard Windows account. Its OS lock coordinates cooperating setup and launch checks. The same immutable requirements bytes drive install and readiness. Python packages and already-running processes retain the user's OS authority.
- Dashboard status delivery is concurrent only across the bounded paired device set. Each send rechecks the device, status scope and active socket. Already handed-off output may finish. Existing session and review rules still govern commands and transfers.
- The current source scan and ZIP verification apply to the reviewed working distribution. Historical Git objects, external copies and secrets outside its tested patterns require independent assessment. The license and redistribution decision is still open.
