---
icon: providers/grok
---

# :providers-grok: Grok Behavior

**Status**: Functional (with web-UI caveats)

Grok (xAI) support uses full browser automation against grok.com (X SSO), NDJSON interception (or DOM fallback), and most grok_behavior settings. It is production-usable but the web UI changes often, so some selectors, model names, and stream shapes may require occasional adaptation. Subprocess isolation disables the advanced route-based stream duplication (falls back to DOM scraping automatically).

## Current capabilities

- Provider appears in the selector, Credential Manager, hotswap, loadouts, and parallel modes.
- Full `grok-auto`, `grok-chat`, `grok-reasoner` (plus universal `intenserp-*`) model IDs.
- Complete **Grok Behavior** panel:
  - Model (Auto / Grok 4 / Grok 3 / Fast / Expert / Heavy / ... ) + UI picker automation
  - Enable Thinking + Send Thinking (`<think>` wrapping for isThinking/reasoning parts)
  - Enable Search / DeepSearch + combined reasoning note
  - Send As Text File (+ message + timeouts)
  - Anti-Censorship (suppresses common refusal phrases in the emitted stream)
  - Reuse Matching Chat (clean regeneration) + Search Older Matching Chats (multi-slot) + Auto-delete chats + Repetition Buster
  - Project ID support
  - **Narrative Style / Immersion Boost** (Standard / Enhanced / Literary / Deep Immersion) — stronger variants send much more detailed literary/novel-style instructions to combat flat or "dead" RP responses
- X SSO login (manual + credentials auto-login with some unusual-activity recovery)
- NDJSON interception (with pre-snapshot + httpx duplication to avoid tab freeze) **or** DOM-visible fallback (automatically used under subprocess isolation)
- RP formatting enforcement (improved), reasoning context carryover, character state tracking, quality validator
- File / vision attachment upload (multiple fallback strategies)

## Known characteristics & caveats

- Grok web UI and stream format change frequently — selectors and parser have many fallbacks + verbose logs.
- Route-based precise stream capture is disabled under default subprocess isolation (uses visible DOM text scraping as fallback; slightly less reliable for partial/early chunks but works).
- Clean regeneration and multi-slot reuse now properly compatible with the shared cache helpers.
- Anti-censorship is a best-effort refusal text filter (no replacement message config for Grok unlike AI Studio).
- Login is X.com SSO; persistent profiles + Patchright help, but captchas/2FA/unusual activity still require occasional manual steps.

## Known characteristics (from public reports)

- Streams are frequently NDJSON rather than traditional SSE.
- Reasoning content is emitted with an `isThinking`-style marker before the final answer.
- Login is X account SSO — persistent browser profiles work well.
- Strong anti-bot (Statsig + custom headers). The existing Patchright + persistent context approach used by other drivers should help.
- Grok web may expose different capabilities than the official xAI API (search depth, image understanding, rate limits, etc.).

## How to help test / develop

1. Select **Grok** as the provider.
2. Exercise the various grok_behavior toggles (thinking + send_thinking, search, file mode, clean regen, anti-censorship, auto-delete, multi-slot, model picker).
3. Watch logs for "Grok:" lines, especially around interception vs "DOM fallback", login, model select, and any "failed" warnings.
4. When the web UI or streams change (Grok updates frequently), the rich heuristics + fallbacks usually keep things working, but new selectors or JSON shapes can be contributed as patches.
5. Report reproduction steps + relevant log snippets (the driver is intentionally chatty on Grok paths).

The driver is actively maintained alongside the rest of the provider ecosystem.

## Related

- [Provider Support](../advanced/provider-support.md)
- Main docs for login, persistent sessions, and parallel modes.

---

**Back to providers list**: [Provider Support](../advanced/provider-support.md)
