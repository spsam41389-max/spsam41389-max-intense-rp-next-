# Analysis: PySide6 QWebEngineView MachPortRendezvousServer Sandbox Crash on macOS

## Findings

1. **QApplication Initialization**:
   - Located in `main.py` at line 4788: `app = QApplication(sys.argv)`.
   - Arguments passed to the Qt event loop and the Chromium browser backend are derived from `sys.argv`.

2. **QWebEngineView Initializations**:
   - **Inline DeepLore Cartographer Tab**: Initialized in `main.py` at line 793: `self.deeplore_view = QWebEngineView()`.
   - **Relationship Graph Window**: Initialized in `ui/windows/deeplore_graph_window.py` at line 24: `self.web_view = QWebEngineView()`.

3. **Current Sandbox Configuration**:
   - In `main.py` at lines 4-5:
     ```python
     os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
     os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"
     ```
   - While these environment variables are set before PySide6 widgets are imported, they can fail to bypass the Chromium Mach port sandbox restrictions on macOS because macOS System Integrity Protection (SIP) or internal Qt process spawning mechanisms may strip/ignore environment variables for spawned helper processes (`QtWebEngineProcess`).

---

## Logic Chain

1. **Mach Port Bootstrap Restrictions**: On macOS, Chromium helper processes communicate with the main browser process via Mach IPC. The helper process attempts to resolve communication ports using the system bootstrap namespace (`MachPortRendezvousServer`).
2. **Crash Mechanism**: Under macOS sandbox restrictions, the helper process is denied access to register or lookup Mach ports in the parent bootstrap namespace, triggering a fatal assertion:
   ```
   [FATAL:mach_port_rendezvous.cc(134)] Check failed: false. Mach port rendezvous failed.
   ```
   This immediately terminates the helper process, rendering the inline Cartographer tab blank or causing a segmentation fault in the main application.
3. **Bypass Strategy**:
   - **Environment Variable**: Setting `QTWEBENGINE_DISABLE_SANDBOX=1` disables the sandbox at the Qt layer.
   - **Command-Line Arguments**: Appending `--no-sandbox` to the command line arguments passed to `QApplication` guarantees that Chromium receives the flag directly. Unlike environment variables, command-line arguments are forwarded to helper processes by the Qt framework and are not stripped by macOS System Integrity Protection (SIP).
   - **Unified Application**: Applying both ensures high reliability.

---

## Proposed Code Changes

### Target: `main.py`
**Line Range**: 4781-4789

**Before**:
```python
    remaining_args, delete_updater, updater_path, clear_flags, fake_update, debug_widget_shows, extra_debug_logs = _parse_update_cleanup_args(sys.argv[1:])
    sys.argv = [sys.argv[0]] + remaining_args
    Logger.set_extra_debug_logs_enabled(extra_debug_logs)

    if clear_flags:
        sys.exit(0 if _clear_app_flags() else 1)

    app = QApplication(sys.argv)
```

**After**:
```python
    remaining_args, delete_updater, updater_path, clear_flags, fake_update, debug_widget_shows, extra_debug_logs = _parse_update_cleanup_args(sys.argv[1:])
    sys.argv = [sys.argv[0]] + remaining_args
    Logger.set_extra_debug_logs_enabled(extra_debug_logs)

    if clear_flags:
        sys.exit(0 if _clear_app_flags() else 1)

    # Pass --no-sandbox to PySide6/Chromium arguments to bypass Mach port sandbox restrictions on macOS
    if sys.platform == "darwin":
        if "--no-sandbox" not in sys.argv:
            sys.argv.append("--no-sandbox")

    app = QApplication(sys.argv)
```

---

## Verification against PROJECT.md Interface Contracts

- **Environment Contract**:
  - `QTWEBENGINE_DISABLE_SANDBOX=1` remains set in `os.environ` before any PySide6 imports or `QApplication` initialization in `main.py`. This fully satisfies the requirement: *"System environment variables must configure `QTWEBENGINE_DISABLE_SANDBOX=1` before `QApplication` initialization in `main.py`."*
- **Arguments Contract**:
  - Appending `--no-sandbox` to `sys.argv` before `app = QApplication(sys.argv)` is called ensures arguments are passed to the Qt application before WebEngine gets initialized. This fully satisfies the requirement: *"Alternatively or additionally, PySide6/Chromium arguments (e.g. `--no-sandbox`) must be passed to the Qt application before WebEngine gets initialized."*
- **Conclusion**: The proposed changes strictly comply with the layout and interface contracts of `PROJECT.md`.
