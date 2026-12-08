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

## Phase 3 Windows verification

Run date December 9, 2026 IST. Windows 11 Home Single Language, build 26300, x64. CPython 3.11.9 from the signed Python Software Foundation Windows build package, pytest 9.2.0, Node.js 22.22.3, Gemini SDK 2.34.0 and Playwright 1.65.3. The test process used blank provider credentials, offscreen Qt, temporary files or in-memory fixtures, and a throwaway Edge profile for the browser smoke test. Both checked-in Python locks were installed with hashes and binary wheels into a temporary directory.

| Check | Actual command or setup | Result |
|---|---|---|
| Windows baseline | `python -m pytest -q` against a temporary source archive of `401891e`, with the archived directory first on the import path | **93 passed, 57 subtests passed**. |
| Phone characterization | `python -m pytest -q tests/test_dashboard.py -k "mic_disconnect or failed_phone_worker"` before the repair | Both tests failed. Pending PCM survived socket close and pending chat replayed after a failed worker. |
| Phone and dependent boundaries | `python -m pytest -q tests/test_dashboard.py tests/test_integration.py tests/test_phase3_live.py tests/test_policy.py tests/test_tool_dispatch_review.py` after the phone repair | **59 passed, 57 subtests passed**. First post-repair full suite returned **95 passed**. |
| Desktop PCM and wake | `python -m pytest -q tests/test_phase3_live.py -k tool_pause` before the repair, then the focused desktop/architecture/integration/review/Windows/Qt test group | Baseline timed out waiting for the stream-end event. The focused group returned **47 passed**. The finished suite includes a separate native Windows capture-mutex regression. |
| Gemini SDK and briefing | `python -m pytest -q tests/test_architecture.py::ProviderTests tests/test_phase3_live.py -k "adapter_separates or websocket_handshake"` and `python -m pytest -q tests/test_phase3_live.py -k disconnect_before_briefing --tb=short` before the corresponding patches | Four SDK cases and the briefing case failed. All pass in the finished suite. A dependent provider/dashboard/policy/Windows/Qt run returned **74 passed, 52 subtests passed** before the final briefing regression was added. |
| Retry and provider input ordering | Included in the final `python -m coverage run -m pytest -q` | Simulated offline and rate-limit retries stop after five automatic attempts. The unavailable model waits for a manual reconnect. The phone regression exercises the dashboard-to-provider PCM and end-marker path. |
| Legacy memory and dependent paths | `python -m pytest -q tests/test_review.py -k legacy_memory --tb=short` before the fix, then `python -m pytest -q tests/test_review.py tests/test_credentials.py tests/test_phase3_live.py tests/test_architecture.py tests/test_integration.py` | The UTF-8 byte-order-mark case failed before the fix. Corrupt-file preservation passed. The dependent suite returned **54 passed** after the fix. |
| JavaScript | `node --test tests/dashboard_client.test.cjs` | **6 passed**, including corrupt storage, duplicate legacy IDs and persisted completion after reload. The first two new assertions failed on the baseline. |
| Real browser | Set `ULTRON_TEST_BROWSER` to the installed Microsoft Edge executable and run `python -m tests.browser_smoke` | **Passed**. Real loopback pairing, authenticated WebSocket, reminder creation and reconnect. Chromium sandbox enabled. |
| Full Windows regression and coverage | `python -m coverage run -m pytest -q`, `python -m coverage report`, and the configured security-focused report with `--fail-under=82` | **106 passed, 57 subtests passed, zero skips**. Branch-enabled coverage **79% overall** and **89% for the security group**. Both gates passed. |
| Static and dependency checks | `python -m ruff check .`, `python -m compileall -q .`, `python -m tests.scan_distribution`, `uv pip check --python` with the isolated interpreter, and `git diff --check` | Passed. The initial distribution scan required adding portable Git to the child process path. |
| Advisory lookup | `python tests/audit_dependencies.py` | OSV returned zero reported advisories for **56** unique locked package versions. |

