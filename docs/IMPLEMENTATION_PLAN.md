# Phase 2 implementation plan and checkpoints

| Increment | Acceptance and dependency impact | Evidence |
|---|---|---|
| Verify Phase 1 contracts | Exercise authorization, pairing, expiry, revoke, uploads and inert generated files before moving code. | Baseline 61 tests passed with four Windows skips. |
| Extract registry and guarded native actions | Existing names and validation stay stable. Handlers require a valid claim and native capabilities. | Targeted policy and distribution regressions passed. |
| Separate provider, audio and dashboard work | Fresh desktop/phone sessions, bounded buffers, listener rollback, lifecycle ownership and permission teardown. | Existing full suite and fake provider, audio, lifecycle, socket, and desktop round-trip tests. |
| Reproducible setup and CI | Explicit wheel install and lock verification. Use clean Linux CPython 3.11, local browser and offscreen Qt. | Recorded local runs, parsed workflow and OSV check. |
| Native release acceptance | Ordinary-user Windows install/rollback, phone TLS and audio, capture, real provider and OS handoff. | Phase 4 verified setup, rollback and local HUD restart. Physical devices, actual phone TLS, live Gemini and OS handoffs remain open. |

Use the Phase 4 gate list for release acceptance. Complete approved device and provider trials, verify the hosted checks, then reassess distribution with the owner. [Final checklist](TEST_PLAN.md#phase-4-release-gates)

Each increment is reversible in source. Linux UI integration, automatic plugins, remote tool workflows and generated execution are outside this phase. [Handover](PHASE_02_HANDOVER.md)
