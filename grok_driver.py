"""
Grok driver for grok.com (xAI Grok web chat).

Targets grok.com / grok.x.ai via Playwright + stream interception (with DOM fallback).

Features:
- Full BaseDriver lifecycle, ECE accounts, persistent profiles, subprocess isolation (with graceful degradation)
- X SSO login (manual + basic auto)
- Composer drive + send/stop + model/think/search toggles + file upload fallbacks
- NDJSON stream parsing with isThinking/reasoning, <think> wrapping when send_thinking
- Anti-censorship suppression (basic refusal filter)
- Clean regeneration (fixed for compatibility), multi-slot chat reuse, auto-delete
- RP stream formatter (improved, less destructive), repetition buster, RP context carryover etc.
- Route interception when possible (otherwise DOM-visible fallback)

See grok-behavior docs and code comments for current web-UI quirks.
"""

import asyncio
import json
import re
import time
from typing import Any, Callable, Dict, List, Optional, Union

import httpx

from drivers.base_driver import BaseDriver
from drivers.providers import DriverProvider
from drivers.shared_utils import (
    COMMON_REQUEST_MACRO_ACTIONS,
    clear_clean_regeneration_cache,
    extract_macro_overrides,
    find_multi_slot_cache_entry,
    format_request_messages,
    read_clean_regeneration_state,
    read_multi_slot_cache_payload,
    remove_multi_slot_cache_entry,
    strip_macros_from_messages,
    upsert_multi_slot_cache_entry,
    write_clean_regeneration_state,
)
from utils.cache_manager import CacheManager
from utils.logger import Logger
from utils.model_ids import MODE_CHAT, MODE_REASONER, resolve_behavior_mode, is_supported_model_id
from utils.rp_features import (
    CharacterStateManager,
    ReasoningContextCarryover,
    ResponseQualityValidator,
)

class RPStreamFormatter:
    """
    On-the-fly formatter that enforces roleplay formatting (asterisks for action, quotes for dialogue).
    It processes stream chunks character by character, buffering actions until dialogue is reached.
    """
    def __init__(self):
        self.buffer = ""
        self.in_quotes = False

    def feed(self, text: str) -> str:
        if not text:
            return ""

        output = []
        for char in text:
            if char in ('"', '“', '”'):
                if not self.in_quotes:
                    # Transition from OUTSIDE to INSIDE quotes.
                    # Format accumulated outside buffer first.
                    if self.buffer:
                        output.append(self._format_outside_segment(self.buffer))
                        self.buffer = ""
                    self.in_quotes = True
                    output.append(char)
                else:
                    # Transition from INSIDE to OUTSIDE quotes.
                    self.in_quotes = False
                    output.append(char)
            else:
                if self.in_quotes:
                    output.append(char)
                else:
                    self.buffer += char
        return "".join(output)

    def flush(self) -> str:
        if self.buffer:
            res = self._format_outside_segment(self.buffer)
            self.buffer = ""
            return res
        return ""

    def _format_outside_segment(self, segment: str) -> str:
        if not segment.strip():
            return segment

        lines = segment.split('\n')
        formatted_lines = []
        for line in lines:
            if not line.strip():
                formatted_lines.append(line)
                continue

            # Preserve leading/trailing whitespaces of the line
            match = re.match(r"^(\s*)(.*?)(\s*)$", line, re.DOTALL)
            if match:
                leading, content, trailing = match.groups()
                # Only strip * from the *edges* of the visible content to avoid double-wrapping
                # when Grok already followed the *action* "dialogue" instruction.
                # This preserves inner **bold**, *emphasis*, or other markdown the model produced.
                core = content
                # lstrip/rstrip only asterisks (no global replace that destroyed intentional ones)
                core_stripped_edges = core.lstrip("*").rstrip("*")
                # If after edge strip there's still content and it didn't *look* already action-wrapped
                # on both sides, force the RP *wrap*.
                already_wrapped = (
                    core.strip().startswith("*")
                    and core.strip().endswith("*")
                    and len(core.strip()) > 2
                )
                if core_stripped_edges.strip() and not already_wrapped:
                    formatted_lines.append(f"{leading}*{core_stripped_edges}*{trailing}")
                else:
                    # keep original (including any * the model or prompt intended)
                    formatted_lines.append(line)
            else:
                formatted_lines.append(line)

        return "\n".join(formatted_lines)


class _GrokStreamParser:
    """
    NDJSON / streaming JSON parser tailored for Grok web responses.

    Grok often sends lines like:
      {"result": {"message": {"content": "..."}}, "isThinking": false, ...}
    or
      {"content": "...", "isThinking": true, ...}
    or other shapes with "delta", "text", "thinking", etc.

    We try several common paths and track whether we are in a thinking block.
    """

    def __init__(self):
        self._buffer = bytearray()
        self._emitted_content = ""
        self._emitted_thinking = ""
        self._in_thinking = False
        self.finish_seen = False
        self.provider_done = False

    def feed(self, chunk: bytes) -> List[Dict[str, Any]]:
        """Feed raw bytes. Returns list of parsed events: {"type": "content"|"thinking"|"done", "text": "..."}"""
        if not chunk:
            return []
        self._buffer.extend(chunk)
        events: List[Dict[str, Any]] = []

        while True:
            nl = self._buffer.find(b"\n")
            if nl == -1:
                break
            raw_line = bytes(self._buffer[:nl])
            del self._buffer[: nl + 1]
            line = raw_line.decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            evs = self._process_line(line)
            events.extend(evs)
        return events

    def _process_line(self, line: str) -> List[Dict[str, Any]]:
        events: List[Dict[str, Any]] = []
        try:
            data = json.loads(line)
        except Exception:
            # Not JSON, or partial — some streams wrap in "data: {...}"
            if line.startswith("data:"):
                try:
                    inner = line[5:].strip()
                    if inner and inner != "[DONE]":
                        data = json.loads(inner)
                    else:
                        if inner == "[DONE]":
                            self.provider_done = True
                            events.append({"type": "done"})
                        return events
                except Exception:
                    return events
            else:
                return events

        if not isinstance(data, dict):
            return events

        # Detect done / finish signals (do NOT early-return here; same packet may carry final text)
        if data.get("done") is True or data.get("isDone") or data.get("finished"):
            self.provider_done = True
            # will append done after text handling below (see end of method)

        # Common containers (walk a few levels for Grok's varying shapes)
        result = data.get("result") or data.get("response") or data
        message = result.get("message") if isinstance(result, dict) else None
        if not isinstance(message, dict):
            message = result if isinstance(result, dict) else data

        # Extract text candidates - deeper and more tolerant
        text = None
        containers = [message, result, data]
        for container in containers:
            if not isinstance(container, dict):
                continue
            for key in ("content", "text", "delta", "output", "message", "value"):
                val = container.get(key)
                if isinstance(val, str) and val.strip():
                    text = val
                    break
                if isinstance(val, dict):
                    for nk in ("content", "text", "delta", "value"):
                        if isinstance(val.get(nk), str) and val.get(nk).strip():
                            text = val.get(nk)
                            break
                    if text:
                        break
            if text:
                break

        # Some streams put the text at top level or inside choices[0].delta etc (defensive)
        if text is None:
            for k in ("content", "text", "delta"):
                if isinstance(data.get(k), str) and data.get(k).strip():
                    text = data.get(k)
                    break
        if text is None and isinstance(data.get("choices"), list) and data["choices"]:
            try:
                ch0 = data["choices"][0] or {}
                d = ch0.get("delta") or ch0
                for k in ("content", "text"):
                    if isinstance(d.get(k), str) and d.get(k).strip():
                        text = d.get(k)
                        break
            except Exception:
                pass

        # Thinking / reasoning detection - check multiple levels + containers
        is_thinking = False
        think_keys = ("isThinking", "is_thinking", "thinking", "isReasoning", "reasoning", "is_reasoning")
        for container in (data, result, message):
            if not isinstance(container, dict):
                continue
            for k in think_keys:
                v = container.get(k)
                if v is True or (isinstance(v, str) and v.lower() in ("true", "1", "yes")):
                    is_thinking = True
                    break
                if isinstance(v, dict):
                    # nested reasoning block may carry its own content
                    for nk in ("content", "text", "delta"):
                        if isinstance(v.get(nk), str) and v.get(nk).strip():
                            # promote nested text if we didn't have one yet
                            if text is None:
                                text = v.get(nk)
                            is_thinking = True
                            break
                if is_thinking:
                    break
            if is_thinking:
                break

        # Some Grok streams use a "type" or "role" field for the chunk kind
        if not is_thinking:
            typ = str(data.get("type") or data.get("role") or "").lower()
            if "think" in typ or "reason" in typ:
                is_thinking = True

        # If we found text inside a thinking container even without flag, treat as thinking
        if text and not is_thinking:
            # last-ditch: if any container had a thinking key that was truthy container
            for container in (data, result, message):
                if isinstance(container, dict):
                    for k in think_keys:
                        if container.get(k) and isinstance(container.get(k), (dict, bool)):
                            is_thinking = True
                            break

        if text and text.strip():
            if is_thinking:
                self._emitted_thinking += text
                self._in_thinking = True
                events.append({"type": "thinking", "text": text})
            else:
                if self._in_thinking:
                    self._in_thinking = False
                self._emitted_content += text
                events.append({"type": "content", "text": text})

        # Check for explicit finish in this object (multiple shapes)
        finish = data.get("finish_reason") or data.get("stop") or data.get("done") or data.get("isDone") or data.get("finished")
        if finish or (isinstance(finish, str) and finish):
            self.finish_seen = True
            events.append({"type": "done"})

        # If this object had a done flag but we also emitted text, the done will be in the list after
        if (data.get("done") is True or data.get("isDone") or data.get("finished")) and not any(e["type"] == "done" for e in events):
            self.provider_done = True
            events.append({"type": "done"})

        return events

    def get_full_content(self) -> str:
        return self._emitted_content

    def get_full_thinking(self) -> str:
        return self._emitted_thinking


