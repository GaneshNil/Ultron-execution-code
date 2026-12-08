# Phase 2 handover

**The Phase 2 review fixes pass the portable gate. Privileged release and Phase 3 promotion remain NO-GO.** The initial Phase 1 handover carried native acceptance blockers. The Phase 2 entry conditions allowed safe foundation work under those restrictions. Existing legacy guards remained in place and no unsupported capability was activated.

Start revision `d7a17aabe24f42e8ee1d5ac4cd0369aae5279d2e`. Main implementation `473862a`. The original Phase 2 handover is `d1a135d`. The independent-review fixes are `da02473`. The following documentation commit records the review verdict. Use `git diff d7a17aa..codex/phase-02-architecture` for the full handover. The branch is local.

## Implementation and compatibility

- Main.py is 79 lines, down from 826. Qt composition, Gemini SDK connection, session audio, static tools, managed dashboard and desktop state now have explicit owners.
- Existing tool names and scoped permissions remain. Tool replies preserve result and add status and code. Phone sessions continue to omit desktop context and tools. Stops revoke pending grants and cancel owned work.
- Windows actions use a narrow capabilities contract. Scope is fixed app launch, single-step volume and allowlisted HTTPS links. Existing unsupported keyboard, mouse, power, process and generated execution paths stay behind their security restrictions. Operational lifecycle failures are redacted.
- The Windows runtime lock is unchanged. Setup requires Windows x64 CPython 3.11 and writes the launch marker after hashed install and dependency validation. Stored preferences, memory and workspace schema are unchanged. Legacy assistant aliases normalize in the runtime view. [Architecture](ARCHITECTURE.md) · [Migration](MIGRATION_GUIDE.md) · [Rollback](ROLLBACK_GUIDE.md)

## Evidence and outstanding release requirements

- The timeout review reproduced a late synthetic side effect in the original dispatcher. The fix revokes queued work, tracks an active mutation until settlement, rejects overlapping mutations and reports an indeterminate outcome with a request ID when a worker has already started. The Windows adapter uses Policy-bound authority. [Review resolution](REVIEW_RESOLUTION_MATRIX.md#phase-2-independent-review)
- Clean Linux 3.11 produced 80 passes and 7 skips. Qt-enabled host regression produced 83 passes and 4 Windows skips. Both reported 57 passing subtests. The JavaScript suite and real loopback browser passed. Measured coverage was 75% for the shared suite and 89% for the security-focused group, above the enforced 70% and 82% thresholds. [Test report](TEST_REPORT.md#phase-2-independent-review)
- Keep release blocked until ordinary-user Windows validates DPAPI, NTFS ownership and ACLs, mutex, fixed OS handoffs and installation/rollback. A hosted elevated runner can skip the standard-user ACL check. Native HUD events, long driver stalls, microphone/capture and socket switching need acceptance on the target system.
- Verify TLS trust, revocation, reconnect, audio and capture on the intended phone and desktop. Obtain authorization before changing firewall or trust stores, sending real content to a provider or incurring charges.
- The current Gemini Live model is still configured. Google lists March 31, 2027 as its planned shutdown. Approve and run a compatibility trial before changing the model. Verify Linux/Windows hosted checks on an authorized run before treating them as release evidence. [Google model schedule](https://ai.google.dev/gemini-api/docs/deprecations#live-api-preview-models)
- The project has no tracked license. Owner approval is required to choose a license or distribute it. Review Qt and dependency notices as part of packaging. [Windows setup and attribution](WINDOWS_SETUP.md)
