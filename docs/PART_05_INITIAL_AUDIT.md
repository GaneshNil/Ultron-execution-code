# Windows autonomy baseline and plan

The starting revision was `682ef3bc1ee30dfba530e900c24c0add579002d6` on `codex/phase-04-release-validation`. Part 5 uses `codex/part-05-workflows`. Existing changes in the Live runtime/provider, prompt, native UI and Windows setup guide, plus the launcher, coding worker and its tests, were kept. The pre-change Windows run passed 125 tests and 59 subtests in 10.12 seconds.

| Area | Before Part 5 | Evidence and next milestone |
| --- | --- | --- |
| Desktop tools and authorization | VERIFIED_WORKING within tested scope | Fixed tools, native approval, emergency stop and logical workspace already existed. Reuse these boundaries. |
| App discovery and routing | MISSING across installed apps | Fixed Windows app commands existed. Discover eligible targets and verify launches in 5A. |
| Screen and input | PARTIALLY_IMPLEMENTED | Existing local frame preview supported one-shot sharing. Add user-selected structured observation and scoped actions in 5B. |
| Coding agent | PARTIALLY_IMPLEMENTED | Uncommitted Codex worker used a Windows job and sandbox preflight. Gemini reviewed worker text. Check adapters, routing and independent evidence in 5C. |
| Planning and concurrency | MISSING for multiple tasks | Single-operation registry and single coding job existed. Validate a capped dependency graph, bind shared resources and test scheduling in 5D. |
| Recovery and verification | PARTIALLY_IMPLEMENTED | Existing workspace persisted files. Workflow state and restart handling were missing. Add local status, controls and interruption records in 5E. |
| Distribution and hardware | BLOCKED for stable release | Phase 4 records open physical audio, visible GPU, phone/TLS and authenticated Gemini checks. Re-run local regression, browser, HUD and synthetic acceptance in 5F. |

The Phase 1–4 handovers, audit, permission model, test and release reports describe a standard-user desktop with an untrusted WebEngine page and an isolated phone channel. New workflow authority belongs to the native desktop. Model output, documents and screen text cannot grant it. Architecture and release decisions are recorded in the Part 5 handover.
