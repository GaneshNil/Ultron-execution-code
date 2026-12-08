# ULTRON verification plan

## Shared and native acceptance

Run from repository root using a host with FastAPI, httpx, uvicorn, cryptography, psutil and pytest. Native Windows tests additionally require pywin32. Qt tests require PyQt6. Use a temporary profile and a dedicated ordinary Windows account.

| Check | Command or acceptance procedure |
|---|---|
| Complete Python suite | `pytest -q` or `python -m pytest -q`. Inspect skipped native groups. |
| Client behavior | `node tests/dashboard_client.test.cjs` |
| Actual browser | Set ULTRON_TEST_BROWSER to a local Chromium executable, then run `python -m tests.browser_smoke`. Uses loopback, a throwaway browser profile and a synthetic PIN. |
| Syntax and diff | `python -m compileall -q .` and `git diff --check` |
| Advisory lookup | `python tests/audit_dependencies.py` submits only public locked package names and versions to OSV. |
| Rebuild Windows lock | `uv pip compile --python-platform windows --python-version 3.11 --only-binary :all: --generate-hashes --default-index https://pypi.org/simple -o requirements-win.lock requirements.txt` |
| Windows acceptance | Exercise real DPAPI migration/failure, ordinary-user directory ownership/DACL and mutex, linked storage denial, TLS loading and native toolbar. Test Calculator and a single volume step with explicit consent. Confirm generated-run, unknown-tool and R4 denial. |
| Phone acceptance | Verify fingerprint before trusting the public certificate. Test QR/manual PIN, PCM in/out, reconnect, active revocation, file round-trip, expiry, rotation, failed-bind rollback and loopback restoration. Check other peer/origin denial. |
| Provider and privacy | With approved test account, content and cost, verify the configured Live model, mute, single-frame preview/cancel, tool approval and emergency stop during phone audio and native review. |
| Release | Inspect the deliverable archive without .git for private keys, credentials, real user files and built caches. Never use the old commit as a runnable fallback. |

## Phase 2 foundation checks

Create a disposable CPython 3.11 environment and install tests/requirements-ci.lock with `python -m pip install --only-binary=:all: --require-hashes -r tests/requirements-ci.lock`. Use pip check, `ruff check .`, `python -m tests.scan_distribution`, `python -m coverage run -m pytest -q` and `python -m coverage report`. The Windows CI job also uses requirements-win.lock and exercises native fixtures when runner permissions allow. Install PyQt runtime bindings to include the offscreen UI tests. Both dependency locks are checked by the OSV command.

To regenerate the shared lock, use `uv pip compile --universal --python-version 3.11 --only-binary :all: --generate-hashes --default-index https://pypi.org/simple -c requirements-win.lock -o tests/requirements-ci.lock tests/requirements-ci.in`. The tracked Windows runtime lock remains the application lock.

Compare future coverage with the measured 72% branch-enabled shared baseline. Prioritize the lower-coverage dashboard device management branches, stop during PCM input and native storage initialization. No overall percentage substitutes for those behavior and security checks. [Results](TEST_REPORT.md)

### Phase 2 review gates

Ruff applies to every first-party Python file. Nineteen import-blocked historical modules retain narrow style/unused-code suppressions. The undefined-name rule still applies to those files. The client scripts continue through the JavaScript suite.

CI runs `python -m coverage report` with a configured overall floor of 70% and separately runs `python -m coverage report --fail-under=82 --include="core/policy.py,core/tool_dispatch.py,dashboard/server.py,dashboard/transport.py,memory/config_manager.py"`. These thresholds protect the previously measured shared baseline and high-risk ingress, dispatch and credential boundaries. Continue to prioritize native acceptance and unmeasured platform behavior. [Measured review results](TEST_REPORT.md#phase-2-independent-review)

## Phase 3 acceptance

Use a temporary Windows workspace, a dedicated test profile and synthetic samples. Keep the Windows and CI wheel locks separate from optional browser test tools.

| Check | Acceptance procedure |
|---|---|
| Phone input, revocation and scope | Run `python -m pytest -q tests/test_dashboard.py tests/test_integration.py tests/test_policy.py`. Disconnect a mocked microphone with pending PCM, reconnect, revoke during active input and restore after expiry. Verify fresh input only. Test invalid proof, upload scope and desktop data separation. |
| Desktop provider, audio and native boundaries | Run `python -m pytest -q tests/test_phase3_live.py tests/test_architecture.py tests/test_windows.py tests/test_qt.py`. Verify handshake status, briefing reconnect, deduplication, cancellation, stream end, native mutex contention and Qt review. Blank provider credentials in the test process. |
| Reminder integrity and desktop browser | Run `node --test tests/dashboard_client.test.cjs`. With separate temporary Playwright dependencies, set `ULTRON_TEST_BROWSER` to a trusted local Chromium executable and run `python -m tests.browser_smoke`. Confirm local pairing, WebSocket proof, reminders and reconnect. |
| Full regression and distribution | Run `python -m coverage run -m pytest -q` and both existing coverage reports. Run Ruff, compileall, the distribution marker scan and the wheel consistency check. Review every failure or skip. |
| Native acceptance for Part 4 | Exercise project-local installation and rollback, ordinary restart/stop and HUD navigation. Verify device loss, mute, wake-to-desktop coordination, and single-frame review and cancellation. Test fixed launch, volume and approved link behavior with disposable apps and test inputs. |
| Approved phone and provider acceptance | Test LAN bind and rollback with the intended phone, TLS trust and fingerprint, pairing, revocation, chat/PCM, simultaneous desktop/phone activity, reconnect and transfer limits. Qualify the configured and replacement Live models with approved input, key and billing. Include interrupted turns and an unavailable model. |
| Persistence acceptance | Verify reminders through browser restart, time-zone/clock changes, multiple tabs and unavailable storage. Verify recovery with copied fixtures and check private storage, protected credentials and reviewed SQLite notes. |

[Measured Windows results](TEST_REPORT.md#phase-3-windows-verification)

## Phase 4 release gates

Follow the Phase 3 synthetic suites and the exact completed Phase 4 commands. Use the same temporary checkout and Windows account throughout installer and HUD checks. Keep live provider and network trust approvals separate.

1. Verify repeated interactive start, emergency stop and five ordinary restart cycles in a dedicated Windows test account. Check focus, keyboard navigation, privacy indicators, graphics and capture cancellation. Use approved synthetic samples with the intended microphone/camera/wake hardware.
2. Exercise calculator or a disposable editor, one volume step, one approved browser link and a mock message draft. Inspect the native preview and actual outcome. Verify dangerous settings, arbitrary keyboard/mouse actions, generated execution and unauthorized paths remain restricted.
3. On an isolated private network, verify the intended phone's public certificate fingerprint before trusting it. Check private address binding, HTTPS/WSS, session expiry and revocation during simultaneous chat/audio and transfers. Include malformed frames and failed switch rollback.
4. With owner-approved key, samples and billing limit, run the configured Gemini model and the candidate replacement. Check cancellation during a pending native approval, offline recovery, quota/rate limits, and interrupted or delayed outputs.
5. Measure a longer visible idle/active lifecycle, startup variance, battery and physical audio latency where practical. Verify hosted Windows and shared-core Linux jobs on an authorized run before using their results for release.

[Completed release checks](TEST_REPORT.md#phase-4-release-verification)
