# Phase 4 handover

**Windows stable release is NOT READY.** Controlled local Windows checks passed. Release still depends on authorized physical-device, target-phone LAN/TLS and live Gemini acceptance, hosted results and a distribution decision.

## Source and implementation

The starting commit was `401891e58bddb3602ce97777bce01e9e79dfdbaf` with the existing Phase 3 working edits. They were retained. The ending work is local on `codex/phase-04-release-validation`. Compare the final working tree with the Phase 3 source snapshot captured under `%TEMP%\ultron-phase04-verification\phase3-baseline`. The ordinary Git diff against `401891e` contains both phases. The new reports and test harnesses appear as untracked additions until a local commit.

Compared with the Phase 3 snapshot, Phase 4 modified 30 files and added six, with zero removals. The additions are this handover, the release and performance reports, the Windows HUD profile ADR and two repeatable test harnesses.

- `ULTRON_SETUP.py`, the three batch launchers and `.gitignore` add setup coordination, a consistent requirements snapshot, isolated launch options and explicit readiness failure handling.
- `dashboard/server.py` sends status independently to active paired devices. The improved path preserves existing scopes, size limits and revocation behavior.
- `ui.py` and `main.py` persist native reminders under the private Windows profile, flush normal shutdown, and preserve WebEngine driver safeguards. The futuristic HUD assets and existing browser-origin data formats carry forward.
- `.github/workflows/checks.yml` and `tests/scan_distribution.py` pin action revisions and validate source paths, patterns and reproducible ZIP contents. The Windows and test dependency locks carry forward.
- `tests/test_architecture.py`, `tests/test_dashboard.py`, `tests/test_distribution.py`, `tests/benchmark_dashboard.py` and `tests/windows_hud_smoke.py` provide the regressions and repeatable measurements.

[Bugs and residual risk](BUG_REGISTER.md#phase-4-release-validation) · [Security audit](SECURITY_AUDIT_REPORT.md#phase-4-independent-verification) · [Feature matrix](FEATURE_STATUS_MATRIX.md#phase-4-release-dispositions)

## Evidence and recovery

Windows returned **111 Python tests, 57 subtests and zero skips**, with **79% overall** and **89% security-group** coverage. Six Node checks, a real Edge loopback session, clean and repeat installation, reversible environment removal, and a real native HUD restart passed. Synthetic eight-client status fan-out improved from **129.05 ms to 16.47 ms median**. The short HUD measurements provide a startup and resource baseline. Native graphics, battery, physical audio latency and extended active behavior are still open. [Exact test commands](TEST_REPORT.md#phase-4-release-verification) · [Performance](PERFORMANCE_REPORT.md)

The weighted current assessment is **6.9/10**. The prior static 7.2/10 used insufficiently documented criteria for a direct comparison. Generated execution, unrestricted legacy actions and unsupported Linux desktop integrations remain restricted or deferred. Gemini Live remains primary. [Rubric and decision](RELEASE_READINESS_REPORT.md)

Rollback starts by closing the desktop and wake console. Preserve the protected profile and workspace, credential files and the Phase 3 snapshot. Restore or move aside only the approved project-local environment and verify readiness. The new native HUD profile is additive and stays on disk during rollback. [Windows setup](WINDOWS_SETUP.md) · [Data migration](MIGRATION_GUIDE.md#phase-4-transition) · [Recovery](ROLLBACK_GUIDE.md#phase-4-recovery)

## Approval and acceptance still required

1. Verify the intended microphone, camera, wake handoff, native app/volume/link actions, visible graphics and accessibility with test inputs and a dedicated Windows account.
2. Authorize the selected phone and isolated private network for TLS fingerprint/trust, pairing, revocation, PCM, transfers and LAN rollback. Firewall or trust-store changes need separate approval.
3. Authorize a Gemini test key, synthetic input and billing limit. Verify live availability, interruption during native review and replacement-model compatibility. The existing preview model remains configured. [Google Live model schedule](https://aistudio.google.com/docs/deprecations#live-api-preview-models)
4. Authorize any remote Git/hosted verification and owner license or redistribution decisions separately. Review Qt and other wheel notices before any public package. Keep generated code as inert drafts unless a genuinely isolated worker is approved.

[Manual acceptance checklist](TEST_PLAN.md#phase-4-release-gates)
