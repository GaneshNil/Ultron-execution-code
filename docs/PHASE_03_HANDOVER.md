# Phase 3 handover

**Local regression gates passed. Production release is NO-GO pending authorized Windows, phone and Gemini acceptance.**

The clean starting commit was `401891e58bddb3602ce97777bce01e9e79dfdbaf` on `main`. The ending reference is the working tree on local branch `codex/phase-03-reliability`. Review `git diff 401891e` together with this new, untracked handover. The repository already contained the Phase 1 and 2 controls and early Live regressions. Phase 3 retains the trusted HUD, scoped tool registry, tool-free phone conversations and Gemini Live as the primary provider.

## Implementation

- A disconnected microphone drops unsent PCM, signals the end of a started phone audio stream and preserves queued chat in the same healthy session. A finished worker clears pending input before the next connection. Phone provider writes are bounded.
- Desktop tool pause keeps the audio stream-end marker. Desktop capture and the consented wake listener hold the same per-account Windows mutex for their respective capture scopes.
- The pinned Gemini SDK receives PCM and approved JPEGs through their respective input fields. WebSocket handshake failures reach the existing key, unavailable-model and rate-limit paths. A briefing cancelled before submission remains eligible on reconnect. An ambiguous submission stays non-replayable.
- Dashboard reminders keep their existing storage format and HUD behavior. Corrupt data stays available for recovery while the dashboard continues operating. Duplicate legacy IDs resolve to the selected row, and a due reminder is persisted before notification.
- Legacy memory exported with a Windows UTF-8 byte-order mark is available to desktop personalization again. The original file is read-only, including when the stored JSON is corrupt.

[Defects and safe reproductions](BUG_REGISTER.md#phase-3-reliability) · [Feature inventory](FEATURE_STATUS_MATRIX.md#phase-3-feature-inventory) · [Dependency checks](FEATURE_DEPENDENCY_MATRIX.md#phase-3-dependency-checks)

## Test evidence and release gates

Windows 11 x64 ran **106 Python tests and 57 subtests** with zero skips. Branch-enabled coverage was **79% overall** and **89% for the security group**. **Six Node tests** and the **real Edge loopback smoke test** passed. Native Windows fixtures covered DPAPI migration, private directory ACLs, TLS identity reopening and mutex contention. Gemini and OS action handoffs used fixtures. The tests used isolated tools in a temporary directory. [Commands and results](TEST_REPORT.md#phase-3-windows-verification)

1. Complete ordinary-user project installation, launch and rollback. Exercise repeated desktop startup and stop, HUD appearance and accessibility, physical mic, playback and wake handoff, and screen/camera preview and consent. Verify fixed app, volume and URL handoffs with disposable test apps and approved inputs.
2. Use the intended phone to verify LAN opt-in, trusted certificate and fingerprint, TLS bind and rotation, auth and session expiry, revocation during chat/audio, simultaneous local and phone input, transfer limits and loopback rollback. Approve any needed firewall or trust-store change separately.
3. Run a live Gemini compatibility trial with an approved key, test data and billing limits. Verify mute, dropped connections, interrupted turns, tool correlation and capture. Google lists March 31, 2027 for shutdown of the configured preview model and names `gemini-4-live` as its replacement. Qualify the replacement before updating the default. [Google Live model schedule](https://aistudio.google.com/docs/deprecations#live-api-preview-models)
4. Check reminder behavior across multiple tabs and system time changes, frontend error states and long-running monitoring. Provider-issued tool cancellation while a native approval is open remains a targeted acceptance item. The local stop/review boundary remains authoritative.
5. Keep generated execution disabled until an approved isolated worker is available. Verify hosted Windows/Linux checks and obtain owner approval for license and distribution decisions before packaging.

Source rollback uses the starting revision above in a separate isolated checkout. There is no Phase 3 storage migration to reverse. Preserve data and the patch before changing source revisions. [Migration and recovery](MIGRATION_GUIDE.md#phase-3-compatibility-and-data-recovery) · [Rollback](ROLLBACK_GUIDE.md#phase-3-rollback) · [Acceptance plan](TEST_PLAN.md#phase-3-acceptance)
