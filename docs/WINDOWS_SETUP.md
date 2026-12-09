# Controlled Windows 11 setup

Use ordinary local storage, a standard Windows account and x64 CPython 3.11. With ULTRON and the wake console closed, run `SETUP.bat` and type `INSTALL` after reading the prompt. The equivalent command from the checkout is `python -E -s ULTRON_SETUP.py`. The installer uses binary wheels with hashes from `requirements-win.lock`, then checks dependencies and records readiness. The installer and launcher readiness checks share a per-checkout lock. A failed setup or a changed requirements file requires another setup run.

Start `START_ULTRON.bat` and use the native key dialog for Gemini. Stop from the HUD before closing the window or changing setup. Enable the mic or share a reviewed frame from the native toolbar. The optional wake console requests separate consent for sending samples to its speech recognizer. Start with loopback. For a controlled LAN trial, use **Network** and **Pair device** after verifying trust on the selected phone. [LAN and credential migration](SECURITY_AUDIT_REPORT.md)

**Troubleshooting.** Confirm that `python --version` resolves to CPython 3.11 and that the install is x64. Retry after closing another setup process. Move an incomplete or incompatible `.venv` aside and rerun setup. To verify readiness from PowerShell, run `.\.venv\Scripts\python.exe -E -s ULTRON_SETUP.py --check` from the checkout. If the HUD has rendering problems, use `$env:ULTRON_RENDER_MODE = 'software'` in PowerShell before starting the batch file. Keep WebEngine sandboxing enabled.

## Delegate a coding task to Codex

Windows multi-step commands, app selection, local document export and session controls are described in the [Part 5 startup and workflow guide](PART_05_HANDOVER.md). The [coding-agent guide](CODING_AGENT_INTEGRATION_GUIDE.md) lists this device's verified prerequisites and test results.

In desktop **Command**, ask Ultron to finish a specific project issue and report the result. For example, enter “Use Codex to finish bug 7 in Project X. Check the fix and summarize your work.” Select the local Git checkout that contains the issue notes or previous edits. Review the exact objective, checkout and Codex executable in the native approval dialog. To work on Ultron itself, select a separate checkout.

Ultron checks the Windows Codex sandbox before sending the task. Codex uses its own existing CLI sign-in. Gemini reviews the report and can request up to two follow-up passes in that Codex session. The final desktop chat entry reports completion, a blocker, or work that remains. Changes are left in the selected checkout for review. **Emergency stop** or closing Ultron cancels the running task. Only approve a checkout you can share with Codex and review using Gemini.

If the CLI is not detected, set `ULTRON_CODEX_EXE` to the full path of your installed `codex.exe` before launching Ultron. If the Windows sandbox fails its startup check, Ultron stops the task before sending it. The review uses the existing desktop Gemini key and the `gemini-flash-lite-latest` model alias by default. Set `ULTRON_GEMINI_REVIEW_MODEL` if your account uses a different text model. [Codex Windows sandbox](https://learn.chatgpt.com/docs/windows/windows-sandbox)

For reversible removal, close ULTRON and move `.venv` aside. Keep the checkout, protected credentials and workspace, the HUD profile in `%LOCALAPPDATA%\ULTRON-Secure\hud`, and browser profile data. Restoring the environment to its original path allows revalidation. Clean and repeat setup, changed-lock refusal, and reversible environment removal were exercised in a temporary Windows checkout whose path contained spaces. [Test results](TEST_REPORT.md#phase-4-release-verification)

## Dependency attribution and publication

The source tree contains no project LICENSE. Selecting one and publishing require the owner's approval. Verify distribution rights for all wheels and bundled native libraries before packaging. The PyQt bindings are offered under GPL or commercial terms. Qt WebEngine includes Qt and Chromium components with their own notices. Preserve upstream notices and audit the intended distribution in an approved license review. [PyQt licensing](https://www.riverbankcomputing.com/commercial/license-faq) · [Qt WebEngine attribution](https://doc.qt.io/qt-6/qtwebengine-licensing.html) · [Google Gen AI SDK license](https://github.com/googleapis/python-genai/blob/main/LICENSE)
