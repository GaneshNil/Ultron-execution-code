# Phase 1 handover after independent review

**Privileged Windows release and Phase 2 progression are NO-GO.** The reviewed implementation is suitable for controlled native acceptance. The Linux suite establishes the application-level authorization, data isolation and failure behavior tested here. It cannot establish Windows storage protection, mobile trust installation or actual device behavior.

The clean starting revision was `c414b087614c33653c6d1a7aa57304e44592fac8`. Reviewed implementation commit **f466729** is on local branch **codex/phase-01-security**. The subsequent documentation commit records the verdict. Compare `c414b08..codex/phase-01-security` for the entire phase. No remote publication or history rewrite occurred.

## What changed

* The local HUD gates OS and sensitive data operations. Model-generated code is saved as inert drafts. Generic host execution, unrestricted automation, broad file access, automatic process termination and firewall modification are disabled.
* The paired dashboard has scoped sessions, one-time pairing, idle/absolute expiry, active revocation and separate phone conversations. Browser pairing and reconnect passed with a real local browser. Native approvals govern file promotion, external destinations and capture.
* The workspace supports bounded transfers, digest-bound reads, approved note updates and reversible trash. Windows credentials migrate under DPAPI. The two old TLS identities were removed from the distribution. LAN uses an explicitly trusted per-installation identity with a public certificate export and rotation workflow.
* All 23 numbered review items have a disposition, affected features and verification evidence. The review's missing reports have been supplied. [Review matrix](REVIEW_RESOLUTION_MATRIX.md) · [Implementation report](ENGINEERING_AUDIT_REPORT.md) · [Baseline bugs](BUG_REGISTER.md)

## Exit conditions

1. Run the native suite and smoke the locked installation on standard-user Windows 11. Verify DACL creation/reopen, elevated refusal, DPAPI recovery under contention, mutex and the fixed Windows actions. A synced/reparse-point checkout is restricted. Use ordinary local storage for validation.
2. Verify phone certificate import, fingerprint, HTTPS/WSS, session rotation, PC mic state, phone PCM and cancellation on the actual device. Confirm a failed LAN change preserves the active listener. Use an isolated private network with one explicitly selected peer.
3. Obtain approval before using real test-account credentials, sending audio/images to Gemini or incurring charges. Validate the configured Live model, hardware and exact native permission previews. Explicit approval is also required before any host firewall or trust-store change.
4. Keep legacy guards, remote/desktop context isolation, credential storage migration, one-shot approvals and scoped file handling enforced while completing these gates. Retire old distributed certificates and rotate any provider credential with a history of plaintext exposure. The current branch contains no generated host worker.

Rollback is local and reversible for source changes. Stop active sessions, retain protected data, restore a compatible hardened version and re-pair devices. Reverting to c414b08 restores known exploitable behavior and the old keys. Migration, backup implications, rotation and firewall rollback are documented in the security report. [Security report](SECURITY_AUDIT_REPORT.md) · [Feature status](FEATURE_STATUS_MATRIX.md) · [Actual tests](TEST_REPORT.md)
