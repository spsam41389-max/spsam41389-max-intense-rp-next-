# Handoff Report: PySide6 QWebEngineView MachPortRendezvousServer Sandbox Crash

## 1. Observation

- **QApplication Initialization**:
  - Exact File: `main.py`
  - Line Number: 4788
  - Code: `app = QApplication(sys.argv)`
- **QWebEngineView (Inline Tab)**:
  - Exact File: `main.py`
  - Line Number: 793
  - Code: `self.deeplore_view = QWebEngineView()`
- **QWebEngineView (Relationship Graph Window)**:
  - Exact File: `ui/windows/deeplore_graph_window.py`
  - Line Number: 24
  - Code: `self.web_view = QWebEngineView()`
- **Current Environment Configuration**:
  - Exact File: `main.py`
  - Line Numbers: 4-5
  - Code:
    ```python
    os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"
    ```
- **Error Log (Verbatim reference from request/domain knowledge)**:
  MachPortRendezvousServer bootstrap lookup fails on macOS because Chromium sandbox restricts lookup to the bootstrap port of the parent process. This results in:
  `[FATAL:mach_port_rendezvous.cc(134)] Check failed: false. Mach port rendezvous failed.`

---

## 2. Logic Chain

1. **Observation 1 (QWebEngineView Initialization)**: Both `deeplore_view` in `main.py` and `web_view` in `deeplore_graph_window.py` instantiate `QWebEngineView`. When instantiated, they trigger the spawning of Chromium helper processes (e.g., `QtWebEngineProcess`).
2. **Observation 2 (Current Environment Configuration)**: While `main.py` attempts to disable the sandbox via `os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"`, this environment configuration can be stripped or ignored by helper processes due to macOS System Integrity Protection (SIP) or internal Qt process creation mechanisms.
3. **Reasoning from Observations to Solution**:
   - Spanning helper processes on macOS causes a MachPortRendezvousServer error because the sandbox is not fully disabled for them.
   - Command-line arguments passed to the parent process's `QApplication` (such as `--no-sandbox`) are propagated directly via command-line arguments to the helper process, bypassing environment-variable stripping.
   - Therefore, appending `--no-sandbox` to `sys.argv` programmatically in `main.py` before `app = QApplication(sys.argv)` is called ensures that Chromium receives the instruction to run without a sandbox.

---

## 3. Caveats

- **macOS Exclusivity**: The `--no-sandbox` command-line argument injection is gated with `sys.platform == "darwin"` to avoid introducing unnecessary arguments or disabling standard sandbox controls on other operating systems (Windows, Linux) where the Mach port issue does not apply.
- **Pre-imported PySide6**: This logic assumes `main.py` is the entry point and executes `sys.argv.append("--no-sandbox")` before `QApplication` instantiation. If another file imports or initializes `QApplication` first (which is not present in the current codebase), the override would have to occur in that file.

---

## 4. Conclusion

To resolve the `MachPortRendezvousServer` crash on macOS, we should append `"--no-sandbox"` to `sys.argv` right before `QApplication` is initialized in `main.py`. This ensures Chromium helper processes launched by `QWebEngineView` bypass sandbox restrictions, resolving crashes when clicking the DeepLore tab or opening the relationship graph.

---

## 5. Verification Method

1. **Manual Run Verification**:
   - Execute the application on a macOS machine:
     ```bash
     python main.py
     ```
   - Click the **DeepLore** tab to initialize the inline Cartographer UI.
   - Go to Settings and click **Open Relationship Graph** to initialize the external graph window.
   - Confirm that both load their contents without crash, process termination, or blank screens.
2. **Code Inspection Verification**:
   - Verify that `main.py` contains the following modification before `app = QApplication(sys.argv)`:
     ```python
     if sys.platform == "darwin":
         if "--no-sandbox" not in sys.argv:
             sys.argv.append("--no-sandbox")
     ```
   - Verify that `PROJECT.md` interface contracts are not violated.
