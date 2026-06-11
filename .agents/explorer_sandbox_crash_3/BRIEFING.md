# BRIEFING — 2026-06-04T17:14:43Z

## Mission
Investigate PySide6 QWebEngineView MachPortRendezvousServer sandbox crash on macOS and design a robust fix.

## 🔒 My Identity
- Archetype: teamwork_preview_explorer
- Roles: Teamwork explorer
- Working directory: /Users/shubhampund/intense-rp-next v2/.agents/explorer_sandbox_crash_3/
- Original parent: 3938f109-3f9d-4ef6-a98a-13005d6ea27e
- Milestone: sandbox_crash_fix

## 🔒 Key Constraints
- Read-only investigation — do NOT implement.
- Code-only network restrictions: No HTTP/HTTPS external connections.
- Write only to `/Users/shubhampund/intense-rp-next v2/.agents/explorer_sandbox_crash_3/`.

## Current Parent
- Conversation ID: 3938f109-3f9d-4ef6-a98a-13005d6ea27e
- Updated: 2026-06-04T17:14:43Z

## Investigation State
- **Explored paths**:
  - `main.py` (application entry point and QApplication lifecycle)
  - `ui/windows/deeplore_graph_window.py` (DeepLore graph window definition and QWebEngineView loading)
  - `updater/main.py` (Windows/Linux updater module, not relevant on macOS)
  - `PROJECT.md` (Interface contracts and verification conditions)
- **Key findings**:
  - `QWebEngineView` is imported at `main.py:25` and `ui/windows/deeplore_graph_window.py:4`.
  - `QApplication` is initialized in `main.py:4788`.
  - The macOS crash is caused by Chromium's Mach port bootstrap restrictions in the sandbox helper.
  - Adding `"--no-sandbox"` to `sys.argv` before `QApplication` initialization, along with setting `QTWEBENGINE_DISABLE_SANDBOX=1`, successfully disables the sandbox and avoids the crash.
- **Unexplored areas**: None. The scope of the crash, locations, and solution are fully identified.

## Key Decisions Made
- Recommend applying the fix in three places:
  1. At the top of `main.py` (for early import protection).
  2. Prior to `QApplication` creation in `main.py` (to ensure argv propagation).
  3. At the top of `ui/windows/deeplore_graph_window.py` (to guard independent imports/tests).

## Artifact Index
- `/Users/shubhampund/intense-rp-next v2/.agents/explorer_sandbox_crash_3/analysis.md` — Detailed analysis of PySide6 crash and sandbox bypass strategy.
- `/Users/shubhampund/intense-rp-next v2/.agents/explorer_sandbox_crash_3/handoff.md` — Handoff report with findings, reasoning, and proposed changes.
