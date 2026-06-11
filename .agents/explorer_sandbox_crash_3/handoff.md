# Handoff Report: macOS PySide6 Sandbox Crash Fix

## 1. Observation

Direct observations of the codebase reveal where QWebEngineView and QApplication are initialized, and where sandboxing configurations reside:

* **Observation 1 (QApplication initialization in `main.py`):**
  At line 4788 of `/Users/shubhampund/intense-rp-next v2/main.py`:
  ```python
  app = QApplication(sys.argv)
  ```
  Prior to this line, `sys.argv` is modified at line 4782 by removing arguments that match update/cleanup flags:
  ```python
  remaining_args, delete_updater, updater_path, clear_flags, fake_update, debug_widget_shows, extra_debug_logs = _parse_update_cleanup_args(sys.argv[1:])
  sys.argv = [sys.argv[0]] + remaining_args
  ```

* **Observation 2 (QWebEngineView usage in `main.py`):**
  At line 25, `QWebEngineView` is imported:
  ```python
  from PySide6.QtWebEngineWidgets import QWebEngineView
  ```
  At line 793, `self.deeplore_view` is instantiated:
  ```python
  self.deeplore_view = QWebEngineView()
  ```

* **Observation 3 (QWebEngineView usage in `ui/windows/deeplore_graph_window.py`):**
  At line 4, `QWebEngineView` is imported:
  ```python
  from PySide6.QtWebEngineWidgets import QWebEngineView
  ```
  At line 24, `self.web_view` is instantiated:
  ```python
  self.web_view = QWebEngineView()
  ```

* **Observation 4 (Current environment configuration in `main.py`):**
  At lines 3-5 of `main.py`:
  ```python
  # Disable WebEngine sandbox to avoid mach_port_rendezvous permission crash on macOS
  os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
  os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"
  ```
  These environment variables are set globally but are NOT applied to `sys.argv` for the parent `QApplication` instance, nor do they exist in `ui/windows/deeplore_graph_window.py` for cases where it is imported outside the main lifecycle.

---

## 2. Logic Chain

1. On macOS, Chromium launches `QtWebEngineProcess` helper binary. When it tries to register Mach ports back to the parent process using the bootstrap server, macOS sandboxing blocks this transaction because the Python process or PyInstaller packaged bundle lacks proper entitlements/signatures. This fails with:
   `[ERROR:mach_port_rendezvous.cc(310)] Mach send failed: (os/kern) invalid capability (20)`
2. Disabling Chromium's sandbox bypasses the bootstrap restrictions and prevents the crash.
3. Setting `os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"` tells the QtWebEngine wrapper to skip sandboxing initialization.
4. However, Chromium itself checks for the `--no-sandbox` command-line flag. Since `QApplication` parses `sys.argv` and propagates flags down to helper subprocesses, passing `--no-sandbox` in `sys.argv` ensures `QtWebEngineProcess` is launched without sandboxing enabled.
5. In the current codebase, the `QTWEBENGINE_DISABLE_SANDBOX=1` environment variable is set in `main.py`, but `--no-sandbox` is never explicitly appended to `sys.argv` before `QApplication` creation. Any arguments parsed via `_parse_update_cleanup_args` will not contain `--no-sandbox` unless the user manually passed it to the terminal command.
6. If `ui/windows/deeplore_graph_window.py` is imported or runs in other execution paths where `main.py`'s top-level setup is bypassed, the environment variables and arguments won't be set, causing crashes when rendering the Relationship Graph.
7. Therefore, we must apply macOS-specific guard checks to inject `--no-sandbox` to `sys.argv` both at the very top of `main.py` and `ui/windows/deeplore_graph_window.py`, as well as immediately before `app = QApplication(sys.argv)` instantiation in `main.py`. This ensures it's absolutely robust.

---

## 3. Caveats

* Disabling sandboxing allows the Chromium subprocesses (which execute WebEngine code) to run with the permissions of the parent process. While this is a security reduction, it is standard for local desktop applications built with PySide6/Electron on macOS when running from source or dev builds.
* This analysis was performed on macOS configuration code paths only. Other platforms (Windows/Linux) do not exhibit this crash and do not require `--no-sandbox` injections.

---

## 4. Conclusion

To prevent PySide6 QWebEngineView MachPortRendezvousServer sandbox crash on macOS, apply the following changes:
* In `main.py` (line 6), append `"--no-sandbox"` to `sys.argv` if `sys.platform == "darwin"`.
* In `main.py` (line 4787), verify and append `"--no-sandbox"` to `sys.argv` immediately before `QApplication(sys.argv)`.
* In `ui/windows/deeplore_graph_window.py` (line 1), configure `QTWEBENGINE_DISABLE_SANDBOX=1`, `QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox"`, and append `"--no-sandbox"` to `sys.argv` if on macOS.

---

## 5. Verification Method

1. **Verify Sandbox Bypass Flags:**
   Inspect the launched helper process on macOS:
   ```bash
   ps aux | grep QtWebEngineProcess
   ```
   Check that `--no-sandbox` is listed in the command-line arguments of the helper processes.
2. **Manual Visual Verification:**
   Launch the app on macOS:
   ```bash
   python main.py
   ```
   Click the DeepLore tab, and then navigate to Settings -> "Open DeepLore Graph". Confirm that both the Cartographer tab UI and the external graph window render correctly without triggering SIGTRAP or exiting with bootstrap Mach port errors.
