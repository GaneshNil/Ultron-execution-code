# ULTRON Windows release readiness

**NOT READY for stable release.** Controlled local Windows testing passed the automated, setup, native HUD and loopback browser gates. Stable release requires authorized real hardware, provider and LAN verification, plus a distribution decision.

| Gate | Evidence and disposition |
|---|---|
| Security | Windows fixtures passed DPAPI, ACL, scoped storage, TLS-material reopening and mutex checks. Synthetic tests covered auth, revocation, review binding, cancellation and guard paths. Source checks found no matched current credential marker. Historical keys require trust retirement and real phone TLS remains open. |
| Windows functionality | Clean and repeat installation, changed-lock refusal, reversible removal, native HUD startup and reminder persistence passed. Physical microphones/cameras, wake handoff, visible accessibility, native OS actions and phone audio are unverified. |
| Gemini Live | Primary integration and existing default model are retained. Mock SDK/transport tests cover failure classes, retry, duplicates and reconnect. A user-authorized live credential, test content and billing limit are required. Verify cancellation during a native approval and qualify the replacement model. |
| Performance | Eight-client synthetic status median improved from 129.05 to 16.47 ms. Short Windows HUD runs establish a baseline. Real provider latency, long-session resources and battery are open. |
| Engineering and distribution | Local tests, coverage, lint, dependency checks and source ZIP verification passed. Workflow revisions are pinned. Hosted CI and redistribution terms remain unverified. Selecting a project license and publishing require owner approval. |

[Security audit](SECURITY_AUDIT_REPORT.md) · [Windows procedures](WINDOWS_SETUP.md) · [Performance report](PERFORMANCE_REPORT.md)

## Evidence-based assessment

The original 7.2/10 was a static review. Its weights, acceptance coverage and reproducible benchmarks are unavailable, so the two scores are non-comparable. These ratings describe the current engineering evidence. They do not confer release approval.

The same rubric applies to each category. A score of 0 means absent or unsupported evidence. A 5 reflects a partial implementation or fixtures with major gaps. A 7 reflects implemented controls and passing scoped checks. A 9 requires the relevant real acceptance and measured behavior. A 10 requires complete repeated verification in the intended supported environment. The uncertainty bands are engineering judgments.

| Category | Weight | Score / 10 | Evidence and uncertainty |
|---|---:|---:|---|
| Security | 15% | 7 | Scoped enforcement and native storage verified locally. Live trust and cancellation gaps. ±1 |
| Reliability | 13% | 7 | Regression, retry, setup recovery and session fixtures passed. Extended lifecycle open. ±1 |
| Architecture | 8% | 8 | Separate owners for desktop, provider, policy, workspace and gateway. ±1 |
| Code quality | 7% | 7 | Lint and documented typed boundaries. Legacy source remains quarantined. ±1 |
| Feature completeness | 8% | 6 | Supported scope present with multiple restricted or unverified paths. ±1 |
| AI integration | 8% | 6 | Locked Gemini adapter and meaningful mocked checks. Real credentials, service and model trial open. ±2 |
| Performance | 7% | 6 | Repeated local fan-out and short HUD measurements. Physical latency and battery open. ±2 |
| Testing | 10% | 8 | Windows tests, actual browser/HUD/installation, fixture coverage and repeatable commands. ±1 |
| Extensibility | 5% | 7 | Static tool registry, provider and platform contracts. Extension execution remains restricted. ±1 |
| Maintainability | 5% | 7 | Locks, handovers, recovery and modular source. Hosted evidence open. ±1 |
| Windows compatibility | 10% | 7 | Native setup, storage, mutex and HUD verified on this host. Physical features and real handoffs open. ±1 |
| Future cross-platform readiness | 4% | 5 | Shared core fixtures and Linux CI definition. Native KDE/Wayland facilities deferred. ±1 |

**Weighted result 6.9/10.** The weighted judgmental band is approximately 5.7–8.0. The release decision follows the gates above.

[Final handover](PHASE_04_HANDOVER.md) · [Known bugs and limitations](BUG_REGISTER.md#phase-4-release-validation)
