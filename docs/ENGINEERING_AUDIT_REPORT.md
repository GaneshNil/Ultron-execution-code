# Phase 1 engineering audit and implementation

The baseline was clean at `c414b087614c33653c6d1a7aa57304e44592fac8`. Its 53 tracked files included 39 Python modules, three batch launchers, the setup script, Gemini declarations and prompt, two dashboard templates, vendored CryptoJS and two TLS identities. There was no earlier phase handover or checked-in test suite. Static characterization preceded execution of the replacement controls.

## Runtime and architecture decision

The desktop entry point is `main.main`. PyQt handles local interaction on its main thread. An asyncio worker owns Gemini connections, device sessions and the Uvicorn listener. The model sees declarations derived from the same allowlist that validates calls. Native dialogs alone can approve pending actions. Phone conversations have their own Gemini connection and receive neither desktop memory nor host tools. The optional wake service is a separate explicitly started process.

**Decision.** Use a modular in-process policy and private SQLite workspace. A queue containing arbitrary strings shared by desktop and phones lost requester identity. An opaque workspace name and stored bytes avoid extraction, junction and replacement races associated with passing caller-supplied paths to desktop applications. SQLite transactions preserve old content on quota errors or conflicts. A per-device copy consumes quota and must be deliberately promoted before desktop AI can read it. This limits directory-tree and binary-document interoperability.

**Rejected alternatives.** Adding another prompt to model-generated Python would still leave host authority with the interpreter. Wrapper-only authorization would leave old executable helpers importable. A venv provides dependency hygiene but cannot contain generated code. Process isolation, VM integration, deep local providers and Linux desktop integration were deferred. Reviewed legacy paths are preserved in Git for incremental restoration.

## Entry points and dependencies

| Source | Data destination and authority |
|---|---|
| Local HUD and PC microphone | Desktop Gemini Live. PC microphone starts off. Screen or camera sends one reviewed frame to the current conversation. |
| Gemini tool response | Registry, validation, optional exact preview, claim, fixed Windows adapter or workspace. |
| Public browser | Pairing page and static JS. Private operations use origin-bound proof and device capability. |
| Phone input and files | Per-device queue and provider connection, or scoped workspace. No implicit filename-to-host mapping. |
| System monitor, startup briefing and proactive timer | Read-only host telemetry, local notification, or existing desktop conversation. Model responses still go through policy. |
| Setup and wake launchers | Explicit local install from hashed wheels, fixed interpreter and script. Wake service asks before external speech recognition. |
| Other integrations | Playwright real-profile automation, unrestricted send, shell/settings, task scheduling, game operations, alternate STT/TTS/LLM and dormant record managers are gated before import side effects. |

See the review matrix for corrections made after the independent snapshot, and the feature matrices for compatibility limits. [Review resolution](REVIEW_RESOLUTION_MATRIX.md) · [Dependencies](FEATURE_DEPENDENCY_MATRIX.md)
