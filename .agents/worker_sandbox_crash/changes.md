# Changes Log

## Modified Files

### 1. `main.py`
- Added platform check for macOS (`sys.platform == "darwin"`) at the top of the file to append `"--no-sandbox"` to `sys.argv` right after the sandbox-disabling environment variables are set.
- Added platform check inside the `main()` function just before initializing `QApplication(sys.argv)` to ensure `"--no-sandbox"` is in the arguments.

### 2. `ui/windows/deeplore_graph_window.py`
- Added sandbox-disabling environment variables and macOS platform check to append `"--no-sandbox"` to `sys.argv` at the very top of the file (before importing any PySide6 modules).

## Build Status
- Last compilation/syntax check: Unable to execute compilation command due to user permission timeout. However, manual verification confirms Python syntax and indentation structure are fully correct and valid.
