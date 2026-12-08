# Phase 1 verification results

Run date 2026-12-08. Host Fedora 45 KDE, x86-64, Python 3.15.2, pytest 9.2.0 and Node 22.14.0. The Python HTTP/crypto fixtures used FastAPI 0.162.2, Starlette 1.10.0, HTTPX 0.28.1, Uvicorn 0.54.0, cryptography 50.0.0 and psutil 7.2.2. The resolved Windows lock targets CPython 3.11 x64 and has a different dependency set. Qt wheels for Linux were installed only under /tmp.

| Check | Actual command / method | Result |
|---|---|---|
| Baseline | `python -m unittest discover -v` at c414b08 | Zero tests discovered. Four source-only regression assertions subsequently failed against the vulnerable baseline and passed after replacement. |
| Full suite | `PYTHONPATH=/tmp/ultron-review-qt QT_QPA_PLATFORM=offscreen pytest -q` | **61 passed, 4 Windows-only skipped, 52 subtests passed**, 0.85 s. Includes ASGI HTTP/WS, policy, scoped storage, concurrency, provider and native Qt dialog tests. |
| Foreground client | `node tests/dashboard_client.test.cjs` | **3 passed**. Pairing fragment exchange, authenticated HTTP/WS, uploads and five error responses. |
| Browser | `ULTRON_TEST_BROWSER=/opt/brave.com/brave/brave python -m tests.browser_smoke` | **Passed** using an actual sandboxed headless Chromium-family browser, synthetic device and loopback listener. Tested one-time pairing, proof negotiation, local reminder and reload/reconnect. |
| Native Qt controls | `PYTHONPATH=/tmp/ultron-review-qt QT_QPA_PLATFORM=offscreen python -m pytest tests/test_qt.py -q` | **2 passed**, also included in full suite. Covers late confirmation and microphone state forwarding. |
| Qt WebEngine | `env PYTHONPATH=/tmp/ultron-review-qt QT_QPA_PLATFORM=offscreen XDG_DATA_HOME=/tmp/ultron-qt-smoke-data XDG_CACHE_HOME=/tmp/ultron-qt-smoke-cache XDG_CONFIG_HOME=/tmp/ultron-qt-smoke-config python /tmp/ultron-qt-smoke.py` | **Passed** with sandbox enabled. Temporary harness loaded the actual HUD, observed sendChatMessage and DESKTOP state. Headless GPU initialization emitted warnings. Visual fidelity was not assessed. |
| Portable TLS | In-memory OpenSSL client/server handshake inside the full suite | Correct root/host succeeded. An unrelated root failed verification. Tested IP SAN, encrypted leaf key, CA export, expiry refusal and rotation with a dummy DPAPI backend. |
| Dependencies | uv wheel-only resolution and hashing, then OSV querybatch on all locked name/version pairs | **48 distributions resolved, 0 reported advisories** in the returned scan. The repeatable query is in tests/audit_dependencies.py. |
| Static verification | `python -m compileall -q .`, `git diff --cached --check`, staged-file marker scan | Passed. Both baseline private keys were identified without displaying material. Zero private-key/provider-token marker matches in the 70-file implementation tree. |
| Review completeness | Compare numbered IDs from PDF to matrix row IDs | **23 of 23** present. |

The initial sandbox blocked local sockets and stalled a thread-wakeup test. The full suite and loopback browser check were rerun under approved local execution. A first Qt smoke harness supplied empty application arguments and aborted before loading WebEngine. The corrected harness supplied a program name and passed.

**Blocked acceptance.** Four native tests require Windows: real DPAPI migration, private directory ACL and TLS reopen, elevated-token refusal and per-user mutex behavior. Physical phone trust and audio, Windows hot switching, pywin32 launcher/volume/message handoffs, actual camera/screen capture, package installation and a real Gemini session remain unverified. The Live provider and OS side effects were mocked. No firewall, boot configuration or device trust store was modified. [Acceptance procedures](TEST_PLAN.md)
