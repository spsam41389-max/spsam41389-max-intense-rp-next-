# Analysis: macOS PySide6 QWebEngineView MachPortRendezvousServer Sandbox Crash

## Core Findings

On macOS, launching `QWebEngineView` inside PySide6 causes the application to crash instantly when attempting to render web pages (such as clicking the DeepLore tab or opening the Relationship Graph). 

The crash is triggered by Chromium's sandbox helper process (`QtWebEngineProcess`). The helper process tries to establish a Mach port connection back to the parent process via macOS's bootstrap server. Since Python-spawned environments and frozen PyInstaller app bundles lack proper macOS sandboxing entitlements and code-signing configurations, the operating system blocks this Mach port registration, resulting in a crash with the following or similar error:
`[ERROR:mach_port_rendezvous.cc(310)] Mach send failed: (os/kern) invalid capability (20)`

To bypass this restriction, the Chromium sandbox must be completely disabled. This is accomplished via two mechanisms:
1. Setting the `QTWEBENGINE_DISABLE_SANDBOX` environment variable to `1`.
2. Passing the `--no-sandbox` command-line argument to `QApplication` so that Qt propagates the flag to the spawned `QtWebEngineProcess` helper executable.

Currently, environment variables are set at the top of `main.py`, but `--no-sandbox` is not passed to `QApplication` in `sys.argv`. Furthermore, if `ui/windows/deeplore_graph_window.py` is imported or tests run outside `main.py`'s flow, the environment variables might not be set in time before the QtWebEngine library loads.

---

## Technical Logic Chain

1. **Observation 1**: `QWebEngineView` is imported and instantiated in two files:
   - `main.py:25` (`from PySide6.QtWebEngineWidgets import QWebEngineView`) and instantiated at line 793 (`self.deeplore_view = QWebEngineView()`).
   - `ui/windows/deeplore_graph_window.py:4` (`from PySide6.QtWebEngineWidgets import QWebEngineView`) and instantiated at line 24 (`self.web_view = QWebEngineView()`).
2. **Observation 2**: `QApplication` is initialized at `main.py:4788` with `app = QApplication(sys.argv)`.
3. **Observation 3**: In `main.py`, `sys.argv` is parsed and filtered via `_parse_update_cleanup_args` (lines 4781-4782), but the resulting list passed to `QApplication` does not guarantee the presence of `--no-sandbox` on macOS.
4. **Observation 4**: In `ui/windows/deeplore_graph_window.py`, there is no sandboxing configuration at all. If imported or instantiated in a separate thread or process context where `main.py` was not run, it crashes.
5. **Deduction**: We need a bulletproof, redundant fix that:
   - Modifies `sys.argv` at the very beginning of application initialization.
   - Re-verifies and appends `--no-sandbox` to `sys.argv` right before `QApplication` is instantiated.
   - Configures the same environment variables and `sys.argv` parameters in `ui/windows/deeplore_graph_window.py` prior to importing PySide6 modules to guard any standalone module usage.

---

## Exact Proposed Changes

### Change 1: `main.py` - Top of the file (Import Protection)
Ensure macOS-specific sandbox bypass arguments are added to `sys.argv` as early as possible.

**Before (Lines 1-6):**
```python
import sys
import os
# Disable WebEngine sandbox to avoid mach_port_rendezvous permission crash on macOS
os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"

import asyncio
```

**After:**
```python
import sys
import os
# Disable WebEngine sandbox to avoid mach_port_rendezvous permission crash on macOS
os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"
if sys.platform == "darwin":
    if "--no-sandbox" not in sys.argv:
        sys.argv.append("--no-sandbox")

import asyncio
```

### Change 2: `main.py` - `main()` function (QApplication Construction)
Ensure arguments are not filtered out by parser logic and `--no-sandbox` is explicitly present when creating `QApplication`.

**Before (Lines 4787-4788):**
```python
    if clear_flags:
        sys.exit(0 if _clear_app_flags() else 1)

    app = QApplication(sys.argv)
```

**After:**
```python
    if clear_flags:
        sys.exit(0 if _clear_app_flags() else 1)

    if sys.platform == "darwin":
        if "--no-sandbox" not in sys.argv:
            sys.argv.append("--no-sandbox")

    app = QApplication(sys.argv)
```

### Change 3: `ui/windows/deeplore_graph_window.py` - Top of the file (Module Guard)
Ensure that if this module is imported or run independently, the sandbox configuration is loaded before PySide6 modules initialize.

**Before (Lines 1-4):**
```python
import sys
from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QMessageBox
from PySide6.QtCore import QUrl, Qt
from PySide6.QtWebEngineWidgets import QWebEngineView
```

**After:**
```python
import sys
import os

if sys.platform == "darwin":
    os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"
    if "--no-sandbox" not in sys.argv:
        sys.argv.append("--no-sandbox")

from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QMessageBox
from PySide6.QtCore import QUrl, Qt
from PySide6.QtWebEngineWidgets import QWebEngineView
```

---

## Verification and Compliance

### Interface Contracts Verification (`PROJECT.md`)
The changes strictly adhere to the contracts defined in `PROJECT.md`:
1. `QTWEBENGINE_DISABLE_SANDBOX=1` is configured in `os.environ` before `QApplication` starts.
2. `--no-sandbox` is appended to `sys.argv` before `QApplication` starts and before `QtWebEngine` loads, allowing Chromium to consume this flag.
No other files are modified, satisfying workspace folder limitations (we only write reports in our designated subfolder).

### Independent Verification Steps
1. Run the application on macOS.
2. Click on the "DeepLore" tab or navigate to Settings -> "Open DeepLore Graph".
3. Check the application output logs to verify no `mach_port_rendezvous` errors occur, and that the render view successfully displays the Cartographer UI / graph visualizer.
