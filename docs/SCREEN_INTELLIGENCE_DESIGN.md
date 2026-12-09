# Windows window inspection and Notepad actions

The native Windows HUD can read a short document from a selected Microsoft Notepad window, find and select a phrase, and create a new text file that it opens and verifies in Notepad. Gemini can request a local document review or a new note. A native dialog controls each disclosure and file creation.

## Use on Windows

- Open a short test file in Microsoft Notepad. Choose **Inspect window**, select the named window and choose **Inspect locally**. Choose **Find and select text** to select a unique literal phrase from the preview. ULTRON reads the selection back before reporting success.
- To explain an error, put the non-sensitive diagnostic in Notepad and select the relevant text. Choose **Share capture → Notepad document text**. Review the exact excerpt and choose **Share text with Gemini**. With an empty selection, the preview contains the bounded document. A spoken request to explain selected Notepad text opens the same native review.
- **Share capture → Notepad document frame** requests a paint of the document control into private memory. A separate native preview asks before sending one frame to the active desktop conversation. Current Windows 11 Notepad returned a blank paint in our test. Use the text option on that edition. Camera sharing retains its one-frame approval.
- Choose **New note** or ask ULTRON to create a short Notepad note. Choose a new local filename ending in `.txt`, review the full path and plain text, and approve creation. ULTRON saves and verifies the UTF-8 file and opens it in Notepad. Select the matching window for an optional local text comparison. Disk verification and visible-editor verification have separate outcomes.
- Open **Workflow** to inspect the current objective, step results and prior statuses. Pause stops new steps from starting. Resume continues the workflow. Cancel requests termination of outstanding work. Clear **Allow autonomous workflows and coding delegation for this session** to disable autonomous work. The environment can lock this setting. **Workspace → Export new file** exports desktop text or Markdown, or an internally generated HTML presentation, to a new filename with the original extension.

## Observation and authority

Discovery checks visible, enabled, non-minimized top-level windows for the Notepad class, a Microsoft system or WindowsApps image location, process creation time, account, session and elevation. Eligible titles appear in the local selector. Document text is read only after selection or explicit verification of a newly created note.

The adapter reads documented Win32 edit-control messages for text and selection. It supports Edit and common Rich Edit classes, including RichEditD2DPT on Windows 11. It requires a single visible multiline document control owned by the selected process. A visible password edit, a protected display mode reported by Windows, a visible owned dialog, a disabled root or a non-default input desktop blocks inspection.

Limits are 4,096 UTF-16 units per document and 256 characters per find request. The adapter checks for common credential-like assignments before preview. Free-form text can still contain private information. The user sees the exact outgoing text locally and chooses what to share. A preview expires after 45 seconds. The adapter rechecks process identity, control handle, document-title digest, contents and selection before a share or selection. A changed tab title invalidates an otherwise identical preview. Rich Edit selection with ambiguous multiline CRLF offsets requires a first-line phrase or a cleared selection.

Control text and screenshots have no authority to request actions. Approved text reaches the desktop conversation in a field named `untrusted_text`. The reply omits the file path and window title. Live session, stop latch and native consent bind each share. Captures run on demand and stay in memory. The HUD status indicator marks window inspection. The adapter has no global keyboard injection, mouse-coordinate, clipboard, unrestricted process-launch, bulk OCR or screen-recording interface.

New notes use a locally chosen path and atomic Windows rename of a completely written temporary file. A collision refuses the write. Cancellation or a session change before commit removes the staged file. A later interruption leaves the verified file with the user and may prevent launch or visual verification. Only the fixed system Notepad executable receives the file path. The verifier normalizes line endings when comparing editor text with the approved file.

## Windows evidence

The focused command below uses disposable Win32 controls and offscreen Qt dialogs. It covers native text and paint, Unicode selection offsets, refusal before password-field reads, protected desktops, owned popups, stale content and titles, oversized documents, inert screen instructions, session replacement, workflow controls, export collisions and interrupted note staging. The synthetic control fixture substitutes an approved target identity for its own test process. A separate test confirms that a Python executable fails the production image allowlist.

```powershell
.\.venv\Scripts\python.exe -m unittest -q tests.test_window_observation tests.test_qt
```

Two live probes on December 9, 2026 exercised installed Windows 11 Notepad with uniquely named disposable text files. The production selector recognized the matching tab, returned the expected two-line text, selected a unique first-line phrase and verified the actual selection. The native frame call declined a blank RichEditD2DPT paint. A classic Win32 Edit fixture rendered a nonblank frame. The probes closed only the matching temporary tabs and removed their files. The full-size scrollable preview decodes the exact JPEG bytes that will be shared.

Foreground inspection now previews the application and title for native consent before sharing. For a blank Notepad control paint, the frame preview renders the previously verified document text with a visible reconstruction label. The adapter uses document-relative native text operations and renders within the document control. Multi-monitor and mixed-DPI hardware, live Gemini interpretation, camera capture and other applications remain outside these checks. A selected Notepad snippet can supply error text to the model. Reading arbitrary terminal errors, browser pages, agent-app windows or custom-rendered dialogs requires additional app-specific adapters. Windows UI Automation was exercised for fixture-tab cleanup. The production adapter uses bounded Win32 messages.

For message semantics, see [Microsoft’s edit-control selection reference](https://learn.microsoft.com/en-us/windows/win32/controls/em-getsel), [control painting reference](https://learn.microsoft.com/en-us/windows/win32/gdi/wm-printclient) and [message timeout reference](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendmessagetimeoutw).
