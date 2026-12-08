# ADR 0001 — Keep a modular desktop runtime

**Status** Accepted in Phase 2.

Phase 1 mixed native GUI composition, provider calls, lifecycle, permissions and network ownership in one launcher. Regression tests had to install synthetic Qt, sounddevice and Google modules to import the class. The critical security requirement is to preserve desktop, phone and model authority even when modules move.

Keep one application and one engine event loop. Extract ownership around concrete roles and use a narrow provider interface and a guarded Windows adapter. Keep policy as the sole claimant of model-tool requests. Keep the ASGI gateway and native controls as their own authorities. Use static reviewed registration. The Gemini adapter owns SDK configuration and client close, while the runtime keeps only interactions needed by a Live session.

Keeping the monolith in a single file would have the smallest diff and retain pervasive dependency coupling. A process or plugin framework could improve fault isolation at the cost of IPC authority, deployment overhead and a new attack surface. It would still require a distinct authorization and isolation design for generated execution. The selected structure allows portable contract testing but depends on cooperative cancellation, bounded queues and trusted same-process code.

The installer now binds launch readiness to the hashed Windows lock. Previous preferences, DPAPI material, notes and tool names retain their formats. The tested desktop/phone separation, permission replay denial, fail-closed legacy imports, startup cleanup and listener rollback protect the extraction. Native Windows and phone validation remain release gates. [Rollback](../ROLLBACK_GUIDE.md) · [Evidence](../TEST_REPORT.md)
