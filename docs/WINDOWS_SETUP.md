# Controlled Windows 11 setup

Use ordinary local storage, a standard Windows account and x64 CPython 3.11. The setup lock was resolved specifically for that interpreter and platform. Run SETUP.bat and confirm its explicit INSTALL prompt to provision or verify the local .venv. Setup checks wheel hashes and dependency consistency. Both launchers check the completion marker and lock fingerprint. A failed setup or changed lock requires another setup run. An existing incomplete or incompatible .venv should be moved aside.

Start START_ULTRON.bat and use the native key dialog. Configure capture, pairing and LAN from the toolbar. Keep Windows release acceptance on an isolated test network. The optional console wake launcher asks before sending microphone data to its speech recognizer. Native installation and uninstall were unavailable on the implementation host. [Test plan](TEST_PLAN.md) · [LAN and credential migration](SECURITY_AUDIT_REPORT.md)

For removal, close ULTRON and move aside the checkout or local .venv as appropriate. Preserve the ignored config file, memory files, browser profile, and private application data. The application creates no system-wide install or firewall rule.

## Dependency attribution and publication

The source tree contains no project LICENSE. Selecting one and publishing require the owner's approval. Verify distribution rights for all wheels and bundled native libraries before packaging. The PyQt bindings are offered under GPL or commercial terms. Qt WebEngine includes Qt and Chromium components with their own notices. Preserve upstream notices and audit the intended distribution in an approved license review. [PyQt licensing](https://www.riverbankcomputing.com/commercial/license-faq) · [Qt WebEngine attribution](https://doc.qt.io/qt-6/qtwebengine-licensing.html) · [Google Gen AI SDK license](https://github.com/googleapis/python-genai/blob/main/LICENSE)
