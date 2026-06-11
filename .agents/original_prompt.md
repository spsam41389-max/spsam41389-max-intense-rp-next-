# Original User Request

## Initial Request — 2026-06-04T17:13:41Z

Fixing the PySide6 QWebEngineView MachPortRendezvousServer sandbox crash on macOS when clicking the DeepLore tab or relationship graph.

Working directory: /Users/shubhampund/intense-rp-next v2

## Requirements

### R1. Sandbox Environment Bypass
Configure the application process to bypass Chromium's Mach port sandbox bootstrap restrictions on macOS, eliminating the rendezvous server permission errors.

### R2. Render Web Content Safely
Ensure both the inline Cartographer tab and the external relationship graph window load their local uvicorn resources successfully.

## Acceptance Criteria

### Execution & Stability
- [ ] PySide6 application launches without crash.
- [ ] Clicking the DeepLore tab displays the Cartographer UI without causing a segmentation fault.
- [ ] Opening the relationship graph window loads the network canvas without process termination.
