# ADR 0002 — Persist native Windows HUD state in the private profile

The Qt WebEngine default profile is off the record. A real Windows test confirmed that an existing reminder survived within one process and disappeared when a new one opened the HUD.

Create a named Windows profile under the existing private application directory and flush it after the engine worker stops. Keep the page's exact local-resource interceptor. Use a memory-only HTTP cache and no persistent cookies. The paired browser keeps its own origin-local state. Non-Windows HUD testing keeps the existing temporary profile.

Using the default profile would continue losing native HUD reminders. Adding a custom reminder IPC/storage service could provide one cross-device scheduler, but would add authorization, migration and synchronization contracts beyond this release. The chosen profile adds an on-disk store for current HUD state and uses the existing Windows account boundary. Back up that folder under equivalent access controls before rollback.

An actual Windows seed/restore sequence verified normal process restart. Forced termination, filesystem corruption and profile portability remain unverified. [Qt profile documentation](https://doc.qt.io/qt-6/qwebengineprofile.html#defaultProfile)
