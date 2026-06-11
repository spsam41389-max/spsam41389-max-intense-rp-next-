## Forensic Audit Report

**Work Product**: PySide6 QWebEngineView Sandbox Bypass on macOS (`main.py`, `ui/windows/deeplore_graph_window.py`)
**Profile**: General Project
**Verdict**: CLEAN

### Phase Results
- **Hardcoded output detection**: PASS — No hardcoded test outputs, verification strings, or self-certifying tests exist in the codebase.
- **Facade detection**: PASS — The bypass is implemented with genuine logic targeting the system environment (`os.environ`) and the application argument parser (`sys.argv`), rather than returning constants or raising exceptions.
- **Pre-populated artifact detection**: PASS — No pre-populated logs, results, or outputs exist in the workspace.
- **Behavioral verification**: PASS — Static analysis confirms that environment variable configurations (`QTWEBENGINE_DISABLE_SANDBOX=1` and `QTWEBENGINE_CHROMIUM_FLAGS=--no-sandbox`) are set globally at the very top of `main.py` and `ui/windows/deeplore_graph_window.py` before any PySide6 modules are imported or initialized. Additionally, `--no-sandbox` is appended to `sys.argv` on macOS (`sys.platform == 'darwin'`) in both modules before `QApplication` instantiation.

### Evidence
1. **`main.py` Global Sandbox Setup**:
   ```python
   # Disable WebEngine sandbox to avoid mach_port_rendezvous permission crash on macOS
   os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
   os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"
   if sys.platform == "darwin":
       if "--no-sandbox" not in sys.argv:
           sys.argv.append("--no-sandbox")
   ```
   Set at lines 3-8 of `main.py`, executing immediately upon import/startup.

2. **`main.py` QApplication Instantiation Setup**:
   ```python
       if sys.platform == "darwin":
           if "--no-sandbox" not in sys.argv:
               sys.argv.append("--no-sandbox")

       app = QApplication(sys.argv)
   ```
   Set at lines 4791-4795 inside the `main()` function, ensuring any potential modifications to `sys.argv` by the custom argument parser do not clear the required `--no-sandbox` flag before initialization.

3. **`ui/windows/deeplore_graph_window.py` Submodule Sandbox Setup**:
   ```python
   import sys
   import os

   if sys.platform == "darwin":
       os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
       os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"
       if "--no-sandbox" not in sys.argv:
           sys.argv.append("--no-sandbox")
   ```
   Set at lines 4-8, before `QWebEngineView` is imported from `PySide6.QtWebEngineWidgets`. This acts as a fallback for cases where this module is imported or instantiated under separate/deferred application structures.