Native Windows tests passed for DPAPI fixture migration, private directory ACLs and TLS identity reopening, and mutex contention. Provider traffic and Win32 action effects were mocked. Physical devices, a real LAN peer, an authorized Gemini session, the project installer, native UI visuals and hosted CI remain open. [Phase 3 handover](PHASE_03_HANDOVER.md)

## Phase 4 release verification

December 9, 2026 IST. Windows 11 build 26300, x64 CPython 3.11.9, pytest 9.2.0, Node 22.22.3, Playwright 1.65.3 and the locked runtime wheels. Tests used temporary directories, synthetic data, blank provider credentials, offscreen Qt, and a disposable Edge profile. Commands below ran from the repo unless they are marked as temporary checkout commands.

| Check | Exact command or procedure | Exit and outcome |
|---|---|---|
| Phase 3 working baseline | `python -m pytest -q` before Part 4 edits | 0. **106 passed, 57 subtests passed**. |
| Installer characterization | `python -m pytest -q tests/test_architecture.py -k "competing_setup or one_snapshot" --tb=short` before the fix | 1. Both new tests failed on the baseline. They pass after serialization and the immutable lock snapshot. |
| Direct and reverse dependencies | `python -m pytest -q tests/test_architecture.py tests/test_dashboard.py tests/test_integration.py tests/test_review.py` | 0. **55 passed, 6 subtests passed** after the setup and dashboard repairs. |
| Clean Windows install and repeat | In the temporary checkout, in PowerShell run `'INSTALL' \| python -E -s ULTRON_SETUP.py`, then `.\.venv\Scripts\python.exe -E -s ULTRON_SETUP.py --check` and `.\.venv\Scripts\python.exe -I -m pip check`. Rerun the same setup. | 0. Both installer runs and readiness checks passed. The wheel-only install validated hashes and dependency consistency. The checkout path contained spaces. |
| Launcher and reversible removal | In that temporary checkout, pipe an empty line to `cmd.exe /d /c Start_ULTRON_Wake_Word.bat`. Temporarily change the disposable lock, then test `cmd.exe /d /c START_ULTRON.bat`. Restore the lock, move the disposable `.venv` aside, rerun the starter, then restore the directory and run `--check`. | Headless wake 0. Desktop starter refused the changed lock and missing environment with exit 1. Readiness after restoring the environment returned 0. |
| Actual Windows HUD | `python -m tests.windows_hud_smoke --profile-root <temporary-directory> --reminder seed`, then repeat with `--reminder restore` in a new process. Run both against the baseline with `--source <phase3-snapshot>` for comparison. | Baseline 0 then 1. Candidate 0 then 0. Actual local page and native callback passed. The synthetic reminder persisted across the candidate processes. An additional run through the newly installed `.venv` passed. |
| Full Windows regression and coverage | `python -m coverage run -m pytest -q`, `python -m coverage report`, `python -m coverage report --fail-under=82 --include="core/policy.py,core/tool_dispatch.py,dashboard/server.py,dashboard/transport.py,memory/config_manager.py"` | 0. **111 passed, 57 subtests passed, zero skips**. Branch-enabled coverage **79% overall, 89% security group**. |
| Dashboard client and real browser | `node --test tests/dashboard_client.test.cjs`. Set `ULTRON_TEST_BROWSER` to installed Edge and run `python -m tests.browser_smoke`. | 0. **Six Node checks** and real Edge loopback pairing, authenticated WS, reminders and reconnect passed. |
| Static and release checks | `python -m ruff check .`, `python -m compileall -q .`, `python -m tests.scan_distribution --verify-package`, `uv pip check --python <isolated-python>`, `git diff --check` and workflow parse with SHA-format validation | 0 after fixing import ordering in the HUD harness. The source ZIP was verified twice from the same reviewed snapshot without writing an artifact. |
| Dependency advisories | `python tests/audit_dependencies.py` | 0. OSV returned zero reported advisories for **56** unique locked versions. |

Native DPAPI, private NTFS storage and mutex cases ran in the Windows suite. No hosted job was triggered. Live Gemini, LAN phone, physical screen/camera/audio, native effects and visual accessibility are explicit release gates. [Manual acceptance](TEST_PLAN.md#phase-4-release-gates) · [Measured performance](PERFORMANCE_REPORT.md)
