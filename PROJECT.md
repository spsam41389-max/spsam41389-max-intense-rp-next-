# Project: Intense RP Next QWebEngineView Crash Fix

## Architecture
- Main Application: `main.py` initializes the PySide6 application and runs the main event loop.
- DeepLore Tab: `self.deeplore_view` is a `QWebEngineView` that displays the Cartographer UI.
- Relationship Graph: `ui/windows/deeplore_graph_window.py` opens a separate window with a `QWebEngineView` to render the relationship graph.
- On macOS, initializing `QWebEngineView` triggers Chromium's sandbox, which fails with MachPortRendezvousServer rendezvous server errors under PySide6.

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 1 | Sandbox Environment Bypass | Configure the application process to bypass Chromium's Mach port sandbox bootstrap restrictions on macOS, eliminating rendezvous server permission errors. | none | DONE |
| 2 | Render Web Content Safely | Ensure both the inline Cartographer tab and the external relationship graph window load their local uvicorn resources successfully. | M1 | DONE |

## Interface Contracts
- Environment: System environment variables must configure `QTWEBENGINE_DISABLE_SANDBOX=1` before `QApplication` initialization in `main.py`.
- Arguments: Alternatively or additionally, PySide6/Chromium arguments (e.g. `--no-sandbox`) must be passed to the Qt application before WebEngine gets initialized.
