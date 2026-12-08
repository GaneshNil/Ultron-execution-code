# ULTRON desktop assistant

ULTRON uses Gemini Live for voice and text, a PyQt6 HUD for local control, and a separately paired phone dashboard. This checkout includes the Phase 2 architecture and review fixes. Windows 11 privileged use is **NO-GO** pending native acceptance tests. [Phase 2 handover](docs/PHASE_02_HANDOVER.md)

## Windows setup for controlled testing

1. Use a standard Windows account, a reviewed checkout, and 64-bit CPython 3.11. The Windows dependency lock was resolved for this combination.
2. Run `SETUP.bat`. Review the prompt before authorizing the project-local installation. It uses pinned wheels and verifies hashes.
3. Start `START_ULTRON.bat`. Supply the Gemini credential through the native dialog. Starting a live conversation sends data to Gemini and can incur usage charges. Existing plaintext credentials migrate on first access. [Credential migration and rotation](docs/SECURITY_AUDIT_REPORT.md)
4. Use the native toolbar to enable the PC microphone, preview a single screen or camera frame, review permissions, or stop active work. Desktop reminders continue to use the HUD's local storage. The optional wake-word launcher separately asks before sending microphone samples to Google Speech.
5. The dashboard starts at loopback port 8000. **Network** opts into private LAN TLS for one phone address. **Pair device** displays a one-time code and QR. Establish client trust before pairing. **Devices** revokes access. [Transport and pairing instructions](docs/SECURITY_AUDIT_REPORT.md)

Generated projects and uploaded files stay in a bounded workspace. Use **Workspace** to preview, share, trash or restore a file. The feature matrix lists supported controls, restricted adapters and outstanding verification. [Feature status](docs/FEATURE_STATUS_MATRIX.md)

Phase 2 adds a modular runtime and a hash-checked installation marker. Run the explicit setup again after upgrading from Phase 1. [Architecture](docs/ARCHITECTURE.md) · [Windows setup](docs/WINDOWS_SETUP.md) · [Phase 2 handover](docs/PHASE_02_HANDOVER.md)