class GrokDriver(BaseDriver):
    BASE_URL = "https://grok.com"
    CHAT_URL = "https://grok.com"
    INTERCEPT_FIRST_CHUNK_TIMEOUT_S = 50.0
    INTERCEPT_IDLE_TIMEOUT_S = 90.0
    LARGE_PROMPT_DIRECT_ENTRY_THRESHOLD = 1200
    LARGE_PROMPT_FILE_UPLOAD_THRESHOLD = 100000

    # Broad patterns — we log everything we see so we can tighten later
    POSSIBLE_CHAT_PATTERNS = [
        "**/grok.com/**",
        "**/api/**",
        "**/chat/**",
        "**/conversation/**",
        "**/stream**",
        "**/generate**",
        "**/xai**",
    ]

    CHAT_READY_SELECTORS = [
        "[contenteditable='true'][data-lexical-editor='true']",
        "[contenteditable='true'].ProseMirror",
        "[contenteditable='true'][aria-placeholder]",
        "[contenteditable='true'][data-placeholder]",
        "[data-testid*='composer'] [contenteditable='true']",
        "form [contenteditable='true']",
        "div[role='textbox'][aria-label*='Grok' i]",
        "div[role='textbox'][contenteditable='true']",
        "div[role='textbox']",
        "textarea[placeholder*='Grok' i]",
        "textarea[placeholder*='Ask' i]",
        "textarea[placeholder*='Message' i]",
        "textarea[placeholder*='anything' i]",
        "textarea[placeholder*='mind' i]",
        "textarea[placeholder*='help' i]",
        "[data-testid*='composer'] textarea",
        "form textarea",
        "textarea",
        "[aria-label*='message' i][contenteditable]",
        "div[contenteditable][role='textbox']",
    ]

    SEND_BUTTON_SELECTORS = [
        "button[aria-label*='send' i]",
        "button[aria-label*='Send' i]",
        "button[aria-label*='submit' i]",
        "button[title*='send' i]",
        "button[title*='submit' i]",
        "[data-testid*='send']",
        "[data-testid*='submit']",
        "form button[type='submit']",
        "button[aria-label*='arrow' i]",
        "[data-testid*='send-button']",
    ]

    STOP_BUTTON_SELECTORS = [
        "button[aria-label*='stop' i]",
        "button:has-text('Stop')",
        "[data-testid*='stop']",
    ]

    THINK_TOGGLE_SELECTORS = [
        "button:has-text('Think')",
        "[aria-label*='think' i]",
        "button[title*='think' i]",
        "div[role='switch']:has-text('Think')",
    ]

    SEARCH_TOGGLE_SELECTORS = [
        "button:has-text('Search')",
        "button:has-text('DeepSearch')",
        "[aria-label*='search' i]",
    ]

    SIGN_IN_SELECTORS = [
        "button:has-text('Sign in')",
        "button:has-text('Log in')",
        "a:has-text('Sign in with X')",
        "[data-testid*='login']",
        "button:has-text('Continue with X')",
        "button[data-testid*='login']",
        "a[href*='x.com']",
    ]

    CONVERSATION_URL_RE = re.compile(
        r"^https://(?:www\.)?grok\.com/(?:chat/|p/[^/?#]+(?:/chat)?/|.*?/chat/)([^/?#]+)",
        re.IGNORECASE
    )

    def __init__(self, config_manager: Any):
        super().__init__(config_manager=config_manager, provider=DriverProvider.GROK)
        self.cache_manager = CacheManager()

        self.current_model: Optional[str] = None
        self.current_send_thinking: Optional[bool] = None
        self.current_anti_censorship: bool = False

        self.clean_regen_message_cache_key = "grok_last_message.txt"
        self.clean_regen_state_cache_key = "grok_last_message_state.json"
        self.multi_slot_cache_key = "grok_multi_slot_cache.json"

        self._stream_parser: Optional[_GrokStreamParser] = None
        self._response_listeners_attached = False
        self._current_route_handler: Optional[Callable] = None
        self._dom_action_lock = asyncio.Lock()
        self._auto_delete_task: Optional[asyncio.Task] = None
        self._generation_serial = 0

        self._reasoning_carryover = ReasoningContextCarryover(self.cache_manager)
        self._char_state_manager = CharacterStateManager(self.cache_manager)
        self._quality_validator = ResponseQualityValidator()
        self._current_macro_overrides: Dict[str, Any] = {}

        self._stream_full_response_text = ""
        self._stream_thinking_text = ""
        self._grok_think_tag_open = False
        self.current_anti_censorship = False

    # ------------------------------------------------------------------
    # Lifecycle hooks (used by BaseDriver.start)
    # ------------------------------------------------------------------

    def get_start_url(self) -> str:
        return self.BASE_URL

    async def before_initial_navigation(self) -> None:
        if not self.page:
            return
        # No early response listener needed (previously attached a no-op for diagnostics).

    async def after_start(self, status_callback: Optional[Callable[[str], None]] = None) -> None:
        # Set up routing dispatcher permanently (only when supported).
        # Grok has moved completion endpoints outside /api on some builds. Route all
        # grok.com requests and filter cheaply inside handle_route so we do not miss
        # the generation POST and leave the API client with an empty stream.
        # NOTE: This is skipped (with warning) under subprocess isolation; we fall back
        # to DOM scraping in that case (see generate_response).
        if self._can_use_route_interception():
            _GROK_API_PATTERN = "https://grok.com/**"
            try:
                await self._setup_routing_dispatcher(_GROK_API_PATTERN)
                Logger.debug("Grok: registered permanent API routing dispatcher.")
            except Exception as e:
                Logger.warning(f"Grok: failed to setup routing dispatcher: {e}")
        else:
            Logger.info("Grok: route interception disabled (subprocess isolation); DOM fallback will be used for stream capture.")

        # Invalidate cache on start
        clear_clean_regeneration_cache(
            self.cache_manager,
            self.clean_regen_message_cache_key,
            self.clean_regen_state_cache_key,
        )

        await self._wait_for_chat_ready(timeout_ms=45000, status_callback=status_callback)

    async def login(self) -> None:
        if not self.page:
            return

        # Give the page a moment to settle
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            pass

        # If we already see a chat composer, we're good.
        if await self._is_chat_ready(timeout_ms=6000):
            Logger.info("Grok: already on chat page (composer visible).")
            self._mark_active_ece_pair_used()
            return

        # Check for obvious sign-in UI
        needs_login = await self._page_contains_sign_in()
        if not needs_login:
            # Maybe already logged in but composer slow — wait a bit more
            if await self._is_chat_ready(timeout_ms=15000):
                Logger.info("Grok: chat became ready after sign-in check.")
                self._mark_active_ece_pair_used()
                return

        auto_login = False
        try:
            auto_login = bool(self.config_manager.get_setting("providers_credentials", "auto_login"))
        except Exception:
            auto_login = False

        if not auto_login:
            Logger.info("Grok: Auto Login disabled. Waiting for manual X sign-in in the browser window...")
            self.notify_user(
                "Grok Login",
                "Please sign in with your X account in the browser window. IntenseRP will continue once the chat composer appears.",
                level="info",
            )
            await self._wait_for_chat_ready(timeout_ms=None)
            self._mark_active_ece_pair_used()
            return

        pair = self.ece_active_pair()
        email = str(getattr(pair, "email", "") or "").strip()
        password = str(getattr(pair, "password", "") or "")

        if not email or not password:
            Logger.warning("Grok Auto-login: no credentials found. Waiting for manual login...")
            self.notify_user(
                "Grok Login",
                "Auto Login is enabled, but no Grok account email/password is saved. Please sign in manually.",
                level="warning",
            )
            await self._wait_for_chat_ready(timeout_ms=None)
            self._mark_active_ece_pair_used()
            return

        Logger.info(f"Grok Auto-login: attempting automated login for {email}...")
        
        # Click the Sign In button
        clicked = False
        for sel in self.SIGN_IN_SELECTORS:
            try:
                locator = self.page.locator(sel)
                count = await locator.count()
                for i in range(count):
                    btn = locator.nth(i)
                    if await btn.is_visible(timeout=1000):
                        await btn.click(timeout=3000)
                        clicked = True
                        break
                if clicked:
                    break
            except Exception:
                continue

        if not clicked:
            Logger.warning("Grok Auto-login: could not find Sign In button. Waiting for manual login...")
            await self._wait_for_chat_ready(timeout_ms=120000)
            self._mark_active_ece_pair_used()
            return

        # Give it a moment to navigate/popup X login page
        await asyncio.sleep(2.5)

        # Detect if X login loaded on a popup or in the main page
        target_page = self.page
        for p in self.page.context.pages:
            if "x.com" in p.url or "twitter.com" in p.url:
                target_page = p
                Logger.info("Grok Auto-login: X login page loaded in popup/tab.")
                break

        # Automate X.com login
        login_success = await self._automate_x_login(target_page, email, password)
        if not login_success:
            Logger.warning("Grok Auto-login: automated steps failed. Waiting for manual intervention...")
            self.notify_user(
                "Grok Login",
                "Automated login encountered an issue. Please complete login manually in the browser.",
                level="warning",
            )

        # Wait for redirection back to grok.com and chat ready
        await self._wait_for_chat_ready(timeout_ms=120000)
        self._mark_active_ece_pair_used()

    async def _automate_x_login(self, target_page: Any, email: str, password: str) -> bool:
        Logger.info("Grok Auto-login: Automating X.com sign-in...")
        try:
            # 1. Fill username / email
            username_sel = "input[autocomplete='username'], input[name='text'], input[placeholder*='username' i], input[placeholder*='phone' i]"
            await target_page.wait_for_selector(username_sel, timeout=20000)
            
            username_el = None
            locator = target_page.locator(username_sel)
            count = await locator.count()
            for i in range(count):
                el = locator.nth(i)
                if await el.is_visible(timeout=1000):
                    username_el = el
                    break
            if not username_el:
                username_el = target_page.locator(username_sel).first
                
            await username_el.click(timeout=2000)
            await username_el.fill(email)
            await asyncio.sleep(0.3)

            # Click Next
            next_sel = "button:has-text('Next'), div[role='button']:has-text('Next'), span:has-text('Next')"
            next_btn = None
            locator = target_page.locator(next_sel)
            count = await locator.count()
            for i in range(count):
                el = locator.nth(i)
                if await el.is_visible(timeout=1000):
                    next_btn = el
                    break
            if not next_btn:
                next_btn = target_page.locator(next_sel).first
                
            await next_btn.click(timeout=3000)
            await asyncio.sleep(1.5)

            # Check if unusual activity verification page or password page appeared
            unusual_sel = "input[data-testid='ocfEnterTextTextInput'], input[name='text']"
            password_sel = "input[name='password'], input[type='password']"

            for _ in range(15):
                if await target_page.locator(password_sel).count() > 0:
                    pass_el = target_page.locator(password_sel).first
                    if await pass_el.is_visible(timeout=500):
                        break
                if await target_page.locator(unusual_sel).count() > 0:
                    unusual_el = target_page.locator(unusual_sel).first
                    if await unusual_el.is_visible(timeout=500):
                        Logger.warning("Grok Auto-login: X unusual activity check detected. Re-submitting username/email...")
                        await unusual_el.click(timeout=2000)
                        await unusual_el.fill(email)
                        await asyncio.sleep(0.3)
                        
                        next_btn = None
                        locator = target_page.locator(next_sel)
                        count = await locator.count()
                        for i in range(count):
                            el = locator.nth(i)
                            if await el.is_visible(timeout=1000):
                                next_btn = el
                                break
                        if not next_btn:
                            next_btn = target_page.locator(next_sel).first
                        await next_btn.click(timeout=3000)
                        await asyncio.sleep(1.5)
                        break
                await asyncio.sleep(0.5)

            # 2. Fill password
            await target_page.wait_for_selector(password_sel, timeout=15000)
            
            password_el = None
            locator = target_page.locator(password_sel)
            count = await locator.count()
            for i in range(count):
                el = locator.nth(i)
                if await el.is_visible(timeout=1000):
                    password_el = el
                    break
            if not password_el:
                password_el = target_page.locator(password_sel).first
                
            await password_el.click(timeout=2000)
            await password_el.fill(password)
            await asyncio.sleep(0.3)

            # Click Log in (multiple common X login form variants)
            login_sel = "button[data-testid='LoginForm_Login_Button'], span:has-text('Log in'), button:has-text('Log in'), button[data-testid*='login'], form button[type='submit']"
            login_btn = None
            locator = target_page.locator(login_sel)
            count = await locator.count()
            for i in range(count):
                el = locator.nth(i)
                if await el.is_visible(timeout=1000):
                    login_btn = el
                    break
            if not login_btn:
                login_btn = target_page.locator(login_sel).first
                
            await login_btn.click(timeout=3000)
            Logger.success("Grok Auto-login: X credentials submitted successfully.")
            return True
        except Exception as e:
            Logger.error(f"Grok Auto-login: failed during X automation: {e}")
            return False

    # ------------------------------------------------------------------
    # Readiness / UI helpers
    # ------------------------------------------------------------------

    async def _is_chat_ready(self, timeout_ms: int = 3000) -> bool:
        if not self.page:
            return False
        try:
            composer = await self._find_grok_composer()
            if composer:
                box = await composer.bounding_box()
                if box and box["width"] > 50 and box["height"] > 20:
                    return True
        except Exception:
            pass

        for sel in self.CHAT_READY_SELECTORS:
            try:
                locator = self.page.locator(sel)
                count = await locator.count()
                for i in range(count):
                    loc = locator.nth(i)
                    if await loc.is_visible(timeout=timeout_ms) and await loc.is_enabled():
                        box = await loc.bounding_box()
                        if box and box["width"] > 50 and box["height"] > 20:
                            return True
            except Exception:
                continue
        return False

    async def _wait_for_chat_ready(
        self, timeout_ms: Optional[int] = 45000, status_callback: Optional[Callable[[str], None]] = None
    ) -> bool:
        if not self.page:
            return False
        start = time.monotonic()
        last_log = 0.0
        while True:
            if await self._is_chat_ready(timeout_ms=1200):
                if status_callback:
                    status_callback("Grok chat ready")
                Logger.success("Grok: chat composer is ready.")
                return True

            if timeout_ms is not None and (time.monotonic() - start) * 1000 > timeout_ms:
                Logger.warning("Grok: timed out waiting for chat composer.")
                return False

            now = time.monotonic()
            if now - last_log > 4.0:
                if status_callback:
                    status_callback("Waiting for Grok chat interface...")
                last_log = now

            # Also check if we fell into a login wall again
            if await self._page_contains_sign_in():
                Logger.info("Grok: sign-in UI appeared while waiting for chat.")
                return False

            await asyncio.sleep(0.4)

    async def _page_contains_sign_in(self) -> bool:
        if not self.page:
            return False
        for sel in self.SIGN_IN_SELECTORS:
            try:
                locator = self.page.locator(sel)
                count = await locator.count()
                for i in range(count):
                    if await locator.nth(i).is_visible(timeout=1000):
                        return True
            except Exception:
                continue
        # Fallback: look for "Sign in" text anywhere
        try:
            txt = await self.page.evaluate("() => document.body ? document.body.innerText || '' : ''")
            if "sign in" in (txt or "").lower() or "log in" in (txt or "").lower():
                return True
        except Exception:
            pass
        return False

    async def _find_grok_composer(self):
        """Resolve Grok's current editable composer in the frequently changing web UI."""
        if not self.page:
            return None

        handle = None
        try:
            handle = await self.page.evaluate_handle(
                """() => {
                    const phrases = [
                        'how can i help you today',
                        "what's on your mind",
                        'whats on your mind',
                        'ask grok',
                        'message grok',
                        'ask anything'
                    ];

                    const norm = (value) => (value || '').toString().replace(/\\s+/g, ' ').trim().toLowerCase();
                    const isVisible = (el) => {
                        if (!el || !(el instanceof Element)) return false;
                        const style = window.getComputedStyle(el);
                        const rect = el.getBoundingClientRect();
                        return (
                            style.display !== 'none' &&
                            style.visibility !== 'hidden' &&
                            rect.width > 0 &&
                            rect.height > 0 &&
                            rect.bottom > 0 &&
                            rect.right > 0
                        );
                    };
                    const isEditable = (el) => {
                        if (!el || !(el instanceof Element)) return false;
                        const tag = (el.tagName || '').toLowerCase();
                        return (
                            tag === 'textarea' ||
                            (tag === 'input' && (el.type || 'text') !== 'hidden') ||
                            el.isContentEditable ||
                            el.getAttribute('role') === 'textbox' ||
                            el.getAttribute('data-lexical-editor') === 'true' ||
                            el.classList?.contains('ProseMirror')
                        );
                    };
                    const textFor = (el) => norm([
                        el.getAttribute?.('placeholder'),
                        el.getAttribute?.('aria-placeholder'),
                        el.getAttribute?.('data-placeholder'),
                        el.getAttribute?.('aria-label'),
                        el.textContent
                    ].filter(Boolean).join(' '));
                    const inMainArea = (el) => {
                        const rect = el.getBoundingClientRect();
                        return rect.left > Math.min(620, window.innerWidth * 0.28);
                    };
                    const usable = (el) => isVisible(el) && isEditable(el) && inMainArea(el);

                    const editableSelector = [
                        'textarea',
                        'input:not([type="hidden"])',
                        '[contenteditable="true"]',
                        '[role="textbox"]',
                        '[data-lexical-editor="true"]',
                        '.ProseMirror'
                    ].join(',');
                    const editables = Array.from(document.querySelectorAll(editableSelector)).filter(usable);

                    for (const el of editables) {
                        const haystack = textFor(el);
                        if (phrases.some((phrase) => haystack.includes(phrase))) return el;
                    }

                    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                    let node = walker.nextNode();
                    while (node) {
                        const text = norm(node.nodeValue);
                        if (phrases.some((phrase) => text.includes(phrase))) {
                            let el = node.parentElement;
                            for (let depth = 0; el && depth < 8; depth += 1, el = el.parentElement) {
                                if (!isVisible(el) || !inMainArea(el)) continue;
                                if (isEditable(el)) return el;
                                const nested = Array.from(el.querySelectorAll(editableSelector)).find(usable);
                                if (nested) return nested;
                            }
                        }
                        node = walker.nextNode();
                    }

                    const visibleEditables = editables
                        .map((el) => ({ el, rect: el.getBoundingClientRect(), text: textFor(el) }))
                        .filter((entry) => entry.rect.top > window.innerHeight * 0.35);
                    visibleEditables.sort((a, b) => {
                        const areaA = a.rect.width * a.rect.height;
                        const areaB = b.rect.width * b.rect.height;
                        return (b.rect.bottom - a.rect.bottom) || (areaB - areaA);
                    });
                    return visibleEditables[0]?.el || editables[0] || null;
                }"""
            )
            element = handle.as_element() if handle else None
            if element:
                return element
        except Exception as e:
            Logger.debug(f"Grok: JS composer lookup failed: {e}")
        return None

    async def _find_grok_send_button(self):
        if not self.page:
            return None

        try:
            handle = await self.page.evaluate_handle(
                """() => {
                    const norm = (value) => (value || '').toString().replace(/\\s+/g, ' ').trim().toLowerCase();
                    const isVisible = (el) => {
                        if (!el || !(el instanceof Element)) return false;
                        const style = window.getComputedStyle(el);
                        const rect = el.getBoundingClientRect();
                        return (
                            style.display !== 'none' &&
                            style.visibility !== 'hidden' &&
                            rect.width > 0 &&
                            rect.height > 0 &&
                            rect.bottom > window.innerHeight * 0.35
                        );
                    };
                    const disabled = (el) => (
                        el.disabled ||
                        el.getAttribute('aria-disabled') === 'true' ||
                        el.getAttribute('data-disabled') === 'true' ||
                        el.closest('[aria-disabled="true"],[data-disabled="true"]')
                    );
                    const labelFor = (el) => norm([
                        el.getAttribute('aria-label'),
                        el.getAttribute('title'),
                        el.getAttribute('data-testid'),
                        el.getAttribute('class'),
                        el.textContent
                    ].filter(Boolean).join(' '));
                    const bad = /(voice|mic|microphone|audio|dictat|attach|upload|file|image|model|expert|private)/;
                    const good = /(send|submit|arrow|paper|message)/;
                    const clickableSelector = [
                        'button',
                        '[role="button"]',
                        '[tabindex="0"]',
                        '[data-testid*="send"]',
                        '[data-testid*="submit"]',
                        '[aria-label*="send" i]',
                        '[title*="send" i]'
                    ].join(',');

                    const allClickables = Array.from(document.querySelectorAll(clickableSelector))
                        .filter((el) => isVisible(el) && !disabled(el))
                        .map((el) => ({ el, rect: el.getBoundingClientRect(), label: labelFor(el) }));

                    const explicit = allClickables.find((entry) => good.test(entry.label) && !bad.test(entry.label));
                    if (explicit) return explicit.el;

                    const promptChip = Array.from(document.querySelectorAll('body *'))
                        .filter((el) => isVisible(el) && norm(el.textContent).includes('prompt.txt'))
                        .map((el) => ({ el, rect: el.getBoundingClientRect() }))
                        .filter((entry) => entry.rect.left > window.innerWidth * 0.2)
                        .sort((a, b) => (a.rect.width * a.rect.height) - (b.rect.width * b.rect.height))[0]?.el || null;
                    if (promptChip) {
                        let container = promptChip;
                        for (let depth = 0; container && depth < 8; depth += 1, container = container.parentElement) {
                            const cr = container.getBoundingClientRect();
                            if (cr.width > 450 && cr.height > 80 && cr.left > window.innerWidth * 0.2) break;
                        }
                        if (container) {
                            const cr = container.getBoundingClientRect();
                            const local = allClickables
                                .filter((entry) => {
                                    const r = entry.rect;
                                    return (
                                        r.left >= cr.left &&
                                        r.right <= cr.right + 8 &&
                                        r.top >= cr.top &&
                                        r.bottom <= cr.bottom + 8 &&
                                        !bad.test(entry.label)
                                    );
                                })
                                .sort((a, b) => (b.rect.right - a.rect.right) || (b.rect.width * b.rect.height - a.rect.width * a.rect.height));
                            if (local[0]) return local[0].el;
                        }
                    }

                    const rightSide = allClickables
                        .filter((entry) => !bad.test(entry.label) && entry.rect.left > window.innerWidth * 0.65)
                        .sort((a, b) => (b.rect.right - a.rect.right) || (b.rect.bottom - a.rect.bottom));
                    return rightSide[0]?.el || null;
                }"""
            )
            element = handle.as_element() if handle else None
            if element:
                return element
        except Exception as e:
            Logger.debug(f"Grok: JS send button lookup failed: {e}")
        return None

    async def _click_send_button(self) -> bool:
        if not self.page:
            return False
        try:
            btn = await self._find_grok_send_button()
            if btn:
                try:
                    await btn.click(timeout=1500)
                except Exception:
                    await btn.evaluate(
                        """(el) => {
                            el.scrollIntoView({ block: 'center', inline: 'center' });
                            for (const type of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) {
                                el.dispatchEvent(new MouseEvent(type, {
                                    bubbles: true,
                                    cancelable: true,
                                    view: window
                                }));
                            }
                        }"""
                    )
                return True
        except Exception as e:
            Logger.debug(f"Grok: resolved send button click failed: {e}")

        # Try each send-button selector — use .first + single wait_for to minimise IPC round trips
        combined_sel = ", ".join(self.SEND_BUTTON_SELECTORS)
        try:
            btn = self.page.locator(combined_sel).first
            await btn.wait_for(state="visible", timeout=1500)
            if await btn.is_enabled(timeout=500):
                await btn.click(timeout=1500)
                return True
        except Exception:
            pass
        # Fallback: focus composer and press Enter
        try:
            composer = await self._find_grok_composer()
            if not composer:
                combined_composer = ", ".join(self.CHAT_READY_SELECTORS)
                composer = self.page.locator(combined_composer).first
                await composer.wait_for(state="visible", timeout=800)
            await composer.focus()
            await self.page.keyboard.press("Enter")
            return True
        except Exception:
            pass
        return False

    async def _click_stop_button(self, timeout_s: float = 5.0) -> bool:
        if not self.page:
            return False
        for sel in self.STOP_BUTTON_SELECTORS:
            try:
                locator = self.page.locator(sel)
                count = await locator.count()
                for i in range(count):
                    btn = locator.nth(i)
                    if await btn.is_visible(timeout=800):
                        await btn.click(timeout=1500)
                        Logger.info("Grok: clicked stop button.")
                        return True
            except Exception:
                continue
        return False

    async def _toggle_thinking(self, enabled: bool) -> None:
        if not self.page:
            return
        combined = ", ".join(self.THINK_TOGGLE_SELECTORS)
        try:
            el = self.page.locator(combined).first
            await el.wait_for(state="visible", timeout=1500)
            aria_checked = await el.get_attribute("aria-checked")
            data_state = await el.get_attribute("data-state")
            checked_class = await el.get_attribute("class") or ""
            is_checked = False
            if aria_checked is not None:
                is_checked = aria_checked.lower() == "true"
            elif data_state is not None:
                is_checked = data_state.lower() in ("checked", "true", "active")
            else:
                is_checked = any(x in checked_class.lower() for x in ("active", "checked", "selected", "bg-primary"))
            if is_checked != enabled:
                await el.click(timeout=1000)
                Logger.debug(f"Grok: toggled Think -> {enabled}")
        except Exception:
            pass

    async def _toggle_search(self, enabled: bool) -> None:
        if not self.page:
            return
        combined = ", ".join(self.SEARCH_TOGGLE_SELECTORS)
        try:
            el = self.page.locator(combined).first
            await el.wait_for(state="visible", timeout=1500)
            aria_checked = await el.get_attribute("aria-checked")
            data_state = await el.get_attribute("data-state")
            checked_class = await el.get_attribute("class") or ""
            is_checked = False
            if aria_checked is not None:
                is_checked = aria_checked.lower() == "true"
            elif data_state is not None:
                is_checked = data_state.lower() in ("checked", "true", "active")
            else:
                is_checked = any(x in checked_class.lower() for x in ("active", "checked", "selected", "bg-primary"))
            if is_checked != enabled:
                await el.click(timeout=1000)
                Logger.debug(f"Grok: toggled Search -> {enabled}")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Core: generate_response
    # ------------------------------------------------------------------

    async def generate_response(
        self,
        message: Union[str, List[Any]],
        model: str = "",
        stream: bool = False,
        temperature: float | None = None,
        top_p: float | None = None,
        max_tokens: int | None = None,
        abort_event: asyncio.Event | None = None,
        vision_attachments: Optional[List[Any]] = None,
        **kwargs: Any,
    ) -> Any:
        if not self.is_running or not self.page:
            raise RuntimeError("Grok driver is not running or page not ready.")

        await self._cancel_pending_auto_delete()
        self._generation_serial += 1
        generation_serial = self._generation_serial
        self.generation_active = True
        self.abort_requested = False
        self.current_abort_event = abort_event or asyncio.Event()
        self._grok_think_tag_open = False

        if isinstance(message, (list, tuple)):
            messages: List[Dict[str, Any]] = []
            for m in message:
                if isinstance(m, dict):
                    messages.append(dict(m))
                else:
                    messages.append(m)
        elif isinstance(message, str):
            messages = [{"role": "user", "content": message}] if message else []
        else:
            messages = []

        response_queue: asyncio.Queue = asyncio.Queue()
        self._stream_parser = _GrokStreamParser()

        try:
            enable_thinking = bool(self.config_manager.get_setting("grok_behavior", "enable_thinking"))
            send_thinking = bool(self.config_manager.get_setting("grok_behavior", "send_thinking"))
            enable_search = bool(self.config_manager.get_setting("grok_behavior", "enable_search"))
            clean_regeneration = bool(self.config_manager.get_setting("grok_behavior", "clean_regeneration"))
            auto_delete_chats = bool(self.config_manager.get_setting("grok_behavior", "auto_delete_chats"))
            repetition_buster = bool(self.config_manager.get_setting("grok_behavior", "repetition_buster"))
            send_as_text_file = bool(self.config_manager.get_setting("grok_behavior", "send_as_text_file"))
            text_file_message = str(self.config_manager.get_setting("grok_behavior", "text_file_message") or "")
            file_upload_timeout = int(self.config_manager.get_setting("grok_behavior", "file_upload_timeout") or 15)
            message_send_timeout = int(self.config_manager.get_setting("grok_behavior", "message_send_timeout") or 8)
            anti_censorship = bool(self.config_manager.get_setting("grok_behavior", "anti_censorship"))
            narrative_style = str(self.config_manager.get_setting("grok_behavior", "narrative_style") or "Standard")
            multi_slot_cache_enabled = bool(clean_regeneration and self.config_manager.get_setting("grok_behavior", "multi_slot_cache"))
        except Exception:
            enable_thinking = False
            send_thinking = False
            enable_search = False
            clean_regeneration = True
            auto_delete_chats = False
            repetition_buster = False
            send_as_text_file = False
            text_file_message = ""
            file_upload_timeout = 15
            message_send_timeout = 8
            anti_censorship = False
            narrative_style = "Standard"
            multi_slot_cache_enabled = False

        # Resolve UI model / agent using consolidated helper (handles custom_agent, UMM non-std models, and fallbacks)
        desired_model = self._get_grok_desired_ui_model(model)

        resolved = resolve_behavior_mode(model, DriverProvider.GROK)
        if resolved == MODE_REASONER:
            enable_thinking = True
        elif resolved == MODE_CHAT:
            enable_thinking = False

        self.current_send_thinking = send_thinking
        self.current_anti_censorship = anti_censorship  # consumed by stream filters to suppress refusal-like deltas when enabled

        # Extract macros from the last user message
        last_user = ""
        if messages:
            for m in reversed(messages):
                if str(getattr(m, "role", "") or (m.get("role") if isinstance(m, dict) else "")).lower() == "user":
                    last_user = str(getattr(m, "content", "") or (m.get("content") if isinstance(m, dict) else ""))
                    break

        _, macro_overrides = extract_macro_overrides(last_user)
        if "deepthink_enabled" in macro_overrides:
            enable_thinking = bool(macro_overrides["deepthink_enabled"])
        if "search_enabled" in macro_overrides:
            enable_search = bool(macro_overrides["search_enabled"])
        if "send_as_text_file" in macro_overrides:
            send_as_text_file = bool(macro_overrides["send_as_text_file"])

        # Format message
        self._current_macro_overrides = macro_overrides
        formatted_message = self._format_messages(messages)

        # Strip macros from message sent to UI
        cleaned_messages, _ = strip_macros_from_messages(messages)
        prompt_text = self._format_messages(cleaned_messages)

        if repetition_buster:
            try:
                buster = self._generate_repetition_buster_text(96)
                prompt_text = f"{prompt_text}\n\n[IGNORE:{buster}]"
                Logger.debug("Grok: repetition buster appended.")
            except Exception:
                pass

        apply_formatting = bool(self.config_manager.get_setting("formatting", "apply_formatting"))
        self._stream_full_response_text = ""
        self._current_rp_formatter = RPStreamFormatter() if apply_formatting else None

        if apply_formatting:
            # Select RP enforcer strength based on narrative_style grok_behavior setting.
            # This addresses the common complaint that Grok outputs feel "dead" or non-immersive.
            # Stronger variants give Grok much more explicit literary/novel-style guidance.
            style = (narrative_style or "Standard").strip().lower()

            if style in ("deep immersion", "deep", "maximum", "max"):
                rp_enforcer = (
                    "\n\n[CRITICAL IMMERSIVE RP INSTRUCTION - OBEY EXACTLY AND IN FULL:\n"
                    "You are writing an excerpt from a high-quality, professional-grade erotic or dramatic novel / visual novel. "
                    "Your goal is to make the reader feel completely transported into the scene — they should *experience* it viscerally, not just read a description.\n\n"
                    "STRICT FORMAT (never break this):\n"
                    "- Every action, body movement, environmental detail, sensation, internal thought, emotion, and narration must be wrapped in *asterisks* like *this*.\n"
                    "- Every line of spoken dialogue must be in \"double quotes\" like \"this\".\n"
                    "- No lists, no bullet points, no OOC, no summaries, no breaking the narrative.\n\n"
                    "DEEP IMMERSION RULES (apply at maximum strength):\n"
                    "- Overwhelm with rich, multi-sensory detail: sight, sound, smell, taste, touch, temperature, texture, weight, breath, heartbeat, muscle tension, skin, scent of the other person, ambient sounds, lighting, emotional undercurrents.\n"
                    "- Use 'show, don't tell' exclusively. Reveal everything through physicality, micro-expressions, involuntary reactions, and rich internal monologue.\n"
                    "- Write in elegant, flowing, literary prose with varied sentence rhythm. Use evocative, precise vocabulary. Build atmosphere and tension slowly and naturally.\n"
                    "- Maintain flawless, consistent character voice and personality. Include deep, ongoing internal thoughts and emotional processing for the character.\n"
                    "- Never fast-forward, summarize events, lecture, moralize, or step out of the scene. Stay 100% in the moment.\n"
                    "- Aim for substantial length with meaningful progression while staying highly immersive and sensory.\n"
                    "The absolute priority is that the response must *feel* like reading a beautifully written novel, not an AI description.]"
                )
            elif style in ("literary", "novel", "high"):
                rp_enforcer = (
                    "\n\n[CRITICAL IMMERSIVE RP INSTRUCTION - OBEY EXACTLY:\n"
                    "Write a high-quality, immersive roleplay scene in the style of a professional novel or visual novel. "
                    "Produce rich, flowing, literary prose that makes the reader feel physically and emotionally present.\n\n"
                    "FORMAT RULES (non-negotiable):\n"
                    "- All physical actions, body language, environmental details, internal thoughts, sensations, and narration MUST be enclosed in *asterisks* like *this*.\n"
                    "- All spoken dialogue MUST be in \"double quotes\" like \"this\".\n"
                    "- Never mix formats or use lists.\n\n"
                    "IMMERSION & STYLE RULES:\n"
                    "- Be extremely sensory and detailed: describe sight, sound, smell, touch, taste, temperature, texture, breathing, heartbeat, muscle tension, emotions, and atmosphere.\n"
                    "- Use 'show, don't tell'. Reveal character through actions, micro-expressions, and internal reactions.\n"
                    "- Write with elegant prose, varied rhythm, and evocative language. Build the scene slowly and naturally.\n"
                    "- Stay fully in character with rich internal monologue. Never summarize, lecture, or break the moment.]"
                )
            elif style in ("enhanced", "strong", "better"):
                rp_enforcer = (
                    "\n\n[IMPORTANT RP STYLE INSTRUCTION:\n"
                    "Write the next response in rich, detailed, immersive narrative style. "
                    "Put all physical actions, thoughts, narration, and sensory details strictly in *asterisks*, and all spoken dialogue in \"quotes\". "
                    "Be highly expressive, focused on actions, emotions, body language, and sensory details (sight, sound, smell, touch, taste, atmosphere). "
                    "Use show-don't-tell. Maintain deep character immersion. Avoid summarizing, lecturing, or fast-forwarding. Make the scene feel alive and present.]"
                )
            else:
                # Standard (or fallback)
                rp_enforcer = (
                    "\n\n[SYSTEM NOTE: Write the next response in character. Put all physical actions, thoughts, and narration enclosed strictly in *asterisks*, and all spoken dialogue in \"quotes\". Make your response highly detailed, immersive, and expressive, focused on actions and sensory details. Avoid summarizing, lecturing, or fast-forwarding.]"
                )

            prompt_text += rp_enforcer
            if not text_file_message.strip():
                text_file_message = "Please read the attached file and respond to the latest message accordingly."
            text_file_message += rp_enforcer

        if (
            (not send_as_text_file)
            and "send_as_text_file" not in macro_overrides
            and len(prompt_text) >= self.LARGE_PROMPT_FILE_UPLOAD_THRESHOLD
        ):
            send_as_text_file = True
            Logger.info(
                "Grok: large prompt detected; trying text-file upload to avoid freezing the web composer."
            )

        # Diagnostics snapshot
        self._capture_diagnostics_prompt_snapshot(prompt_text)

        Logger.info(
            f"Grok: starting generation (thinking={enable_thinking}, send_thinking={send_thinking}, search={enable_search})"
        )

        completion_armed = asyncio.Event()
        completion_started = asyncio.Event()
        completion_claim_lock = asyncio.Lock()
        completion_claimed = False
        dom_fallback_started = False
        dom_fallback_lock = asyncio.Lock()

        def _parsed_stream_text_len() -> int:
            try:
                parser = self._stream_parser
                return (
                    len(parser.get_full_content()) + len(parser.get_full_thinking())
                    if parser else 0
                )
            except Exception:
                return 0

        async def _run_dom_fallback_once(timeout_s: float | None = None) -> None:
            nonlocal dom_fallback_started
            async with dom_fallback_lock:
                if dom_fallback_started:
                    return
                dom_fallback_started = True

            await self._stream_visible_response_fallback(
                response_queue,
                timeout_s=timeout_s or self.INTERCEPT_IDLE_TIMEOUT_S,
            )

        # Pre-snapshot cookies early (before arming the send). This removes an await from inside
        # the route handler so we can call continue_() as soon as we have the body. The browser's
        # own POST can then proceed without being blocked by Python cookie reads or extra work.
        # This is one of the main contributors to the web Grok tab freezing/hanging during send.
        _pre_cookies: dict = {}
        try:
            _raw_c = await self.context.cookies()
            _pre_cookies = {c["name"]: c["value"] for c in _raw_c}
        except Exception:
            pass

        async def _stream_via_httpx(req_url: str, req_headers: dict, post_body: bytes, cookies: dict) -> None:
            """Background task: re-fetch the completion stream via httpx without blocking Playwright."""
            stream_error: Optional[Exception] = None
            try:
                if getattr(self, "_http_client", None) is None or self._http_client.is_closed:
                    limits = httpx.Limits(max_keepalive_connections=20, max_connections=40, keepalive_expiry=120.0)
                    # verify=False is intentional for compatibility with the patched browser context
                    # and to avoid intermittent cert issues in automation; we are talking to public grok.com.
                    self._http_client = httpx.AsyncClient(http2=False, limits=limits, verify=False)

                _stream_timeout = httpx.Timeout(
                    connect=30.0,
                    read=self.INTERCEPT_IDLE_TIMEOUT_S + 15.0,
                    write=30.0,
                    pool=10.0,
                )
                async with self._http_client.stream(
                    "POST", req_url,
                    headers=req_headers,
                    cookies=cookies,
                    content=post_body,
                    timeout=_stream_timeout,
                ) as response:
                    async for chunk in response.aiter_bytes():
                        if self.abort_requested or (self.current_abort_event and self.current_abort_event.is_set()):
                            break

                        parser = self._stream_parser
                        if parser:
                            events = parser.feed(chunk)
                            for ev in events:
                                if ev["type"] == "thinking":
                                    if send_thinking:
                                        if not getattr(self, "_grok_think_tag_open", False):
                                            await self._enqueue_delta(response_queue, "<think>" + ev["text"])
                                            self._grok_think_tag_open = True
                                        else:
                                            await self._enqueue_delta(response_queue, ev["text"])
                                elif ev["type"] == "content":
                                    raw_text = ev["text"]
                                    if self._should_suppress_refusal(raw_text):
                                        Logger.debug("Grok: anti-censorship suppressed a refusal-like content chunk")
                                        # drop from client stream (and do not pollute full_text with the refusal)
                                    else:
                                        text_to_send = raw_text
                                        if self._current_rp_formatter:
                                            text_to_send = self._current_rp_formatter.feed(text_to_send)
                                        if text_to_send:
                                            if getattr(self, "_grok_think_tag_open", False):
                                                await self._enqueue_delta(response_queue, "</think>" + text_to_send)
                                                self._grok_think_tag_open = False
                                            else:
                                                await self._enqueue_delta(response_queue, text_to_send)
                                            self._stream_full_response_text += text_to_send
                                elif ev["type"] == "done":
                                    if self._current_rp_formatter:
                                        flushed = self._current_rp_formatter.flush()
                                        if flushed:
                                            if self._should_suppress_refusal(flushed):
                                                Logger.debug("Grok: anti-censorship suppressed refusal-like flushed content at done")
                                            else:
                                                if getattr(self, "_grok_think_tag_open", False):
                                                    await self._enqueue_delta(response_queue, "</think>" + flushed)
                                                    self._grok_think_tag_open = False
                                                else:
                                                    await self._enqueue_delta(response_queue, flushed)
                                                self._stream_full_response_text += flushed

                                    if getattr(self, "_grok_think_tag_open", False):
                                        await self._enqueue_delta(response_queue, "</think>")
                                        self._grok_think_tag_open = False
                                    parser.provider_done = True
            except Exception as e:
                stream_error = e
                Logger.error(f"Grok: httpx stream error: {e}")
                try:
                    self._reset_http_client()
                except Exception:
                    pass
            finally:
                if self._current_rp_formatter:
                    flushed = self._current_rp_formatter.flush()
                    if flushed:
                        if self._should_suppress_refusal(flushed):
                            Logger.debug("Grok: anti-censorship suppressed refusal-like content in httpx finally flush")
                        else:
                            if getattr(self, "_grok_think_tag_open", False):
                                await self._enqueue_delta(response_queue, "</think>" + flushed)
                                self._grok_think_tag_open = False
                            else:
                                await self._enqueue_delta(response_queue, flushed)
                            self._stream_full_response_text += flushed

                if getattr(self, "_grok_think_tag_open", False):
                    await self._enqueue_delta(response_queue, "</think>")
                    self._grok_think_tag_open = False

                parsed_text_len = _parsed_stream_text_len()
                if (
                    parsed_text_len <= 0
                    and not self.abort_requested
                    and not (self.current_abort_event and self.current_abort_event.is_set())
                ):
                    await _run_dom_fallback_once(timeout_s=self.INTERCEPT_IDLE_TIMEOUT_S)
                    return
                if stream_error is not None:
                    await response_queue.put({"error": str(stream_error)})
                    return
                await response_queue.put(None)

        async def handle_route(route) -> None:
            nonlocal completion_claimed
            request = route.request

            if not completion_armed.is_set():
                await route.continue_()
                return

            async with completion_claim_lock:
                if completion_claimed:
                    await route.continue_()
                    return

                req_url = str(request.url or "").lower()
                req_method = str(request.method or "").upper()
                if req_method != "POST":
                    await route.continue_()
                    return

                # URL-only detection while the browser request is paused. Reading post_data
                # here pulls the full RP prompt over CDP and can freeze Grok before send.
                # Stricter match on primary Grok chat/stream paths to reduce mis-claims on other RPCs.
                _is_completion = (
                    "grok.com" in req_url and
                    any(slug in req_url for slug in (
                        "/chat", "/conversation", "/stream", "/generate", "/completion",
                        "/message", "/response", "/threads", "/prompt", "/rpc",
                    ))
                )

                if not _is_completion:
                    await route.continue_()
                    return

                completion_claimed = True
                completion_started.set()

            Logger.info(f"Grok: intercepted completion request → {request.url}")

            try:
                req_url_for_clone = str(request.url)
                req_headers = dict(getattr(request, "headers", {}) or {})
                req_headers.pop("content-length", None)
                req_headers.pop("host", None)
                req_headers.pop("accept-encoding", None)
            except Exception as e:
                Logger.error(f"Grok: failed to read intercepted request headers: {e}")
                try:
                    await route.continue_()
                except Exception:
                    pass
                await response_queue.put(None)
                return

            # Release the browser's request *right now*. This is the key change to stop the
            # web Grok UI from freezing/hanging: the page can send its POST and start receiving
            # the generation response without waiting on our Python-side work or cookie calls.
            # We use the pre-snapshot cookies captured earlier in this generate_response.
            try:
                await route.continue_()
            except Exception:
                pass

            async def _clone_body_and_stream() -> None:
                try:
                    post_body_obj = getattr(request, "post_data_buffer", None)
                    if callable(post_body_obj):
                        post_body_obj = post_body_obj()
                    if post_body_obj is not None:
                        post_body = bytes(post_body_obj)
                    else:
                        raw_post = request.post_data or ""
                        if isinstance(raw_post, (bytes, bytearray)):
                            post_body = bytes(raw_post)
                        else:
                            post_body = str(raw_post).encode("utf-8")
                except Exception as e:
                    Logger.error(f"Grok: failed to clone intercepted request body: {e}")
                    await response_queue.put(None)
                    return

                await _stream_via_httpx(req_url_for_clone, req_headers, post_body, _pre_cookies)

            # Our independent copy of the stream (for the external API client) runs in bg
            # after the browser's own request has already been released.
            asyncio.create_task(_clone_body_and_stream())

        if self._can_use_route_interception():
            self._current_route_handler = handle_route
        else:
            self._current_route_handler = None
            # Under isolation (or if route setup failed) we rely on DOM fallback for the
            # external client stream. Launch it optimistically once the UI send has been
            # triggered so we start scraping as soon as possible.
            asyncio.create_task(
                self._stream_visible_response_fallback(
                    response_queue,
                    timeout_s=self.INTERCEPT_IDLE_TIMEOUT_S,
                )
            )
            Logger.info("Grok: using DOM-visible fallback for generation stream (route interception unavailable).")

        # Check Cache
        regenerated = False
        current_cache_matched = False
        should_record_multi_slot = False
        clean_regen_state = None
        multi_slot_state = None

        async with self._dom_action_lock:
            if clean_regeneration:
                clean_regen_state = self._build_multi_slot_cache_state(
                    effective_deepthink=enable_thinking,
                    enable_search=enable_search,
                    model=desired_model,
                    send_as_text_file=send_as_text_file,
                    text_file_message=text_file_message,
                )
                # Richer state for multi-slot cache (includes Grok extras for precise matching)
                multi_slot_state = {
                    **clean_regen_state,
                    "model": str(desired_model or "").strip(),
                    "text_file_message": str(text_file_message or "").strip() if send_as_text_file else "",
                }

                last_message = self.cache_manager.read_cache(self.clean_regen_message_cache_key)
                last_state = self._read_clean_regeneration_state()

                message_matches = last_message == prompt_text
                state_matches = last_state == clean_regen_state

                if message_matches and state_matches:
                    current_cache_matched = True
                    Logger.info("Clean Regeneration (Grok): Match found. Attempting to regenerate...")
                    try:
                        await self._select_model_in_ui(desired_model)
                        await self._toggle_thinking(enable_thinking)
                        await self._toggle_search(enable_search)
                        await asyncio.sleep(0.1)
                    except Exception:
                        pass
                    completion_armed.set()
                    if await self._click_regenerate():
                        try:
                            await asyncio.wait_for(completion_started.wait(), timeout=20.0)
                        except asyncio.TimeoutError:
                            completion_armed.clear()
                            Logger.warning("Clean Regeneration (Grok): request not observed. Falling back to new chat.")
                        else:
                            regenerated = True
                            self.cache_manager.write_cache(self.clean_regen_message_cache_key, prompt_text)
                            self._write_clean_regeneration_state(clean_regen_state)
                    else:
                        completion_armed.clear()
                        Logger.warning("Clean Regeneration (Grok): Regenerate button not found. Falling back to new chat.")
                elif message_matches and not state_matches:
                    Logger.info("Clean Regeneration (Grok): prompt matches but settings changed. Creating new chat.")
                else:
                    Logger.debug("Clean Regeneration (Grok): prompt differs. Creating new chat.")

            if (not regenerated) and multi_slot_cache_enabled and multi_slot_state and (not current_cache_matched):
                regenerated = await self._try_multi_slot_regeneration(
                    formatted_message=prompt_text,
                    multi_slot_state=multi_slot_state,
                    completion_armed=completion_armed,
                    completion_started=completion_started,
                )
                if regenerated and clean_regen_state:
                    self.cache_manager.write_cache(self.clean_regen_message_cache_key, prompt_text)
                    self._write_clean_regeneration_state(clean_regen_state)

            if not regenerated:
                # Prepare fresh chat
                Logger.info("Preparing new Grok chat session...")
                await self.click_new_chat(source="grok_behavior")
                await asyncio.sleep(0.4)

                # Apply UI config
                await self._select_model_in_ui(desired_model)
                await self._toggle_thinking(enable_thinking)
                await self._toggle_search(enable_search)
                await asyncio.sleep(0.1)

                direct_paste_blocked = False
                if send_as_text_file:
                    Logger.info("Grok: sending prompt as text file.")
                    file_payload = {
                        "name": "prompt.txt",
                        "mimeType": "text/plain",
                        "buffer": prompt_text.encode("utf-8"),
                    }
                    try:
                        uploaded = await self._upload_file(file_payload)
                    except Exception as e:
                        uploaded = False
                        Logger.warning(f"Grok: text-file prompt upload failed: {e}")
                    if uploaded:
                        if vision_attachments:
                            try:
                                Logger.info(f"Grok: uploading {len(vision_attachments)} attachment(s)")
                                await self.upload_vision_attachments(vision_attachments)
                            except Exception as ve:
                                Logger.warning(f"Grok: vision attachment upload failed: {ve}")
                        if text_file_message.strip():
                            await self.enter_message(text_file_message)
                    else:
                        if len(prompt_text) >= self.LARGE_PROMPT_FILE_UPLOAD_THRESHOLD:
                            direct_paste_blocked = True
                            Logger.error(
                                "Grok: text-file upload was unavailable; refusing to paste a very large prompt into the web UI."
                            )
                        else:
                            Logger.warning("Grok: falling back to pasted prompt because text-file upload was unavailable.")
                            send_as_text_file = False

                if (not send_as_text_file) and vision_attachments:
                    try:
                        Logger.info(f"Grok: uploading {len(vision_attachments)} attachment(s)")
                        await self.upload_vision_attachments(vision_attachments)
                    except Exception as ve:
                        Logger.warning(f"Grok: vision attachment upload failed: {ve}")

                # Send prompt text or the uploaded file message
                try:
                    if direct_paste_blocked:
                        raise RuntimeError("Grok text-file upload unavailable for large prompt.")
                    if not send_as_text_file:
                        await self.enter_message(prompt_text)
                    completion_armed.set()
                    send_timeout = file_upload_timeout if send_as_text_file or vision_attachments else message_send_timeout
                    await self.send_message(timeout=send_timeout)
                    for retry_idx in range(2):
                        if completion_started.is_set():
                            break
                        try:
                            await asyncio.wait_for(completion_started.wait(), timeout=2.5)
                            break
                        except asyncio.TimeoutError:
                            Logger.warning(
                                f"Grok: send click did not start a request; retrying send ({retry_idx + 1}/2)."
                            )
                            await self.send_message(timeout=2)
                    sent_ok = True
                except Exception as e:
                    Logger.error(f"Grok: failed to type/send prompt: {e}")
                    sent_ok = False

                if not sent_ok:
                    self.generation_active = False
                    self._current_route_handler = None
                    self._stream_parser = None
                    yield "data: [DONE]\n\n"
                    return

                if clean_regeneration:
                    clean_regen_state = self._build_multi_slot_cache_state(
                        effective_deepthink=enable_thinking,
                        enable_search=enable_search,
                        model=desired_model,
                        send_as_text_file=send_as_text_file,
                        text_file_message=text_file_message,
                    )
                    # Richer state for multi-slot cache (Grok extras)
                    multi_slot_state = {
                        **clean_regen_state,
                        "model": str(desired_model or "").strip(),
                        "text_file_message": str(text_file_message or "").strip() if send_as_text_file else "",
                    }
                    self.cache_manager.write_cache(self.clean_regen_message_cache_key, prompt_text)
                    self._write_clean_regeneration_state(clean_regen_state)
                    should_record_multi_slot = bool(multi_slot_cache_enabled and multi_slot_state)

        # Wait for route handler to trigger (or early dom task if routes unavailable)
        if self._can_use_route_interception():
            try:
                await asyncio.wait_for(completion_started.wait(), timeout=15.0)
            except asyncio.TimeoutError:
                Logger.warning("Grok: completion request not intercepted in time. Continuing to stream...")
                if not completion_started.is_set():
                    asyncio.create_task(
                        self._stream_visible_response_fallback(
                            response_queue,
                            timeout_s=self.INTERCEPT_IDLE_TIMEOUT_S,
                        )
                    )
        else:
            # DOM fallback task was already kicked off; just log for visibility
            Logger.debug("Grok: DOM fallback task is responsible for streaming under isolation.")

        # Yield responses from queue
        first_chunk_timeout = self.INTERCEPT_FIRST_CHUNK_TIMEOUT_S
        idle_timeout = self.INTERCEPT_IDLE_TIMEOUT_S
        stream_had_error = False

        try:
            async for item in self._iterate_response_queue(
                response_queue,
                abort_event=self.current_abort_event,
                first_chunk_timeout_s=first_chunk_timeout,
                idle_timeout_s=idle_timeout,
                on_timeout=lambda: self._click_stop_button(3.0),
                activity_counter=lambda: len(self._stream_parser.get_full_content()) + len(self._stream_parser.get_full_thinking()) if self._stream_parser else 0,
            ):
                if item is None:
                    break
                if isinstance(item, dict) and "error" in item:
                    stream_had_error = True
                    err = item["error"]
                    yield f"data: {json.dumps({'error': {'message': str(err)}})}\n\n"
                    break
                
                if isinstance(item, str):
                    yield item
        finally:
            self.generation_active = False
            self.current_abort_event = None
            self._grok_think_tag_open = False
            self._current_route_handler = None
            self.current_anti_censorship = False

            if stream:
                yield "data: [DONE]\n\n"

            # Post-stream caching and cleanup — must read from parser *before* nulling it
            try:
                if not self._stream_full_response_text.strip():
                    full_text = self._stream_parser.get_full_content() if self._stream_parser else ""
                    if not full_text:
                        try:
                            full_text = await self._extract_latest_visible_response_text()
                        except Exception:
                            pass
                    # Use a *fresh* formatter for recovery full text to avoid double-processing
                    # state from any partial streaming that may have occurred.
                    if apply_formatting and full_text:
                        recovery_formatter = RPStreamFormatter()
                        full_text = recovery_formatter.feed(full_text) + recovery_formatter.flush()
                    if full_text:
                        if self._should_suppress_refusal(full_text):
                            Logger.debug("Grok: anti-censorship suppressed refusal-like content in post-stream recovery")
                            full_text = ""
                        self._stream_full_response_text = full_text

                thinking_text = self._stream_parser.get_full_thinking() if self._stream_parser else ""
                if thinking_text:
                    self._stream_thinking_text = thinking_text
            except Exception:
                pass
            finally:
                self._current_rp_formatter = None

            # Safe to null parser now that post-stream recovery has read any accumulated content
            self._stream_parser = None

            if (not stream_had_error) and (not self.abort_requested):
                self._run_post_stream_rp_features(messages)

            if should_record_multi_slot and (not stream_had_error) and (not self.abort_requested):
                conversation_info = await self._wait_for_current_conversation_info(timeout_ms=6000)
                if conversation_info is not None:
                    upsert_multi_slot_cache_entry(
                        self.cache_manager,
                        self.multi_slot_cache_key,
                        self._get_multi_slot_cache_account_key(),
                        {
                            "conversation_id": conversation_info["conversation_id"],
                            "conversation_url": conversation_info["conversation_url"],
                            "prompt": prompt_text,
                            "state": multi_slot_state,
                        },
                        log_label="Multi-Slot Cache (Grok)",
                    )

            if auto_delete_chats and (not stream_had_error) and (not self.abort_requested) and (not (abort_event and abort_event.is_set())):
                # Fire the cleanup in background so we don't hold up the completed response / next request.
                # The delete itself does a click_new_chat + remove, which can be slow and contend with
                # immediate follow-up prompts (leading to pasted prompt appearing to vanish + web UI lag).
                # Next generate_response will ensure a fresh chat anyway.
                self._schedule_auto_delete(generation_serial)

    def _format_messages(self, messages: Union[str, List[Any]]) -> str:
        reasoning_ctx = ""
        char_state_ctx = ""
        try:
            reasoning_enabled = bool(self.config_manager.get_setting("grok_behavior", "reasoning_context_carryover"))
        except Exception:
            reasoning_enabled = False
        if reasoning_enabled:
            reasoning_ctx = self._reasoning_carryover.get_context_block()
        try:
            char_tracking = bool(self.config_manager.get_setting("grok_behavior", "character_state_tracking"))
        except Exception:
            char_tracking = False
        if char_tracking:
            char_name = self._extract_char_name_from_messages(messages)
            if char_name:
                char_state_ctx = self._char_state_manager.get_context_block(char_name)
        return format_request_messages(
            self.config_manager,
            messages,
            macro_overrides=self._current_macro_overrides,
            reasoning_context=reasoning_ctx,
            character_state_context=char_state_ctx,
        )

    def _extract_char_name_from_messages(self, messages: Union[str, List[Any]]) -> str:
        if isinstance(messages, list):
            for msg in messages:
                try:
                    role = msg.get("role", "") if isinstance(msg, dict) else getattr(msg, "role", "")
                    name = msg.get("name", "") if isinstance(msg, dict) else getattr(msg, "name", "")
                    if str(role) == "assistant" and name:
                        return str(name)
                except Exception:
                    continue
        try:
            return str(self.config_manager.get_setting("formatting", "assistant_display_name") or "Character")
        except Exception:
            return "Character"

    def _run_post_stream_rp_features(self, original_messages: Union[str, List[Any]]) -> None:
        response_text = self._stream_full_response_text
        thinking_text = self._stream_thinking_text
        if self._should_suppress_refusal(response_text):
            return  # do not feed refusals into character state / quality validator etc.
        try:
            reasoning_enabled = bool(self.config_manager.get_setting("grok_behavior", "reasoning_context_carryover"))
        except Exception:
            reasoning_enabled = False
        if reasoning_enabled and thinking_text.strip():
            self._reasoning_carryover._current_thinking_buffer = thinking_text
            insights = self._reasoning_carryover.finalize_thinking()
            if insights:
                Logger.info(f"RP Reasoning Context: captured {len(insights)} insights for next request")
        try:
            char_tracking = bool(self.config_manager.get_setting("grok_behavior", "character_state_tracking"))
        except Exception:
            char_tracking = False
        if char_tracking and response_text.strip():
            char_name = self._extract_char_name_from_messages(original_messages)
            if char_name:
                changes = self._char_state_manager.update_from_response(char_name, response_text)
                if changes:
                    Logger.info(f"RP Character State ({char_name}): {', '.join(changes)}")
        try:
            quality_enabled = bool(self.config_manager.get_setting("grok_behavior", "quality_validator"))
        except Exception:
            quality_enabled = False
        if quality_enabled and response_text.strip():
            result = self._quality_validator.validate(response_text)
            if not result.passed:
                Logger.warning(
                    f"RP Quality Validator: issues detected — {', '.join(result.issues)} "
                    f"(repetition score: {result.repetition_score:.2f})"
                )
                if "ooc_detected" in result.issues:
                    Logger.info("RP Quality Validator: OOC/meta content detected in response")
                if "high_repetition" in result.issues:
                    Logger.info(
                        f"RP Quality Validator: high repetition detected "
                        f"(score: {result.repetition_score:.2f}, threshold: "
                        f"{self._quality_validator.repetition_threshold:.2f})"
                    )

    def _should_suppress_refusal(self, text: str) -> bool:
        """Basic refusal filter for anti_censorship. Conservative: only drops obvious full refusal sentences.
        Does not affect thinking traces. Other drivers do similar suppression or replacement.
        """
        if not getattr(self, "current_anti_censorship", False) or not text or not isinstance(text, str):
            return False
        t = " " + text.lower() + " "
        if len(text.strip()) < 12:
            return False
        markers = (
            " i can't ", " i cannot ", " i'm sorry ", " i am sorry ", " as grok ", " as an ai ",
            " content policy ", " safety policy ", " i must decline ", " i won't ", " i will not ",
            " i'm not able to ", " i do not have the ability ", " violates ", " against my guidelines ",
            " i am not able ", " grok is not able "
        )
        return any(m in t for m in markers)

    async def _enqueue_delta(self, queue: asyncio.Queue, text: str) -> None:
        """Put a ready-to-yield SSE delta line into the queue."""
        if not text:
            return
        chunk = {
            "choices": [
                {
                    "delta": {
                        "content": text
                    }
                }
            ]
        }
        sse_line = f"data: {json.dumps(chunk)}\n\n"
        await queue.put(sse_line)

    async def _extract_latest_visible_response_text(self) -> str:
        if not self.page:
            return ""
        try:
            text = await self.page.evaluate(
                """() => {
                    const norm = (value) => (value || '').toString().replace(/\\s+/g, ' ').trim();
                    const bodyText = (document.body?.innerText || '').replace(/\\r\\n/g, '\\n');
                    const cleanSlice = (value) => {
                        let text = (value || '').replace(/^\\s*Thought for\\s+\\d+s\\s*/i, '').trim();
                        text = text.replace(/\\n\\s*Ask anything[\\s\\S]*$/i, '').trim();
                        text = text.replace(/\\n\\s*What do you want to know\\?[\\s\\S]*$/i, '').trim();
                        text = text.replace(/\\n\\s*Expert\\s*$/i, '').trim();
                        text = text.replace(/\\n\\s*Think Harder[\\s\\S]*$/i, '').trim();
                        text = text.replace(/\\n\\s*Upgrade to SuperGrok[\\s\\S]*$/i, '').trim();
                        return text;
                    };
                    const markers = [
                        'Refer to the following content:',
                        'Thought for'
                    ];
                    for (const marker of markers) {
                        const idx = bodyText.lastIndexOf(marker);
                        if (idx >= 0) {
                            const start = marker === 'Thought for' ? idx : idx + marker.length;
                            const anchored = cleanSlice(bodyText.slice(start));
                            if (anchored.length >= 80) return anchored;
                        }
                    }

                    const isVisible = (el) => {
                        if (!el || !(el instanceof Element)) return false;
                        const style = window.getComputedStyle(el);
                        const rect = el.getBoundingClientRect();
                        return (
                            style.display !== 'none' &&
                            style.visibility !== 'hidden' &&
                            rect.width > 80 &&
                            rect.height > 20 &&
                            rect.left > Math.min(520, window.innerWidth * 0.25) &&
                            rect.top > 120 &&
                            rect.bottom < window.innerHeight - 60
                        );
                    };
                    const badText = /^(ask anything|what do you want to know|prompt\\.txt|connectors are now available)/i;
                    const selectors = [
                        'article',
                        '[data-testid*="message"]',
                        '[data-testid*="response"]',
                        '[class*="message"]',
                        '[class*="response"]',
                        '[class*="markdown"]',
                        'main section',
                        'main div',
                        'section',
                        'div'
                    ].join(',');
                    const candidates = Array.from(document.querySelectorAll(selectors))
                        .filter(isVisible)
                        .map((el) => {
                            const rect = el.getBoundingClientRect();
                            let text = norm(el.innerText || el.textContent || '');
                            text = text.replace(/^Thought for\\s+\\d+s\\s*/i, '').trim();
                            return { text, rect, area: rect.width * rect.height };
                        })
                        .filter((entry) => (
                            entry.text.length >= 80 &&
                            entry.text.length <= 30000 &&
                            !badText.test(entry.text.slice(0, 80)) &&
                            entry.rect.width < window.innerWidth * 0.82 &&
                            entry.area < window.innerWidth * window.innerHeight * 0.65
                        ));
                    candidates.sort((a, b) => {
                        const scoreA = a.text.length + (a.rect.top * 0.25);
                        const scoreB = b.text.length + (b.rect.top * 0.25);
                        return scoreB - scoreA;
                    });
                    return candidates[0]?.text || '';
                }"""
            )
            return str(text or "").strip()
        except Exception as e:
            Logger.debug(f"Grok: DOM response extraction failed: {e}")
            return ""

    async def _stream_visible_response_fallback(
        self,
        queue: asyncio.Queue,
        *,
        timeout_s: float = 90.0,
        stable_s: float = 4.0,
    ) -> None:
        """Fallback for when Grok generates in the page but the network stream is missed."""
        Logger.warning("Grok: using DOM fallback stream because network interception was missed.")
        emitted_len = 0
        last_text = ""
        last_change = time.monotonic()
        deadline = time.monotonic() + max(5.0, float(timeout_s))

        try:
            while time.monotonic() < deadline:
                if self.abort_requested or (self.current_abort_event and self.current_abort_event.is_set()):
                    break

                text = await self._extract_latest_visible_response_text()
                if text and text != last_text:
                    last_text = text
                    last_change = time.monotonic()
                    if len(text) > emitted_len:
                        delta = text[emitted_len:]
                        if self._current_rp_formatter:
                            delta = self._current_rp_formatter.feed(delta)
                        if delta:
                            await self._enqueue_delta(queue, delta)
                            self._stream_full_response_text += delta
                        emitted_len = len(text)

                if emitted_len > 0 and (time.monotonic() - last_change) >= stable_s:
                    break

                await asyncio.sleep(0.5)
        except Exception as e:
            Logger.error(f"Grok: DOM fallback stream failed: {e}")
            await queue.put({"error": str(e)})
            return
        finally:
            if self._current_rp_formatter:
                flushed = self._current_rp_formatter.flush()
                if flushed:
                    if self._should_suppress_refusal(flushed):
                        Logger.debug("Grok: anti-censorship suppressed refusal-like content in DOM fallback flush")
                    else:
                        await self._enqueue_delta(queue, flushed)
                        self._stream_full_response_text += flushed
            await queue.put(None)

    async def _cancel_pending_auto_delete(self) -> None:
        task = self._auto_delete_task
        if not task or task.done():
            self._auto_delete_task = None
            return

        task.cancel()
        try:
            await asyncio.wait_for(task, timeout=2.0)
        except asyncio.CancelledError:
            pass
        except asyncio.TimeoutError:
            Logger.debug("Grok: pending auto-delete did not stop immediately; new request will wait for DOM lock if needed.")
        except Exception as e:
            Logger.debug(f"Grok: pending auto-delete ended with error while cancelling: {e}")
        finally:
            if self._auto_delete_task is task:
                self._auto_delete_task = None

    def _schedule_auto_delete(self, generation_serial: int) -> None:
        async def _bg_auto_delete() -> None:
            try:
                if self.generation_active or self._generation_serial != generation_serial:
                    Logger.debug("Grok: auto-delete skipped because a newer generation started.")
                    return

                async with self._dom_action_lock:
                    if self.generation_active or self._generation_serial != generation_serial:
                        Logger.debug("Grok: auto-delete skipped because Grok became active again.")
                        return
                    await self._auto_delete_current_chat()
            except asyncio.CancelledError:
                Logger.debug("Grok: cancelled pending auto-delete because a new request started.")
                raise
            except Exception as _e:
                Logger.debug(f"Grok: background auto-delete error (non-fatal): {_e}")
            finally:
                current = getattr(self, "_auto_delete_task", None)
                if current is asyncio.current_task():
                    self._auto_delete_task = None

        previous = self._auto_delete_task
        if previous and not previous.done():
            previous.cancel()
        self._auto_delete_task = asyncio.create_task(_bg_auto_delete())

    async def _send_prompt_to_ui(self, text: str) -> bool:
        """Type (or paste) the prompt into Grok's composer and trigger send."""
        try:
            await self.enter_message(text)
            await self.send_message(timeout=5)
            return True
        except Exception as e:
            Logger.error(f"Grok: error sending prompt via UI: {e}")
            return False

    def _is_mac(self) -> bool:
        try:
            import platform
            return "darwin" in platform.system().lower()
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Abort support
    # ------------------------------------------------------------------

    def request_abort(self) -> None:
        super().request_abort()
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._click_stop_button(4.0))
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    async def close(self) -> None:
        self.generation_active = False
        self.monitoring_active = False
        await self._cancel_pending_auto_delete()
        if self._monitor_task:
            self._monitor_task.cancel()
            self._monitor_task = None
        try:
            await super().close()
        except Exception:
            pass
        self.is_running = False
        Logger.info("Grok driver closed.")

    # ------------------------------------------------------------------
    # Model application dropdown picker
    # ------------------------------------------------------------------

    async def apply_configured_model(self) -> None:
        try:
            desired_model = self._get_grok_desired_ui_model()
            await self._select_model_in_ui(desired_model)
        except Exception as e:
            Logger.warning(f"Grok: failed to apply configured model: {e}")

    async def _select_model_in_ui(self, model_name: str) -> bool:
        if not self.page or not model_name or model_name.lower() == "auto":
            return False

        trigger_selectors = [
            f"button:has-text('{model_name}')",
            f"button:has-text('{model_name.replace(' ', '')}')",
            "button#model-select-trigger",
            "button[aria-label*='model' i]",
            "button[aria-label*='Model' i]",
            "button:has-text('Expert')",
            "button:has-text('Fast')",
            "button:has-text('Heavy')",
            "button:has-text('Auto')",
            "button:has-text('Grok 4')",
            "button:has-text('Grok 3')",
            "button:has-text('Grok 3 Mini')",
            "button:has-text('Grok 4 Mini')",
            "button:has-text('Regular')",
            "button:has-text('Fun')",
            "button[data-testid*='model-selector']",
            "[data-testid='model-selector-button']",
            "button[role='combobox']",
            "[aria-haspopup='listbox']",
        ]

        trigger = None
        for sel in trigger_selectors:
            try:
                locator = self.page.locator(sel)
                count = await locator.count()
                for i in range(count):
                    el = locator.nth(i)
                    if await el.is_visible(timeout=1000) and await el.is_enabled():
                        trigger = el
                        break
                if trigger:
                    break
            except Exception:
                continue

        if not trigger:
            Logger.debug("Grok: could not find model selector trigger button.")
            return False

        try:
            await trigger.click(timeout=1500)
            await asyncio.sleep(0.3)
        except Exception as e:
            Logger.warning(f"Grok: failed to click model selector button: {e}")
            return False

        # Dropdown options
        options = [
            f"button:has-text('{model_name}')",
            f"div:has-text('{model_name}')",
            f"[role='menuitem']:has-text('{model_name}')",
            f"[role='option']:has-text('{model_name}')",
            f"button:has-text('{model_name.replace(' ', '')}')",
        ]

        for opt_sel in options:
            try:
                locator = self.page.locator(opt_sel)
                count = await locator.count()
                for i in range(count):
                    el = locator.nth(i)
                    if await el.is_visible(timeout=1000):
                        await el.click(timeout=1500)
                        Logger.info(f"Grok: selected model '{model_name}' in UI.")
                        await asyncio.sleep(0.2)
                        return True
            except Exception:
                continue

        # JS fallback: search for any visible element whose text roughly matches and click it
        try:
            clicked = await self.page.evaluate(
                """(name) => {
                    const norm = (s) => (s || '').toString().replace(/\\s+/g, ' ').trim().toLowerCase();
                    const want = norm(name);
                    const cands = Array.from(document.querySelectorAll('button, [role="option"], [role="menuitem"], div, span'))
                        .filter(el => {
                            const t = norm(el.textContent || el.getAttribute('aria-label') || '');
                            return t.includes(want) || t.includes(want.replace(/\\s/g, ''));
                        });
                    for (const c of cands) {
                        const r = c.getBoundingClientRect();
                        if (r.width > 10 && r.height > 10 && r.top > 50) {
                            c.click();
                            return true;
                        }
                    }
                    return false;
                }""",
                model_name
            )
            if clicked:
                Logger.info(f"Grok: selected model '{model_name}' via JS fallback.")
                await asyncio.sleep(0.2)
                return True
        except Exception:
            pass

        try:
            await self.page.keyboard.press("Escape")
        except Exception:
            pass

        Logger.warning(f"Grok: could not find dropdown option for model '{model_name}'.")
        return False

    def should_apply_configured_model_before_request(self) -> bool:
        return False

    def _can_use_route_interception(self) -> bool:
        """Route + Python handler based request interception (to duplicate the stream via httpx
        without freezing the browser tab) does not work under subprocess isolation because the
        actual Playwright page lives in the worker process and Python callbacks cannot be
        marshalled. In that case we rely on the (improved) DOM-visible fallback.
        """
        if getattr(self, "_subprocess_mode", False):
            return False
        return True

    def _get_grok_desired_ui_model(self, request_model: str = "") -> str:
        """Resolve the UI model / custom agent to apply, with priority:
        1. Explicit non-standard request model (for UMM / custom model ids)
        2. Custom Agent name (if configured in grok_behavior)
        3. The selected model from the Grok Behavior dropdown (or "Auto")
        Falls back gracefully on any config error.
        """
        try:
            req = str(request_model or "").strip()
            if req:
                try:
                    is_std = is_supported_model_id(DriverProvider.GROK, req, self.config_manager)
                    if not is_std:
                        return req
                except Exception:
                    # Check failed (e.g. config issue); fall through to custom_agent / dropdown
                    # rather than blindly returning a potentially standard model id string
                    pass

            custom_agent = str(self.config_manager.get_setting("grok_behavior", "custom_agent") or "").strip()
            if custom_agent:
                return custom_agent

            return str(self.config_manager.get_setting("grok_behavior", "model") or "Auto").strip() or "Auto"
        except Exception:
            return "Auto"

    # ------------------------------------------------------------------
    # Abstract methods required by BaseDriver
    # ------------------------------------------------------------------

    async def set_sidebar_status(self, open: bool) -> None:
        if not self.page:
            return
        try:
            selectors = [
                "button[aria-label*='sidebar' i]",
                "button[aria-label*='history' i]",
                "button[aria-label*='menu' i]",
                "[data-testid*='sidebar']",
            ]
            for sel in selectors:
                btn = self.page.locator(sel).first
                if await btn.count() > 0 and await btn.is_visible():
                    await btn.click(timeout=1500)
                    return
        except Exception:
            pass

    async def click_new_chat(self, source: str = "auto") -> None:
        if not self.page:
            return
        try:
            project_id = str(self.config_manager.get_setting("grok_behavior", "project_id") or "").strip()
        except Exception:
            project_id = ""

        if project_id:
            try:
                target_url = f"https://grok.com/p/{project_id}"
                await self.page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
                await self._wait_for_chat_ready(timeout_ms=15000)
                return
            except Exception as e:
                Logger.warning(f"Grok: failed navigating to project URL: {e}")

        try:
            selectors = [
                "button:has-text('New chat')",
                "button[aria-label*='new chat' i]",
                "button[aria-label*='New' i]",
                "a:has-text('New chat')",
                "[data-testid*='new-chat']",
                "button svg[aria-label*='new']",
            ]
            for sel in selectors:
                locator = self.page.locator(sel)
                count = await locator.count()
                for i in range(count):
                    btn = locator.nth(i)
                    if await btn.is_visible(timeout=800) and await btn.is_enabled():
                        await btn.click(timeout=2000)
                        await asyncio.sleep(0.3)
                        await self._wait_for_chat_ready(timeout_ms=10000)
                        return
            await self.page.goto(self.BASE_URL, wait_until="domcontentloaded", timeout=30000)
            await self._wait_for_chat_ready(timeout_ms=15000)
        except Exception as e:
            Logger.debug(f"Grok: click_new_chat fallback navigation: {e}")

    async def set_deepthink_state(self, state: bool) -> None:
        await self._toggle_thinking(bool(state))

    async def set_search_state(self, state: bool) -> None:
        await self._toggle_search(bool(state))

    async def upload_file(self, file_spec: Any) -> None:
        await self._upload_file(file_spec)

    async def _upload_file(self, file_spec: Any) -> bool:
        if not self.page:
            return False
        try:
            if isinstance(file_spec, dict):
                name = file_spec.get("name", "<payload>")
                buffer = file_spec.get("buffer")
                size = len(buffer) if isinstance(buffer, (bytes, bytearray)) else None
                size_info = f" ({size} bytes)" if size is not None else ""
                Logger.debug(f"Grok: uploading file payload {name}{size_info}")
            else:
                Logger.debug(f"Grok: uploading file {file_spec}")
        except Exception:
            Logger.debug("Grok: uploading file (details unavailable).")

        file_input_selectors = [
            "input[type='file']",
            "input[accept*='image']",
        ]

        async def _try_file_inputs() -> bool:
            for finp in file_input_selectors:
                try:
                    locator = self.page.locator(finp)
                    count = await locator.count()
                    for i in range(count):
                        inp = locator.nth(i)
                        await inp.set_input_files(file_spec)
                        await asyncio.sleep(0.8)
                        Logger.debug("Grok: file input filled successfully.")
                        return True
                except Exception:
                    continue
            return False

        if await _try_file_inputs():
            return True

        attach_selectors = [
            "button[aria-label*='attach' i]",
            "button[aria-label*='upload' i]",
            "button[aria-label*='file' i]",
            "button:has-text('Attach')",
            "button:has-text('Upload')",
        ]
        for sel in attach_selectors:
            try:
                locator = self.page.locator(sel)
                count = await locator.count()
                for i in range(count):
                    btn = locator.nth(i)
                    if await btn.is_visible(timeout=500) and await btn.is_enabled():
                        await btn.click(timeout=1000)
                        await asyncio.sleep(0.25)
                        if await _try_file_inputs():
                            return True
            except Exception:
                continue

        try:
            plus_handle = await self.page.evaluate_handle(
                """() => {
                    const isVisible = (el) => {
                        if (!el || !(el instanceof Element)) return false;
                        const style = window.getComputedStyle(el);
                        const rect = el.getBoundingClientRect();
                        return (
                            style.display !== 'none' &&
                            style.visibility !== 'hidden' &&
                            rect.width > 0 &&
                            rect.height > 0 &&
                            rect.top > window.innerHeight * 0.35 &&
                            rect.left > window.innerWidth * 0.25 &&
                            rect.left < window.innerWidth * 0.55
                        );
                    };
                    const label = (button) => [
                        button.getAttribute('aria-label'),
                        button.getAttribute('title'),
                        button.textContent
                    ].filter(Boolean).join(' ').toLowerCase();
                    return Array.from(document.querySelectorAll('button'))
                        .find((button) => {
                            if (!isVisible(button) || button.disabled) return false;
                            const text = label(button);
                            return (
                                text.includes('add') ||
                                text.includes('attach') ||
                                text.includes('upload') ||
                                text.includes('file') ||
                                text.trim() === '+' ||
                                button.querySelector('svg')
                            );
                        }) || null;
                }"""
            )
            plus_button = plus_handle.as_element() if plus_handle else None
            if plus_button:
                await plus_button.click(timeout=1000)
                await asyncio.sleep(0.25)
                if await _try_file_inputs():
                    return True
        except Exception as e:
            Logger.debug(f"Grok: plus-button upload fallback failed: {e}")

        Logger.warning("Grok: no file input found for upload_file.")
        return False

    async def enter_message(self, message: str) -> None:
        if not self.page:
            return
        text = str(message or "")
        preview = text[:60] + ("..." if len(text) > 60 else "")
        Logger.debug(f"Grok: enter_message: {preview}")
        is_large = len(text) > self.LARGE_PROMPT_DIRECT_ENTRY_THRESHOLD

        composer = await self._find_grok_composer()
        if not composer:
            # Fallback to the static selectors if Grok changes the placeholder again.
            combined_sel = ", ".join(self.CHAT_READY_SELECTORS)
            try:
                composer = self.page.locator(combined_sel).first
                await composer.wait_for(state="visible", timeout=3000)
            except Exception:
                Logger.warning("Grok: could not find composer for enter_message.")
                return

        if not is_large:
            # Keyboard clearing is reliable for normal prompts. For huge prompts it can make
            # Grok's rich editor spend seconds reconciling selection state, so skip it there.
            try:
                await composer.click(timeout=1000)
                await composer.focus(timeout=600)
                mod = "Meta" if self._is_mac() else "Control"
                await self.page.keyboard.press(f"{mod}+A")
                await self.page.keyboard.press("Backspace")
                await asyncio.sleep(0.03)
            except Exception:
                pass

        # One combined cheap JS clear + minimal events (no huge text here)
        try:
            await self.page.evaluate(
                """(el) => {
                    if (!el) return;
                    const tag = (el.tagName || '').toLowerCase();
                    if (tag === 'textarea' || tag === 'input') {
                        el.value = '';
                    } else {
                        if (el.innerText || el.textContent) {
                            el.innerText = '';
                        }
                    }
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                }""",
                composer
            )
        except Exception:
            pass

        # Preferred: Playwright insert_text (native-like, usually best for large text without
        # building giant script sources that themselves can stall the page).
        used_insert = False
        if not is_large:
            try:
                await self.page.keyboard.insert_text(text)
                used_insert = True
                Logger.debug("Grok: entered message via keyboard.insert_text.")
            except Exception as e:
                Logger.debug(f"Grok: keyboard.insert_text failed: {e}")

        # Light verify: ask for a small prefix only (cheap return value, no full text roundtrip)
        needs_force = False
        if text and used_insert:
            try:
                head = text[:80]
                got = await composer.evaluate(
                    "el => ((el.value || el.innerText || el.textContent || '')).slice(0, 120)"
                )
                if head and (head not in (got or '')):
                    needs_force = True
            except Exception:
                needs_force = True  # be safe

        if not used_insert or needs_force:
            # Force via evaluate, but pass the text as an argument. For large prompts this is
            # the primary path because native insert_text/paste makes Grok's editor hang.
            try:
                await self.page.evaluate(
                    """(el, t) => {
                        if (!el || !t) return;
                        el.focus();
                        const tag = (el.tagName || '').toLowerCase();
                        const isLarge = t.length > 1200;
                        if (tag === 'textarea' || tag === 'input') {
                            const proto = tag === 'textarea'
                                ? HTMLTextAreaElement.prototype
                                : HTMLInputElement.prototype;
                            const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
                            if (setter) setter.call(el, t);
                            else el.value = t;
                        } else {
                            if (isLarge) {
                                el.textContent = t;
                            } else {
                                el.innerText = t;
                                try { el.textContent = t; } catch(_) {}
                            }
                        }
                        el.dispatchEvent(new Event('input', { bubbles: true }));
                        el.dispatchEvent(new Event('change', { bubbles: true }));
                    }""",
                    composer, text
                )
                Logger.debug("Grok: entered message via arg-based JS force set.")
            except Exception as e:
                Logger.debug(f"Grok: arg-based JS force failed: {e}")
                if is_large:
                    Logger.warning("Grok: skipped keyboard fallback for large prompt to avoid freezing the web UI.")
                    return
                # last resorts for small prompts only
                try:
                    await composer.fill(text)
                except Exception:
                    try:
                        await composer.type(text, delay=0)
                    except Exception:
                        pass

        # Short settle only — long prompts will still cause some editor work in the tab
        # (inherent), but we no longer make it worse with bloated scripts or extra full-text
        # evaluates. The web UI freeze on paste is often the rich composer re-rendering a
        # giant message; this path minimizes our contribution to it.
        await asyncio.sleep(0.12 if is_large else 0.05)

        # Optional tiny log-only verify (small slice)
        entered_head = ""
        try:
            entered_head = await composer.evaluate(
                "el => (el.value || el.innerText || el.textContent || '').slice(0,120)"
            )
        except Exception:
            pass
        if text and text[: min(40, len(text))] not in (entered_head or ""):
            raise RuntimeError("Grok composer did not retain the prompt text after entry.")

    async def send_message(self, timeout: int | None = None) -> None:
        if not self.page:
            return
        max_wait = 0 if timeout is None else max(int(timeout), 0)
        deadline = time.monotonic() + max_wait
        while True:
            try:
                if await self._click_send_button():
                    return
            except Exception as e:
                Logger.warning(f"Grok: send_message click attempt failed: {e}")

            if max_wait <= 0 or time.monotonic() >= deadline:
                break
            await asyncio.sleep(0.1)

        try:
            await self.page.keyboard.press("Enter")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Cache and Regeneration helpers
    # ------------------------------------------------------------------

    async def _click_regenerate(self) -> bool:
        if not self.page:
            return False
        selectors = [
            "button[aria-label*='regenerate' i]",
            "button[aria-label*='retry' i]",
            "button:has-text('Regenerate')",
            "button:has-text('Retry')",
            "[data-testid*='regenerate']",
            "[data-testid*='retry']",
        ]
        for sel in selectors:
            try:
                locator = self.page.locator(sel)
                count = await locator.count()
                for i in reversed(range(count)):
                    btn = locator.nth(i)
                    if await btn.is_visible(timeout=800) and await btn.is_enabled():
                        await btn.click(timeout=2000)
                        Logger.info("Grok: clicked regenerate button.")
                        return True
            except Exception:
                continue
        return False

    def _build_multi_slot_cache_state(
        self,
        *,
        effective_deepthink: bool,
        enable_search: bool,
        model: str = "",
        send_as_text_file: bool = False,
        text_file_message: str = "",
    ) -> Dict[str, Any]:
        """Build *exactly* the 5-key canonical state expected by shared clean-regen utils.
        This guarantees read_clean_regeneration_state validation passes and that
        last_state == clean_regen_state comparisons work for "Reuse Matching Chat".
        Grok-specific details (exact model label + text_file_message) are added to the
        multi_slot_state copy at the call sites for the multi-slot cache (which uses its
        own storage and richer equality checks).
        """
        return {
            "deepthink_enabled": bool(effective_deepthink),
            "search_enabled": bool(enable_search),
            "tools_enabled": False,  # Grok has no dedicated tools toggle beyond search/think
            "send_as_text_file": bool(send_as_text_file),
            "ui_model": str(model or "").strip() or "Auto",
        }

    def _read_clean_regeneration_state(self) -> Optional[Dict[str, Any]]:
        return read_clean_regeneration_state(
            self.cache_manager,
            self.clean_regen_state_cache_key,
            log_label="Clean Regeneration (Grok)",
        )

    def _write_clean_regeneration_state(self, state: Dict[str, Any]) -> None:
        write_clean_regeneration_state(
            self.cache_manager,
            self.clean_regen_state_cache_key,
            state,
        )

    async def _delete_conversation_by_id(self, conversation_id: str) -> bool:
        normalized_id = str(conversation_id or "").strip()
        if not normalized_id:
            return False

        # Try REST DELETE
        result = await self._run_browser_request(
            method="DELETE",
            url=f"https://grok.com/api/conversations/{normalized_id}",
            use_xhr=True,
            referrer="https://grok.com/",
        )
        if isinstance(result, dict) and bool(result.get("ok")):
            return True

        # Try RPC delete
        rpc_payload = {
            "method": "deleteConversation",
            "params": {"conversationId": normalized_id}
        }
        result_rpc = await self._run_browser_request(
            method="POST",
            url="https://grok.com/api/rpc",
            body=rpc_payload,
            use_xhr=True,
            referrer="https://grok.com/",
        )
        if isinstance(result_rpc, dict) and bool(result_rpc.get("ok")):
            return True

        # UI deletion fallback
        try:
            sidebar_item = self.page.locator(f"a[href*='{normalized_id}']")
            count = await sidebar_item.count()
            if count > 0:
                item_to_hover = None
                for i in range(count):
                    el = sidebar_item.nth(i)
                    if await el.is_visible(timeout=800):
                        item_to_hover = el
                        break
                if not item_to_hover:
                    item_to_hover = sidebar_item.first
                
                await item_to_hover.hover()
                
                options_locator = self.page.locator("button[aria-label*='options' i], button[aria-label*='more' i]")
                options_btn = None
                opt_count = await options_locator.count()
                for i in range(opt_count):
                    btn = options_locator.nth(i)
                    if await btn.is_visible(timeout=800) and await btn.is_enabled():
                        options_btn = btn
                        break
                
                if options_btn:
                    await options_btn.click()
                    await asyncio.sleep(0.3)
                    
                    delete_opt_locator = self.page.locator("button:has-text('Delete'), [role='menuitem']:has-text('Delete')")
                    delete_opt = None
                    del_count = await delete_opt_locator.count()
                    for i in range(del_count):
                        el = delete_opt_locator.nth(i)
                        if await el.is_visible(timeout=800) and await el.is_enabled():
                            delete_opt = el
                            break
                    
                    if delete_opt:
                        await delete_opt.click()
                        await asyncio.sleep(0.3)
                        
                        confirm_locator = self.page.locator("button:has-text('Delete'), button:has-text('Confirm')")
                        confirm_btn = None
                        conf_count = await confirm_locator.count()
                        for i in range(conf_count):
                            el = confirm_locator.nth(i)
                            if await el.is_visible(timeout=800) and await el.is_enabled():
                                confirm_btn = el
                                break
                                
                        if confirm_btn:
                            await confirm_btn.click()
                            await asyncio.sleep(0.5)
                            Logger.info(f"Grok UI: auto-deleted conversation {normalized_id}")
                            return True
        except Exception as e:
            Logger.debug(f"Grok UI auto-delete fallback failed: {e}")

        Logger.warning(f"Grok: failed to auto-delete chat {normalized_id}")
        return False

    async def _auto_delete_current_chat(self) -> bool:
        current_info = await self._get_current_conversation_info()
        if current_info is None:
            Logger.debug("Grok: auto-delete skipped because the current chat ID was not available.")
            return False

        conversation_id = str(current_info.get("conversation_id") or "").strip()
        if not conversation_id:
            Logger.debug("Grok: auto-delete skipped because the current chat ID was empty.")
            return False

        try:
            await self.click_new_chat(source="auto")
            await asyncio.sleep(0.2)
        except Exception as e:
            Logger.warning(
                f"Grok: auto-delete skipped because a replacement chat could not be prepared: {e}"
            )
            return False

        if await self._delete_conversation_by_id(conversation_id):
            Logger.info("Grok: auto-deleted the completed chat.")
            return True

        return False

    def _parse_conversation_info_from_url(self, url: str) -> Optional[Dict[str, str]]:
        normalized_url = str(url or "").strip()
        if not normalized_url:
            return None

        match = self.CONVERSATION_URL_RE.match(normalized_url)
        conversation_id = ""
        if match:
            conversation_id = str(match.group(1) or "").strip()

        # Fallback: last path segment that looks like a Grok chat id (alphanum, reasonable length)
        if not conversation_id:
            try:
                from urllib.parse import urlparse
                parts = [p for p in urlparse(normalized_url).path.split("/") if p]
                for p in reversed(parts):
                    if len(p) > 8 and p.replace("-", "").replace("_", "").isalnum():
                        conversation_id = p
                        break
            except Exception:
                pass

        if not conversation_id:
            return None

        return {
            "conversation_id": conversation_id,
            "conversation_url": f"https://grok.com/chat/{conversation_id}",
        }

    async def _get_current_conversation_info(self) -> Optional[Dict[str, str]]:
        if not self.page:
            return None

        try:
            current_url = str(self.page.url or "")
        except Exception:
            current_url = ""

        return self._parse_conversation_info_from_url(current_url)

    async def _wait_for_current_conversation_info(
        self,
        timeout_ms: int = 6000,
        poll_interval_s: float = 0.05,
    ) -> Optional[Dict[str, str]]:
        deadline = time.time() + max(0.0, float(timeout_ms) / 1000.0)
        while True:
            info = await self._get_current_conversation_info()
            if info is not None:
                return info

            if time.time() >= deadline:
                return None

            await asyncio.sleep(max(0.05, float(poll_interval_s)))

    async def _open_cached_conversation(self, conversation_url: str) -> bool:
        if not self.page:
            return False

        target_url = str(conversation_url or "").strip()
        if not target_url:
            return False

        try:
            await self.page.goto(target_url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            Logger.warning(f"Multi-Slot Cache (Grok): failed to open cached chat URL: {e}")
            return False

        try:
            ready = await self._wait_for_chat_ready(timeout_ms=60000)
        except Exception as e:
            Logger.warning(f"Multi-Slot Cache (Grok): chat shell did not become ready: {e}")
            return False

        return ready

    async def _try_multi_slot_regeneration(
        self,
        *,
        formatted_message: str,
        multi_slot_state: Dict[str, Any],
        completion_armed: asyncio.Event,
        completion_started: asyncio.Event,
    ) -> bool:
        account_key = self._get_multi_slot_cache_account_key()
        payload = read_multi_slot_cache_payload(
            self.cache_manager,
            self.multi_slot_cache_key,
            log_label="Multi-Slot Cache (Grok)",
        )
        entry = find_multi_slot_cache_entry(payload, account_key, formatted_message, multi_slot_state)
        if entry is None:
            return False

        current_info = await self._get_current_conversation_info()
        if current_info is None or current_info["conversation_id"] != entry["conversation_id"]:
            Logger.info("Multi-Slot Cache (Grok): opening cached conversation for regeneration...")
            opened = await self._open_cached_conversation(entry["conversation_url"])
            if not opened:
                return False
            current_info = await self._get_current_conversation_info()
            if current_info is None or current_info["conversation_id"] != entry["conversation_id"]:
                Logger.warning(
                    "Multi-Slot Cache (Grok): cached conversation URL opened, but the expected "
                    "chat ID was not available. Falling back to a new chat."
                )
                return False

        try:
            await self.set_deepthink_state(bool(multi_slot_state.get("deepthink_enabled")))
            await self.set_search_state(bool(multi_slot_state.get("search_enabled")))
            await asyncio.sleep(0.1)
        except Exception:
            pass

        Logger.info("Multi-Slot Cache (Grok): cached prompt match found. Attempting to regenerate...")
        completion_armed.set()
        if not await self._click_regenerate():
            completion_armed.clear()
            Logger.warning(
                "Multi-Slot Cache (Grok): regenerate button unavailable. Removing cached entry."
            )
            remove_multi_slot_cache_entry(
                self.cache_manager,
                self.multi_slot_cache_key,
                account_key,
                entry["conversation_id"],
                log_label="Multi-Slot Cache (Grok)",
            )
            return False

        try:
            await asyncio.wait_for(completion_started.wait(), timeout=20.0)
        except asyncio.TimeoutError:
            completion_armed.clear()
            Logger.warning(
                "Multi-Slot Cache (Grok): completion request not observed after clicking "
                "Regenerate. Removing cached entry."
            )
            remove_multi_slot_cache_entry(
                self.cache_manager,
                self.multi_slot_cache_key,
                account_key,
                entry["conversation_id"],
                log_label="Multi-Slot Cache (Grok)",
            )
            return False

        return True
