# ULTRON desktop assistant

ULTRON uses Gemini Live for voice and text, a PyQt6 HUD for local control, and a separately paired phone dashboard. This Windows 11 checkout is suitable for controlled testing. **Stable release is not ready.** [Release readiness](docs/RELEASE_READINESS_REPORT.md)

## Windows setup for controlled testing

1. Use a standard Windows account, a reviewed checkout, and 64-bit CPython 3.11. The Windows dependency lock was resolved for this combination.
2. Run `SETUP.bat`. Review the prompt before authorizing the project-local installation. It uses pinned wheels and verifies hashes.
3. Start `START_ULTRON.bat`. Supply the Gemini credential through the native dialog. Starting a live conversation sends data to Gemini and can incur usage charges. Existing plaintext credentials migrate on first access. [Credential migration and rotation](docs/SECURITY_AUDIT_REPORT.md)
4. Use the native toolbar to enable the PC microphone, inspect a selected Notepad document, preview its frame or a camera frame, review permissions, or stop active work. Desktop reminders use local HUD storage. The optional wake-word launcher separately asks before sending microphone samples to Google Speech.
5. The dashboard starts at loopback port 8000. **Network** opts into private LAN TLS for one phone address. **Pair device** displays a one-time code and QR. Establish client trust before pairing. **Devices** revokes access. [Transport and pairing instructions](docs/SECURITY_AUDIT_REPORT.md)

Generated projects and uploaded files stay in a bounded workspace. Use **Workspace** to preview, share, trash or restore a file. The feature matrix lists supported controls, restricted adapters and outstanding verification. [Feature status](docs/FEATURE_STATUS_MATRIX.md)

For a first multi-step command, try **“Research the English Wikipedia article Amazon Virtual Private Cloud, then make vpc-notes.txt and vpc-slides.html in my Workspace.”** Review the native plan once. Open **Workflow** to check progress or cancel and **Workspace** to export the results. For coding, name the project, issue, preferred agent and acceptance test. Ultron checks the installed agent and its Windows sandbox before delegation. [Windows workflow guide and release limits](docs/PART_05_HANDOVER.md)

Run setup again after changing the Windows wheel lock. Native HUD reminders survive a normal restart and use a protected per-user profile. Phone dashboard reminders remain in that browser's origin storage. [Architecture](docs/ARCHITECTURE.md) · [Windows setup](docs/WINDOWS_SETUP.md) · [Final handover](docs/PHASE_04_HANDOVER.md)
