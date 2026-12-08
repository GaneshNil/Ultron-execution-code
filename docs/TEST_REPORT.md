# ULTRON verification results

## Phase 1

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

## Phase 2 implementation

Fedora 45 x86-64, December 8, 2026. Phase 1 baseline at d7a17aa returned 61 passed, 4 skipped and 52 passing subtests. Phase 2 was additionally run with clean CPython 3.11.18 and the locked shared test group. Windows did not run in this session.

| Check | Command or environment | Actual result |
|---|---|---|
| Clean Linux regression and coverage | `env COVERAGE_FILE=/tmp/ultron-phase2-311.coverage QT_QPA_PLATFORM=offscreen /tmp/ultron-phase2-venv/bin/python -m coverage run -m pytest -q` and `env COVERAGE_FILE=/tmp/ultron-phase2-311.coverage /tmp/ultron-phase2-venv/bin/python -m coverage report` | **69 passed, 7 skipped, 52 subtests passed**. Skips were four Windows and three Qt tests. Branch-enabled scope measured **72% combined**. Policy 92%, dispatcher 83%, dashboard server 85%, runtime 67%, services 60%, audio 69%. |
| Offscreen Qt plus full Python suite | `env PYTHONPATH=/tmp/ultron-review-qt QT_QPA_PLATFORM=offscreen pytest -q` on host CPython 3.15.2 | **72 passed, 4 Windows-only skipped, 52 subtests passed**. |
| Client and browser | `node tests/dashboard_client.test.cjs` and `env ULTRON_TEST_BROWSER=/opt/brave.com/brave/brave python -m tests.browser_smoke` | JS **3 passed**. Real local browser pairing, authenticated WebSocket, reconnect and reminders passed. The initial browser invocation mixed Python 3.11 with a Playwright extension built for 3.15 and failed before launch. The rerun used the matching host interpreter. |
| Reproducible test install | Clean isolated CPython 3.11 venv, `python -m pip --isolated install --only-binary=:all: --require-hashes --index-url https://pypi.org/simple -r tests/requirements-ci.lock` and `python -m pip check` | Installed from hashes. No broken requirements found. |
| Shared import smoke | Imported main, runtime, policy, provider, Windows adapter, config and ASGI in clean CPython 3.11 | Imported without loading Qt, Gemini SDK, PortAudio, pywin32 or Playwright. |
| Static and CI configuration | `ruff check .`, `python -m compileall -q .`, `python -m tests.scan_distribution`, Git diff check and YAML parser | Passed. YAML correction applied to quote pip wheel-only arguments as folded scalars. Workflow structure and hash flags verified. CI hosted jobs have yet to run. |
| Dependency and license metadata | `python tests/audit_dependencies.py` and separate PyPI metadata review | **56 unique pinned versions checked, zero OSV results**. All 56 provided license metadata. Qt bindings reported GPL-3.0-only on PyPI. Qt runtime wheels reported LGPL v3. Metadata review does not clear redistribution rights. |

The new tests cover native authority with a fake platform, remote-vs-desktop provider config, cancellation after failed startup, listener ownership and revocation, queued PCM and device cleanup, desktop tool round trip and EOF, settings aliases, and installation recovery. No provider key or real user data was used. Phase 1 native, live provider and physical phone gates remain open.

## Phase 2 independent review

Reviewed baseline `d1a135d`. Fix revision `da02473`. Fedora 45, December 8, 2026. Tests used synthetic devices, synthetic provider responses or in-memory data.

| Check | Actual command or method | Result |
|---|---|---|
| Baseline | `env QT_QPA_PLATFORM=offscreen /tmp/ultron-phase2-venv/bin/python -m pytest -q` before editing | 69 passed, 7 skipped, 52 subtests passed. |
| Independent timeout reproduction | `/tmp/ultron-phase2-venv/bin/python -u /tmp/ultron-phase02-baseline-repro.py` using archived d1a135d source | A 0.2-second deadline returned timeout while the in-memory workspace was empty. The worker wrote the synthetic row after the reply. |
| Targeted review regressions | `/tmp/ultron-phase2-venv/bin/python -m pytest -q tests/test_tool_dispatch_review.py tests/test_policy.py tests/test_architecture.py tests/test_dashboard.py tests/test_windows.py tests/test_quality_gate.py` | 48 passed, 4 Windows skips, 57 subtests passed. |
| Complete locked CPython 3.11 plus coverage | `env COVERAGE_FILE=/tmp/ultron-phase2-review-311.coverage QT_QPA_PLATFORM=offscreen /tmp/ultron-phase2-venv/bin/python -m coverage run -m pytest -q` and both configured reports | 80 passed, 7 skipped, 57 subtests passed. Overall coverage 75% against a 70% floor. Security-focused coverage 89% against an 82% floor. |
| Coverage enforcement negative check | `env COVERAGE_FILE=/tmp/ultron-phase2-review-311.coverage /tmp/ultron-phase2-venv/bin/python -m coverage report --include=memory/memory_manager.py` | Correctly exited 2 when the deliberately narrowed report fell below the configured floor. |
| Full Qt-enabled Python | `env PYTHONPATH=/tmp/ultron-review-qt QT_QPA_PLATFORM=offscreen pytest -q` | 83 passed, 4 Windows-only skips, 57 subtests passed. |
| Browser and client | `node tests/dashboard_client.test.cjs` and `env ULTRON_TEST_BROWSER=/opt/brave.com/brave/brave python -m tests.browser_smoke` | Three client tests passed. Real sandboxed browser pairing, authenticated WebSocket, reminder creation and reconnect passed over loopback. |
| Qt WebEngine local HUD | `env PYTHONPATH=/tmp/ultron-review-qt QT_QPA_PLATFORM=offscreen XDG_DATA_HOME=/tmp/ultron-qt-review-data XDG_CACHE_HOME=/tmp/ultron-qt-review-cache XDG_CONFIG_HOME=/tmp/ultron-qt-review-config python /tmp/ultron-phase02-qt-smoke.py` | Packaged local HUD and its script loaded with browser sandboxing enabled. Headless GPU initialization warnings were observed. |
| CI and static checks | Locked Ruff, compileall, workflow YAML parse, approved tree scan and Git whitespace check | Passed. Ruff covered 71 Python files. A temporary undefined dashboard name triggered F821. Both runner definitions and coverage commands are present. Hosted CI remains unverified. |
| Lock and advisories | `/tmp/ultron-phase2-venv/bin/python -m pip check` and `/tmp/ultron-phase2-venv/bin/python -m tests.audit_dependencies` | No broken requirements. OSV returned zero advisories for 56 locked versions. |

No Windows GUI actions, physical audio devices, trust store changes or live provider calls were exercised. The remaining release gates are listed in the handover. [Phase 2 handover](PHASE_02_HANDOVER.md)
