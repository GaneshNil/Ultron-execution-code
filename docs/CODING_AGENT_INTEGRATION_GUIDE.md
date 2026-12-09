# Coding-agent integration on Windows

In the desktop Command panel, name the project, describe the change and say how to check it. For example, “In Project X, finish bug 7. A saved reminder should survive a restart. Run the existing reminder tests and summarize the changes.” Select the local Git checkout and inspect the native approval dialog. The approval covers the displayed objective, provider use and up to three coding passes. The result appears in Command.

## Choosing an agent

The desktop selects Codex for unattended edits when it can validate the installed CLI and existing ChatGPT sign-in. “Use Antigravity” or “use OpenCode” explicitly selects that adapter. If the requested adapter cannot perform the operation, Ultron reports which capability is missing. A project's editor or an open chat window alone cannot verify a completed coding task.

| Adapter | Evidence from this Windows installation | Available operation |
| --- | --- | --- |
| Codex | CLI `0.174.0-alpha.17`, official `login status` reported a ChatGPT session, and the bundled catalog contained 14 entries. | The adapter supports structured execution and resuming a verified session. The installed Store binary passed its MXC probe and changed a disposable project under the Windows production runtime. |
| Antigravity | Antigravity IDE product version 2.9.0, editor CLI version 1.107.0. Its help exposes interactive chat. The separate `agy` CLI was absent from the supported locations checked. | Interactive IDE launch is distinct from unattended delegation. The IDE launcher lacks a structured completion result. The headless CLI needs independently verified workspace containment before this adapter can submit a task. |
| OpenCode | No supported OpenCode command was found on the Windows path. | The official CLI documents noninteractive execution and configurable permissions. Ultron requires a verified Windows workspace boundary before enabling unattended edits. |

Codex noninteractive mode produces JSON events and supports continuing a specific session. Antigravity documents a separate headless CLI and platform-dependent sandbox support. OpenCode documents its own command and permission interfaces. [OpenAI Codex noninteractive mode](https://developers.openai.com/codex/noninteractive/) · [Google Antigravity headless CLI](https://antigravity.google/docs/cli/headless/) · [Antigravity sandbox](https://antigravity.google/docs/cli-sandbox/) · [OpenCode CLI](https://opencode.ai/docs/cli/) · [OpenCode permissions](https://opencode.ai/docs/permissions/)

## Configuration

- `ULTRON_CODING_AGENT` sets the default to `auto`, `codex`, `antigravity` or `opencode`. An explicit per-task agent overrides this setting.
- Codex installed through the Windows app package is detected automatically. For a separate official CLI installation, set `ULTRON_CODEX_EXE` to the full local path of its `codex.exe`. Keep the executable outside the project.
- Codex normally uses its default model. To select an entry advertised by the installed CLI, set `ULTRON_CODEX_MODEL` to an identifier from `codex debug models --bundled`. A bundled entry describes the binary's catalog. Account entitlement and quota take effect when the provider receives a request.
- Check subscription sign-in with `codex login status`. Use the official CLI if sign-in is needed. Ultron reads the status result and keeps the login with Codex. [Codex authentication](https://developers.openai.com/codex/auth/)

## What Ultron checks

1. Ultron validates the selected local checkout and mutually excludes overlapping writing tasks in the same desktop process. Keep separate worktrees for independent writers.
2. The adapter launches a harmless command using the native Windows Codex sandbox and its explicit permission profile. Only a successful probe permits a coding turn. Task input uses standard input, and cancellation closes the Windows job that owns the child process tree.
3. Ultron walks the project with bounded local ignore rules and hashes its ordinary, nonignored files at task start. Existing work is part of the baseline. Local issue or handover filenames matching a user-supplied issue number can guide the worker to the previous work. Repository prose is confined to the selected project. Use an issue description in the objective if the issue exists only in a remote tracker.
4. Each pass runs in the authorized checkout. An existing Codex session ID is required for follow-ups. The coding sandbox denies network access for its tools and blocks Git metadata, common credential paths and local agent configuration. The Python inventory runs locally and skips Git and credential metadata. Review the checkout before selecting it, since credentials embedded in ordinary source files have no universal filename. [Codex permission profiles](https://developers.openai.com/codex/permissions/)
5. The desktop compares the new worktree against the baseline and independently runs Python tests in a read-only MXC sandbox. The fixed runner uses pytest when installed in the base interpreter. Otherwise it supports standard-library unittest cases and zero-argument test functions. It requires an existing, preserved suite under `tests/` and captures test outcome identifiers. For repair objectives, existing failures must turn into passes for the same cases. Unsupported test layouts, changed baseline tests, a checkout exceeding 5,000 paths or 128 MiB, and inconclusive checks produce an unverified or blocked result.
6. Gemini reviews the worker report and local check summary. Ultron can request another bounded pass. A passing result needs observable changes, passing independent checks, acceptance by the reviewer and a final unchanged inventory after review. Strict workflow dependencies stay blocked on any incomplete result. The user receives change counts, test outcomes and the worker's attributed report. Passing regressions cover the exercised behavior.

Project files, prompts and tests can contain sensitive information. The approval identifies that project context goes to the selected coding provider and the resulting report goes to Gemini. Provider use counts against the applicable account limits. A task leaves changes in the selected checkout for local inspection.

## Validation and limitations

Use `python -m pytest -q tests/test_coding_tasks.py` in the prepared Ultron development environment. The Windows fixture creates an isolated Git checkout, compares a pre-existing worktree and exercises an actual failing-then-passing pytest case using only generated code. CLI turn and review fixtures exercise session continuation, denial, bounded retries and dependency blocking.

Use `.\.venv\Scripts\python.exe -E -s -m tests.windows_coding_smoke` to repeat the production-runtime isolation and regression checks. The signed-in CLI fixed a synthetic issue and the same regression case changed from failing to passing. A packaged Ultron distribution also needs a supported independent test interpreter to verify a coding result. The `review_project` step starts a fresh Codex turn with read-only project access and compares worktree hashes, including ignored ordinary files, before and after. Consult the [remediation report](runtime_audit/REMEDIATION_RESULTS.md) for the observed provider and review outcomes.
