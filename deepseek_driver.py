import codecs
import time
import json
import asyncio
import re
import httpx
from typing import List, Union, Any, Dict, Callable, Optional
from dotenv import load_dotenv
from drivers.base_driver import BaseDriver
from drivers.providers import DriverProvider
from drivers.shared_utils import (
    COMMON_REQUEST_MACRO_ACTIONS,
    clear_clean_regeneration_cache,
    extract_macro_overrides,
    find_multi_slot_cache_entry,
    format_request_messages,
    read_clean_regeneration_state,
    remove_multi_slot_cache_entry,
    strip_macros_from_messages,
    upsert_multi_slot_cache_entry,
    read_multi_slot_cache_payload,
    write_clean_regeneration_state,
)
from utils.cache_manager import CacheManager
from utils.logger import Logger
from utils.rp_features import (
    CharacterStateManager,
    ReasoningContextCarryover,
    ResponseQualityValidator,
)
from utils.model_ids import (
    DEEPSEEK_MODEL_TYPE_DEFAULT,
    DEEPSEEK_MODEL_TYPE_EXPERT,
    MODE_CHAT,
    MODE_REASONER,
    resolve_behavior_mode,
    resolve_deepseek_model_type,
)

load_dotenv()

class DeepSeekDriver(BaseDriver):
    INTERCEPT_FIRST_CHUNK_TIMEOUT_S = 45.0
    INTERCEPT_IDLE_TIMEOUT_S = 75.0
    CONVERSATION_URL_RE = re.compile(r"^https://chat\.deepseek\.com/a/chat/s/([^/?#]+)", re.IGNORECASE)
    FOLLOWUP_REQUEST_HEADER_ALLOWLIST = {
        "accept",
        "accept-language",
        "authorization",
        "content-type",
        "dnt",
        "origin",
        "referer",
        "user-agent",
    }
    CHAT_READY_SELECTORS = [
        "textarea[placeholder='Message DeepSeek']",
        "textarea",
    ]
    SIGN_IN_SELECTORS = [
        ".ds-sign-in-form__main",
        ".ds-sign-in-form-wrapper",
        ".ds-auth-form-wrapper",
        ".ds-sign-up-form__main",
        "input[autocomplete='current-password']",
        "input[type='password']",
        "button:has-text('Log in')",
        "button:has-text('Sign in')",
    ]
    SEND_CONTROL_SELECTORS = [
        "div.ds-icon-button._52c986b",
    ]

    def __init__(self, config_manager):
        super().__init__(config_manager=config_manager, provider=DriverProvider.DEEPSEEK)
        self.cache_manager = CacheManager()

        # DeepSeek UI language detection (some selectors rely on English UI text)
        self.last_document_lang: Optional[str] = None
        self.ui_language_ok: Optional[bool] = None
        self._non_english_ui_warned = False
        self._non_english_ui_warned_lang: Optional[str] = None
        
        self.current_model = None
        self.current_send_deepthink = None
        self.clean_regen_message_cache_key = "last_message.txt"
        self.clean_regen_state_cache_key = "last_message_state.json"
        self.multi_slot_cache_key = "deepseek_multi_slot_cache.json"
        self._last_generation_censored = False
        self._last_followup_request_headers: Dict[str, str] = {}
        self._reset_stream_parser()

        # --- Advanced RP Features ---
        self._reasoning_carryover = ReasoningContextCarryover(self.cache_manager)
        self._char_state_manager = CharacterStateManager(self.cache_manager)
        self._quality_validator = ResponseQualityValidator()
        self._stream_full_response_text = ""  # accumulates full response text for post-processing
        self._stream_thinking_text = ""  # accumulates thinking text for reasoning carryover
        self._current_macro_overrides: Dict[str, Any] = {}  # active macro overrides for current request

    def _reset_stream_parser(self) -> None:
        self._stream_text_decoder = codecs.getincrementaldecoder("utf-8")()
        self._stream_text_buffer = ""
        self._stream_active_fragment_type: Optional[str] = None
        self._stream_active_fragment_base_path: Optional[str] = None

    def get_start_url(self) -> str:
        return "https://chat.deepseek.com/"

    async def after_start(self, status_callback: Optional[Callable[[str], None]] = None) -> None:
        # Detect DeepSeek UI language early (warn only; hard-requirement is enforced per-request)
        await self.check_ui_language(status_callback=status_callback)

        # Invalidate cache on start
        clear_clean_regeneration_cache(
            self.cache_manager,
            self.clean_regen_message_cache_key,
            self.clean_regen_state_cache_key,
        )
        try:
            await self._remember_send_control_signature(self._locate_send_control())
        except Exception:
            pass

    async def start(self, status_callback: Optional[Callable[[str], None]] = None) -> None:
        """
        Overrides the standard start method.
        If browserless mode is enabled, we skip launching Playwright entirely and just set up state.
        Otherwise, we fall back to standard BaseDriver.start() behavior.
        """
        enable_browserless = True
        try:
            enable_browserless = bool(self.config_manager.get_setting("application_settings", "enable_browserless"))
        except Exception:
            pass

        try:
            import curl_cffi
            self._browserless_available = True
        except ImportError:
            self._browserless_available = False

        self._browserless_mode = enable_browserless and self._browserless_available

        if self._browserless_mode:
            Logger.success("DeepSeek: Browserless Mode is enabled. Skipping Playwright startup.")
            self.is_running = True
            
            import os
            persistent_sessions = bool(
                self.config_manager.get_setting("system_settings", "persistent_sessions")
            )
            if persistent_sessions:
                user_data_dir = self._get_persistent_profile_dir()
                self._storage_state_file = os.path.join(user_data_dir, "storage_state.json")
            else:
                self._storage_state_file = None
            
            self._reset_stream_parser()
            return

        await super().start(status_callback=status_callback)

    def _load_browserless_session(self) -> tuple[dict[str, str], dict[str, str]]:
        """
        Loads the cookies and authorization header from self._storage_state_file.
        Returns:
            Tuple of (headers, cookies)
        """
        import os
        if not self._storage_state_file or not os.path.exists(self._storage_state_file):
            raise FileNotFoundError("Storage state file not found. Please log in using Browser mode first.")

        try:
            with open(self._storage_state_file, "r") as f:
                state = json.load(f)
        except Exception as e:
            raise RuntimeError(f"Failed to read storage state file: {e}")

        cookies = {}
        for c in state.get("cookies", []):
            if c.get("domain") in ("chat.deepseek.com", ".deepseek.com"):
                cookies[c["name"]] = c["value"]

        user_token = ""
        for origin_data in state.get("origins", []):
            if origin_data.get("origin") == "https://chat.deepseek.com":
                for item in origin_data.get("localStorage", []):
                    if item.get("name") == "userToken":
                        raw_val = item.get("value", "")
                        try:
                            parsed_val = json.loads(raw_val)
                            user_token = parsed_val.get("value", "")
                        except Exception:
                            user_token = raw_val
                        break

        if not user_token:
            raise ValueError("userToken not found in storage state. Please log in using Browser mode first.")

        headers = {
            "accept": "application/json, text/plain, */*",
            "accept-language": "en-US,en;q=0.9",
            "authorization": f"Bearer {user_token}",
            "content-type": "application/json",
            "dnt": "1",
            "origin": "https://chat.deepseek.com",
            "referer": "https://chat.deepseek.com/",
            "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }

        return headers, cookies

    async def _validate_browserless_session(self, headers: dict[str, str], cookies: dict[str, str]) -> bool:
        """
        Validates the current session by making a lightweight GET request to the history API.
        """
        try:
            from curl_cffi import requests
            async with requests.AsyncSession(impersonate="chrome") as session:
                response = await session.get(
                    "https://chat.deepseek.com/api/v0/chat_session/history",
                    headers=headers,
                    cookies=cookies,
                    timeout=10.0
                )
                if response.status_code == 200:
                    Logger.success("DeepSeek: Browserless session validated successfully.")
                    return True
                else:
                    Logger.warning(f"DeepSeek: Session validation failed (status {response.status_code}): {response.text}")
                    return False
        except Exception as e:
            Logger.debug(f"DeepSeek: Error validating browserless session: {e}")
            return False

    async def _generate_browserless_response_impl(
        self,
        formatted_message: str,
        effective_deepthink: bool,
        enable_search: bool,
        effective_model_type: str,
        response_queue: asyncio.Queue,
        abort_event: asyncio.Event,
        vision_attachments: Optional[List[Any]] = None,
    ) -> bool:
        """
        Executes the raw browserless connection to DeepSeek and forwards the stream.
        Returns True if successful, False if it needs to fallback to browser mode.
        """
        try:
            headers, cookies = self._load_browserless_session()
        except Exception as e:
            Logger.warning(f"DeepSeek Browserless: Failed to load session credentials: {e}")
            return False

        session_valid = await self._validate_browserless_session(headers, cookies)
        if not session_valid:
            Logger.warning("DeepSeek Browserless: Session is invalid or expired. Triggering browser login fallback.")
            return False

        model_class = "default"
        if effective_model_type == DEEPSEEK_MODEL_TYPE_EXPERT:
            model_class = "expert"

        payload = {
            "chat_session_id": None,
            "parent_message_id": None,
            "prompt": formatted_message,
            "ref_file_ids": [],
            "thinking_enabled": bool(effective_deepthink),
            "search_enabled": bool(enable_search),
            "model_class": model_class
        }

        Logger.info("DeepSeek Browserless: Sending request to private completion API...")
        aborted = False
        
        try:
            from curl_cffi import requests
            async with requests.AsyncSession(impersonate="chrome") as session:
                timeout = requests.Timeout(connect=30.0, read=90.0)
                
                async with session.stream(
                    "POST",
                    "https://chat.deepseek.com/api/v0/chat/completion",
                    headers=headers,
                    cookies=cookies,
                    json=payload,
                    timeout=timeout
                ) as response:
                    
                    if response.status_code == 403:
                        Logger.warning("DeepSeek Browserless: Request blocked by Cloudflare/WAF (403 Forbidden). Triggering browser fallback.")
                        return False
                    elif response.status_code != 200:
                        Logger.warning(f"DeepSeek Browserless: API error (status {response.status_code}): {response.text}")
                        return False

                    Logger.info("DeepSeek Browserless: Streaming response from API...")
                    
                    async for chunk in response.aiter_bytes():
                        if abort_event and abort_event.is_set():
                            Logger.debug("DeepSeek Browserless: Abort detected, closing stream.")
                            aborted = True
                            break

                        await self._process_chunk(chunk, response_queue)

                    if not aborted:
                        await self._process_chunk(b"", response_queue, final=True)
                        Logger.success("DeepSeek Browserless: Generation completed successfully.")

            await response_queue.put(None)
            return True

        except Exception as e:
            Logger.error(f"DeepSeek Browserless: Connection error: {e}")
            return False

    def _locate_send_control(self):
        # DeepSeek UI classes change constantly. The composer is at the bottom,
        # so the Send/Stop button is reliably the very last div[role='button'] on the page.
        return self.page.locator("div[role='button']").last

    async def _has_visible_selector(
        self,
        selectors: List[str],
        *,
        max_candidates: int = 8,
    ) -> bool:
        if not self.page:
            return False

        for selector in selectors:
            try:
                locator = self.page.locator(selector)
                count = await locator.count()
            except Exception:
                continue

            for idx in range(min(count, max_candidates)):
                try:
                    if await locator.nth(idx).is_visible():
                        return True
                except Exception:
                    continue

        return False

    async def _detect_deepseek_shell_state(self) -> str:
        if not self.page:
            return "unknown"

        try:
            url_lower = str(self.page.url or "").lower()
        except Exception:
            url_lower = ""

        if any(token in url_lower for token in ("sign_in", "signin", "sign-in")):
            return "auth"
        if await self._has_visible_selector(self.SIGN_IN_SELECTORS):
            return "auth"
        if await self._has_visible_selector(self.CHAT_READY_SELECTORS):
            return "chat"
        return "unknown"

    async def _wait_for_deepseek_shell_state(
        self,
        timeout_ms: int = 60000,
        poll_interval_s: float = 0.05,
    ) -> str:
        deadline = time.time() + max(0.0, float(timeout_ms) / 1000.0)

        while True:
            state = await self._detect_deepseek_shell_state()
            if state != "unknown":
                return state

            if time.time() >= deadline:
                return "unknown"

            await asyncio.sleep(max(0.05, float(poll_interval_s)))

    async def login(self):
        """
        Handles the login process if redirected to the sign-in page.
        """
        try:
            await self.page.wait_for_load_state("domcontentloaded")
        except Exception:
            pass

        shell_state = await self._wait_for_deepseek_shell_state(timeout_ms=60000)
        if shell_state == "unknown":
            Logger.debug(
                "DeepSeek: chat/auth UI did not stabilize before auth check. "
                "Proceeding with best-effort state detection."
            )
            shell_state = await self._detect_deepseek_shell_state()

        is_sign_in_page = shell_state == "auth"

        # Check if we were redirected to sign in
        if is_sign_in_page:
            Logger.info("Redirected to sign in page.")
            
            auto_login = bool(self.config_manager.get_setting("providers_credentials", "auto_login"))
            
            if auto_login:
                email = ""
                password = ""
                pair = self.ece_active_pair()
                if not pair:
                    Logger.warning(
                        "Auto-login is enabled but no DeepSeek accounts are configured in Credential Manager. "
                        "Waiting for manual login..."
                    )
                    try:
                        await self.page.wait_for_selector("textarea", timeout=0)
                        Logger.success("Manual login detected.")
                    except Exception as e:
                        Logger.error(f"Error waiting for manual login: {e}")
                    return

                email = pair.email
                password = pair.password

                if not email or not password:
                    Logger.error("DeepSeek account is missing an email or password.")
                    return

                Logger.info("Auto-login enabled. Attempting to log in...")

                try:
                    # Wait for the form to appear
                    await self.page.wait_for_selector(
                        ".ds-sign-in-form__main, .ds-sign-in-form-wrapper, .ds-auth-form-wrapper, .ds-sign-up-form__main",
                        timeout=30000,
                    )

                    form_root = self.page.locator(
                        ".ds-sign-in-form-wrapper, .ds-sign-up-form-wrapper, .ds-auth-form-wrapper"
                    )
                    if await form_root.count() == 0:
                        form_root = self.page.locator("body")
                    
                    # Fill email
                    Logger.debug(f"Entering email: {email}")
                    email_input = form_root.first.locator(
                        "input[autocomplete='username'], "
                        "input[type='text'][placeholder*='email'], "
                        "input[type='text'][placeholder*='Email'], "
                        "input[type='text'][placeholder*='Phone']"
                    )
                    if await email_input.count() == 0:
                        email_input = form_root.first.locator("input[type='text']")
                    await email_input.first.fill(email)
                    
                    # Fill password
                    Logger.debug("Entering password...")
                    password_input = form_root.first.locator(
                        "input[autocomplete='current-password'], input[type='password']"
                    )
                    await password_input.first.fill(password)
                    
                    # Click login button
                    Logger.debug("Clicking login button...")
                    login_button = form_root.first.locator("button", has_text="Log in")
                    if await login_button.count() == 0:
                        login_button = form_root.first.locator("button.ds-basic-button--primary")
                    if await login_button.count() == 0:
                        login_button = self.page.locator("button", has_text="Log in")
                    await login_button.first.click()
                    
                    # Wait for navigation back to the chat page
                    await self.page.wait_for_selector("textarea", timeout=60000)
                    Logger.success("Login successful.")

                    self.ece_mark_used(email)
                    
                except Exception as e:
                    Logger.error(f"Error during auto-login: {e}")
            else:
                Logger.info("Auto-login disabled. Waiting for manual login...")
                # Wait indefinitely (or until closed) for the user to log in and reach the chat page
                try:
                    await self.page.wait_for_selector("textarea", timeout=0)
                    Logger.success("Manual login detected.")
                except Exception as e:
                    Logger.error(f"Error waiting for manual login: {e}")
        else:
            Logger.info("DeepSeek chat UI detected (or sign-in UI not found). Continuing...")
            self._mark_active_ece_pair_used()

    async def _get_document_lang(self) -> str:
        if not self.page:
            return ""

        try:
            lang = await self.page.evaluate(
                "() => {"
                "  const el = document.documentElement;"
                "  if (!el) return '';"
                "  return (el.getAttribute('lang') || el.lang || '').toString();"
                "}"
            )
        except Exception as e:
            Logger.debug(f"Failed to read DeepSeek document language: {e}")
            return ""

        if not isinstance(lang, str):
            try:
                lang = str(lang)
            except Exception:
                return ""

        return lang.strip()

    @staticmethod
    def _is_english_lang(lang: str) -> bool:
        normalized = (lang or "").strip().lower()
        if not normalized:
            return False
        if normalized == "en-us":
            return True
        if normalized == "en" or normalized.startswith("en-"):
            return True
        return False

    async def check_ui_language(self, status_callback: Optional[Callable[[str], None]] = None) -> bool:
        """
        Detect the current DeepSeek UI language via <html lang="...">.

        Some IntenseRP automation uses English UI text (placeholders/toggle labels),
        so a non-English DeepSeek interface can break interactions.
        """
        lang = await self._get_document_lang()
        self.last_document_lang = lang or None

        ok = self._is_english_lang(lang)
        self.ui_language_ok = ok

        if ok:
            self._non_english_ui_warned = False
            self._non_english_ui_warned_lang = None
            return True

        # Warn only once per detected language value to avoid log spam.
        if (not self._non_english_ui_warned) or (self._non_english_ui_warned_lang != lang):
            self._non_english_ui_warned = True
            self._non_english_ui_warned_lang = lang

            detected = lang or "<unset>"
            Logger.warning(
                f"DeepSeek UI language detected as '{detected}'. "
                "IntenseRP currently expects English UI (en-US). "
                "Please change DeepSeek language to English in the browser window, then refresh/reload."
            )
            if status_callback:
                status_callback("DeepSeek UI language is not English. Please change it to English (en-US).")

        return False

    async def require_english_ui(self) -> None:
        ok = await self.check_ui_language()
        if ok:
            return

        detected = self.last_document_lang or "<unset>"
        Logger.warning(
            f"DeepSeek UI language is not English (detected: {detected}). "
            "IntenseRP currently requires DeepSeek UI language to be English (en-US). "
            "Proceeding anyway since UI may visually match or selectors may still apply."
        )

    def _resolve_deepthink_flags(self, model: str) -> tuple[bool, bool]:
        enable_deepthink = bool(self.config_manager.get_setting("deepseek_behavior", "enable_deepthink"))
        send_deepthink = bool(self.config_manager.get_setting("deepseek_behavior", "send_deepthink"))

        mode = resolve_behavior_mode(model, self.provider)
        if mode == MODE_CHAT:
            return enable_deepthink, send_deepthink
        if mode == MODE_REASONER:
            return True, send_deepthink

        return enable_deepthink, send_deepthink

    def _resolve_deepseek_request_settings(self, model: str, overrides: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
        resolved_model = (model or "").strip() or "deepseek-auto"
        deepthink_enabled, send_deepthink = self._resolve_deepthink_flags(resolved_model)
        search_enabled = bool(self.config_manager.get_setting("deepseek_behavior", "enable_search"))
        send_as_text_file = bool(self.config_manager.get_setting("deepseek_behavior", "send_as_text_file"))
        model_type = resolve_deepseek_model_type(resolved_model, self.provider)

        # UI setting override for expert mode
        if bool(self.config_manager.get_setting("deepseek_behavior", "expert_mode")):
            model_type = DEEPSEEK_MODEL_TYPE_EXPERT

        settings = {
            "deepthink_enabled": bool(deepthink_enabled),
            "send_deepthink": bool(send_deepthink),
            "search_enabled": bool(search_enabled),
            "send_as_text_file": bool(send_as_text_file),
            "model_type": model_type,
        }

        if overrides:
            for key in ("deepthink_enabled", "send_deepthink", "search_enabled", "send_as_text_file"):
                if key in overrides:
                    settings[key] = bool(overrides[key])

        return settings

    def _get_first_chunk_timeout_s(self) -> float:
        try:
            value = float(
                self.config_manager.get_setting("deepseek_behavior", "first_chunk_timeout")
                or self.INTERCEPT_FIRST_CHUNK_TIMEOUT_S
            )
        except Exception:
            value = self.INTERCEPT_FIRST_CHUNK_TIMEOUT_S
        return max(value, 5.0)

    def _extract_deepseek_macros_from_text(self, text: str) -> tuple[str, Dict[str, bool]]:
        return extract_macro_overrides(text, macro_actions=COMMON_REQUEST_MACRO_ACTIONS)

    def _strip_deepseek_macros_from_messages(self, messages: List[Any]) -> tuple[List[Any], Dict[str, bool]]:
        return strip_macros_from_messages(messages, macro_actions=COMMON_REQUEST_MACRO_ACTIONS)

    def _read_clean_regeneration_state(self) -> Optional[Dict[str, Any]]:
        return read_clean_regeneration_state(
            self.cache_manager,
            self.clean_regen_state_cache_key,
            log_label="Clean Regeneration",
        )

    def _write_clean_regeneration_state(self, state: Dict[str, Any]) -> None:
        write_clean_regeneration_state(
            self.cache_manager,
            self.clean_regen_state_cache_key,
            state,
        )

    def _build_multi_slot_cache_state(
        self,
        *,
        effective_deepthink: bool,
        enable_search: bool,
        send_as_text_file: bool,
        model_type: str,
    ) -> Dict[str, Any]:
        return {
            "deepthink_enabled": bool(effective_deepthink),
            "search_enabled": bool(enable_search),
            "send_as_text_file": bool(send_as_text_file),
            "model_type": (
                DEEPSEEK_MODEL_TYPE_EXPERT
                if str(model_type or "").strip().lower() == DEEPSEEK_MODEL_TYPE_EXPERT
                else DEEPSEEK_MODEL_TYPE_DEFAULT
            ),
        }

    def _parse_conversation_info_from_url(self, url: str) -> Optional[Dict[str, str]]:
        normalized_url = str(url or "").strip()
        if not normalized_url:
            return None

        match = self.CONVERSATION_URL_RE.match(normalized_url)
        if not match:
            return None

        conversation_id = str(match.group(1) or "").strip()
        if not conversation_id:
            return None

        return {
            "conversation_id": conversation_id,
            "conversation_url": f"https://chat.deepseek.com/a/chat/s/{conversation_id}",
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

    @classmethod
    def _build_followup_request_headers(cls, source_headers: Any) -> Dict[str, str]:
        if not isinstance(source_headers, dict):
            return {}

        forwarded: Dict[str, str] = {}
        for key, value in source_headers.items():
            try:
                name = str(key or "").strip().lower()
                text = str(value or "").strip()
            except Exception:
                continue
            if not name or not text:
                continue
            if name in cls.FOLLOWUP_REQUEST_HEADER_ALLOWLIST or name.startswith("x-"):
                forwarded[name] = text
        return forwarded

    @staticmethod
    def _is_deepseek_success_code(value: Any) -> bool:
        if value is None:
            return False
        try:
            return int(value) == 0
        except Exception:
            return str(value).strip() == "0"

    @classmethod
    def _is_delete_response_success(cls, status: int, response_text: str) -> bool:
        if not (200 <= int(status or 0) < 300):
            return False

        try:
            payload = json.loads(response_text or "")
        except Exception:
            return False
        if not isinstance(payload, dict):
            return False
        if not cls._is_deepseek_success_code(payload.get("code")):
            return False

        data = payload.get("data")
        if isinstance(data, dict) and "biz_code" in data:
            return cls._is_deepseek_success_code(data.get("biz_code"))
        return True

    @staticmethod
    def _format_delete_response_preview(response_text: str, limit: int = 1000) -> str:
        response_preview = str(response_text or "").strip()
        if not response_preview:
            return "<empty>"

        try:
            response_preview = json.dumps(
                json.loads(response_preview),
                ensure_ascii=True,
                separators=(",", ":"),
            )
        except Exception:
            pass

        if len(response_preview) > limit:
            return response_preview[:limit] + "...<truncated>"
        return response_preview

    async def _delete_conversation_by_id(self, conversation_id: str) -> bool:
        normalized_id = str(conversation_id or "").strip()
        if not normalized_id:
            return False

        headers = self._build_followup_request_headers(
            getattr(self, "_last_followup_request_headers", {}) or {}
        )
        headers.setdefault("accept", "application/json, text/plain, */*")
        headers.setdefault("content-type", "application/json")
        headers.setdefault("origin", "https://chat.deepseek.com")
        headers.setdefault("referer", "https://chat.deepseek.com/")
        cookies = await self._get_context_cookie_dict()
        auth_state = "present" if str(headers.get("authorization") or "").strip() else "missing"

        Logger.extra_debug(
            "DeepSeek: auto-delete request -> "
            f"POST /api/v0/chat_session/delete chat_session_id={normalized_id}; "
            f"authorization={auth_state}; cookies={len(cookies)}"
        )
        try:
            if getattr(self, "_http_client", None) is None or self._http_client.is_closed:
                limits = httpx.Limits(max_keepalive_connections=20, max_connections=40, keepalive_expiry=120.0)
                self._http_client = httpx.AsyncClient(http2=False, limits=limits, verify=False)
            client = self._http_client
            if True:
                response = await client.post(
                    "https://chat.deepseek.com/api/v0/chat_session/delete",
                    headers=headers,
                    cookies=cookies,
                    json={"chat_session_id": normalized_id},
                    timeout=20.0,
                )
        except Exception as e:
            Logger.warning(f"DeepSeek: failed to auto-delete chat {normalized_id}: {e}")
            return False

        status = int(response.status_code or 0)
        response_text = str(response.text or "").strip()
        ok = self._is_delete_response_success(status, response_text)
        response_preview = self._format_delete_response_preview(response_text)
        response_error = ""

        error_preview = response_error or "<none>"
        Logger.extra_debug(
            "DeepSeek: auto-delete response -> "
            f"chat_session_id={normalized_id}; ok={ok}; status={status}; "
            f"error={error_preview}; body={response_preview}"
        )

        if ok:
            return True

        detail = str(response_error or response_text).strip()
        suffix = f" ({detail[:180]})" if detail else ""
        Logger.warning(
            f"DeepSeek: failed to auto-delete chat {normalized_id} (status={status}){suffix}"
        )
        return False

    async def _auto_delete_current_chat(self) -> bool:
        current_info = await self._get_current_conversation_info()
        if current_info is None:
            Logger.debug("DeepSeek: auto-delete skipped because the current chat ID was not available.")
            return False

        conversation_id = str(current_info.get("conversation_id") or "").strip()
        if not conversation_id:
            Logger.debug("DeepSeek: auto-delete skipped because the current chat ID was empty.")
            return False

        try:
            await self._click_new_chat()
            await asyncio.sleep(0.1)
        except Exception as e:
            Logger.warning(
                f"DeepSeek: auto-delete skipped because a replacement chat could not be prepared: {e}"
            )
            return False

        if await self._delete_conversation_by_id(conversation_id):
            Logger.info("DeepSeek: auto-deleted the completed chat.")
            return True

        return False

    async def _open_cached_conversation(self, conversation_url: str) -> bool:
        if not self.page:
            return False

        target_url = str(conversation_url or "").strip()
        if not target_url:
            return False

        try:
            await self.page.goto(target_url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            Logger.warning(f"Multi-Slot Cache (DeepSeek): failed to open cached chat URL: {e}")
            return False

        try:
            shell_state = await self._wait_for_deepseek_shell_state(timeout_ms=60000)
        except Exception as e:
            Logger.warning(f"Multi-Slot Cache (DeepSeek): chat shell did not become ready: {e}")
            return False

        return shell_state == "chat"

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
            log_label="Multi-Slot Cache (DeepSeek)",
        )
        entry = find_multi_slot_cache_entry(payload, account_key, formatted_message, multi_slot_state)
        if entry is None:
            return False

        current_info = await self._get_current_conversation_info()
        if current_info is None or current_info["conversation_id"] != entry["conversation_id"]:
            Logger.info("Multi-Slot Cache (DeepSeek): opening cached conversation for regeneration...")
            opened = await self._open_cached_conversation(entry["conversation_url"])
            if not opened:
                return False
            current_info = await self._get_current_conversation_info()
            if current_info is None or current_info["conversation_id"] != entry["conversation_id"]:
                Logger.warning(
                    "Multi-Slot Cache (DeepSeek): cached conversation URL opened, but the expected "
                    "chat ID was not available. Falling back to a new chat."
                )
                return False

        try:
            await self.set_deepthink_state(bool(multi_slot_state.get("deepthink_enabled")))
            await self.set_search_state(bool(multi_slot_state.get("search_enabled")))
            await asyncio.sleep(0.1)
        except Exception:
            pass

        Logger.info("Multi-Slot Cache (DeepSeek): cached prompt match found. Attempting to regenerate...")
        completion_armed.set()
        if not await self._click_regenerate():
            completion_armed.clear()
            Logger.warning(
                "Multi-Slot Cache (DeepSeek): regenerate button unavailable. Removing cached entry."
            )
            remove_multi_slot_cache_entry(
                self.cache_manager,
                self.multi_slot_cache_key,
                account_key,
                entry["conversation_id"],
                log_label="Multi-Slot Cache (DeepSeek)",
            )
            return False

        try:
            await asyncio.wait_for(completion_started.wait(), timeout=20.0)
        except asyncio.TimeoutError:
            completion_armed.clear()
            Logger.warning(
                "Multi-Slot Cache (DeepSeek): completion request not observed after clicking "
                "Regenerate. Removing cached entry."
            )
            remove_multi_slot_cache_entry(
                self.cache_manager,
                self.multi_slot_cache_key,
                account_key,
                entry["conversation_id"],
                log_label="Multi-Slot Cache (DeepSeek)",
            )
            return False

        return True

    async def generate_response(
        self,
        message: Union[str, List[Any]],
        model: str = "deepseek-auto",
        stream: bool = False,
        temperature: float = None,
        top_p: float = None,
        max_tokens: int | None = None,
        abort_event: asyncio.Event = None,
        vision_attachments: Optional[List[Any]] = None,
    ):
        """
        Generates a response from DeepSeek.
        This function intercepts the network request to support streaming.
        """
        _ = max_tokens
        response_queue = asyncio.Queue()
        completion_armed = asyncio.Event()
        completion_started = asyncio.Event()
        completion_claim_lock = asyncio.Lock()
        completion_claimed = False
        intercepted_activity_count = 0
        intercepted_response: httpx.Response | None = None
        intercepted_request_abort = asyncio.Event()
        intercepted_request_finished = asyncio.Event()

        def get_intercepted_activity_count() -> int:
            return intercepted_activity_count

        async def abort_intercepted_request() -> None:
            intercepted_request_abort.set()
            response = intercepted_response
            if response is not None:
                try:
                    await response.aclose()
                except Exception as e:
                    Logger.debug(f"DeepSeek: failed to close intercepted response: {e}")
            try:
                await self._click_stop_button()
            except Exception as e:
                Logger.debug(f"DeepSeek: failed to click Stop during timeout handling: {e}")

        # Some selectors rely on English UI text; fail fast with a clear error instead of hanging.
        # NOTE: this must happen BEFORE the try/finally that unroutes interceptors, otherwise a
        # RuntimeError here would skip cleanup and leave orphaned page routes that silently intercept
        # every subsequent DeepSeek API call, making the browser appear permanently stuck.
        try:
            await self.require_english_ui()
        except Exception:
            raise
        
        # Reset state for new generation
        try:
            await self.page.bring_to_front()
        except Exception as e:
            Logger.debug(f"DeepSeek: failed to bring page to front: {e}")

        self.fragment_types_list = []
        self.thinking_active = False
        self.abort_requested = False
        self.current_abort_event = abort_event
        self._reset_stream_parser()
        self._last_generation_censored = False
        self._stream_full_response_text = ""
        self._stream_thinking_text = ""
        self._reasoning_carryover.reset()
        resolved_model = (model or "").strip() or "deepseek-auto"
        self.current_model = resolved_model

        macros_overrides: Dict[str, bool] = {}
        message_for_formatting = message
        if isinstance(message, list):
            message_for_formatting, macros_overrides = self._strip_deepseek_macros_from_messages(message)
        elif isinstance(message, str):
            message_for_formatting, macros_overrides = self._extract_deepseek_macros_from_text(message)

        if macros_overrides:
            Logger.debug(f"DeepSeek macros applied: {macros_overrides}")

        # Store macro overrides for _format_messages to use
        self._current_macro_overrides = dict(macros_overrides)

        effective_settings = self._resolve_deepseek_request_settings(resolved_model, overrides=macros_overrides)
        effective_deepthink = effective_settings["deepthink_enabled"]
        effective_send_deepthink = effective_settings["send_deepthink"]
        enable_search = effective_settings["search_enabled"]
        send_as_text_file = effective_settings["send_as_text_file"]
        effective_model_type = effective_settings["model_type"]
        self.current_send_deepthink = effective_send_deepthink
        has_vision_attachments = bool(vision_attachments)
        if has_vision_attachments:
            Logger.info(f"DeepSeek: vision request includes {len(vision_attachments or [])} image attachment(s).")
        
        async def handle_route(route):
            nonlocal completion_claimed, intercepted_activity_count, intercepted_response
            request = route.request
            if not completion_armed.is_set():
                await route.continue_()
                return

            async with completion_claim_lock:
                if completion_claimed:
                    await route.continue_()
                    return

                # Only intercept POST requests that look like chat completion/regenerate calls.
                # Since we now use a broad pattern (all /api/**), we must filter here to avoid
                # intercepting unrelated API calls (e.g. history, session management, etc.).
                #
                # DeepSeek changes their API paths frequently. We match known substrings first,
                # then fall back to inspecting the POST body for completion-like fields so that
                # endpoint renames don't silently break interception.
                _req_url = str(route.request.url or "").lower()
                _req_method = str(route.request.method or "").upper()
                if _req_method != "POST":
                    await route.continue_()
                    return

                # Known URL substrings (fast path)
                _KNOWN_COMPLETION_SLUGS = (
                    "/chat/completion",
                    "/chat/completions",
                    "/chat/regenerate",
                    "/chat/send",
                    "/chat/message",
                )
                _is_completion = any(slug in _req_url for slug in _KNOWN_COMPLETION_SLUGS)

                # Heuristic fallback: inspect the POST body for completion-like fields.
                # This catches endpoint renames we haven't seen yet.
                if not _is_completion:
                    try:
                        _post_json = route.request.post_data_json
                        if isinstance(_post_json, dict):
                            _body_keys = set(_post_json.keys())
                            # DeepSeek completion payloads always carry a prompt/message +
                            # a chat_session_id or parent_message_id.
                            _has_prompt = bool(_body_keys & {"prompt", "messages", "message", "content"})
                            _has_session = bool(_body_keys & {"chat_session_id", "session_id", "parent_message_id", "ref_file_ids"})
                            if _has_prompt or _has_session:
                                _is_completion = True
                                Logger.info(
                                    f"DeepSeek: intercepted completion-like POST via body heuristic: {_req_url}"
                                )
                    except Exception:
                        pass

                if not _is_completion:
                    # Log non-completion POSTs during armed window for diagnostics.
                    Logger.extra_debug(
                        f"DeepSeek: armed but skipping non-completion POST: {_req_url}"
                    )
                    await route.continue_()
                    return

                completion_claimed = True
                completion_started.set()

            # ----------------------------------------------------------------
            # CRITICAL: route MUST be resolved (fulfilled / aborted / continued)
            # on every exit path — including exceptions thrown before the try block
            # below. If handle_route exits without resolving the route, Playwright
            # holds the browser request open forever → browser freezes permanently.
            # The outer try/finally guarantees resolution even on unexpected throws.
            # ----------------------------------------------------------------
            full_response_body = bytearray()
            response_headers = {}
            aborted = False
            route_resolved = False

            try:
                Logger.info("Intercepting DeepSeek API request...")
                Logger.debug(f"Intercepted request to: {request.url}")

                # Prepare headers and cookies
                headers = await request.all_headers()
                # Remove headers auto-generated by httpx
                headers.pop("content-length", None)
                headers.pop("host", None)
                self._last_followup_request_headers = self._build_followup_request_headers(headers)

                # Get cookies from the context
                cookies = await self.context.cookies()
                cookie_dict = {c['name']: c['value'] for c in cookies}

                # Get the original post data
                post_data = request.post_data_json

                try:
                    if getattr(self, "_http_client", None) is None or self._http_client.is_closed:
                        limits = httpx.Limits(max_keepalive_connections=20, max_connections=40, keepalive_expiry=120.0)
                        self._http_client = httpx.AsyncClient(http2=False, limits=limits, verify=False)
                    client = self._http_client
                    if True:
                        try:
                            Logger.info("Streaming response from DeepSeek...")
                            # Align httpx stream timeout with the idle-timeout used in _iterate_response_queue
                            # (INTERCEPT_IDLE_TIMEOUT_S = 75s) plus a small buffer so httpx doesn't cut
                            # the TCP connection before our idle-timeout fires and we get a clean abort.
                            _stream_timeout = httpx.Timeout(connect=30.0, read=self.INTERCEPT_IDLE_TIMEOUT_S + 15.0, write=30.0, pool=10.0)
                            async with client.stream("POST", request.url, headers=headers, cookies=cookie_dict, json=post_data, timeout=_stream_timeout) as response:
                                intercepted_response = response
                                # Capture headers to forward them later
                                # We specifically need Content-Type so the frontend knows it's an SSE stream
                                for k, v in response.headers.items():
                                    response_headers[k] = v

                                async for chunk in response.aiter_bytes():
                                    intercepted_activity_count += 1
                                    # Check if abort was requested
                                    if (
                                        intercepted_request_abort.is_set()
                                        or self.abort_requested
                                        or (abort_event and abort_event.is_set())
                                    ):
                                        Logger.debug("Abort detected during streaming, stopping...")
                                        aborted = True
                                        break

                                    full_response_body.extend(chunk)
                                    # Process chunk for streaming
                                    await self._process_chunk(chunk, response_queue)

                                if (
                                    not aborted
                                    and (not intercepted_request_abort.is_set())
                                    and not self.abort_requested
                                ):
                                    await self._process_chunk(b"", response_queue, final=True)

                        except httpx.ReadError as e:
                            if (
                                not aborted
                                and (not intercepted_request_abort.is_set())
                                and not self.abort_requested
                            ):
                                await self._reset_http_client()
                                Logger.error(f"Read error during intercepted request: {e}")
                                await response_queue.put({"error": str(e)})
                        except Exception as e:
                            if (
                                not aborted
                                and (not intercepted_request_abort.is_set())
                                and not self.abort_requested
                            ):
                                await self._reset_http_client()
                                Logger.error(f"Error during intercepted request: {e}")
                                await response_queue.put({"error": str(e)})
                except RuntimeError as e:
                    # Ignore RuntimeError from async generator cleanup during abort
                    if "async generator" in str(e) or "cancel scope" in str(e):
                        Logger.debug(f"Ignored expected error during abort: {e}")
                    else:
                        Logger.error(f"Unexpected RuntimeError during DeepSeek intercept: {e}")
                finally:
                    intercepted_response = None

                # Log the aborted state; the timeout/abort path already attempted a UI stop click.
                if aborted or intercepted_request_abort.is_set() or self.abort_requested:
                    Logger.warning("DeepSeek generation was aborted before completion.")

                # Fulfill the original request so the UI updates
                try:
                    if aborted or intercepted_request_abort.is_set() or self.abort_requested:
                        await route.abort()
                    else:
                        # Forward the captured headers, especially Content-Type
                        await route.fulfill(body=bytes(full_response_body), status=200, headers=response_headers)
                    route_resolved = True
                except Exception as e:
                    Logger.error(f"Error finalizing route: {e}")
                    # Best-effort fallback: try abort so the browser isn't left hanging
                    if not route_resolved:
                        try:
                            await route.abort()
                            route_resolved = True
                        except Exception as _e2:
                            Logger.debug(f"DeepSeek: fallback route.abort() also failed: {_e2}")

            except Exception as _outer_exc:
                Logger.error(f"DeepSeek handle_route: unhandled exception before route resolution: {_outer_exc}")
            finally:
                # Last-resort guarantee: if the route is still unresolved (e.g. exception thrown
                # before the inner fulfill/abort block), abort it now. Without this the browser
                # hangs on the pending request indefinitely.
                if not route_resolved:
                    try:
                        await route.abort()
                    except Exception as _final_err:
                        Logger.debug(f"DeepSeek: final-resort route.abort() failed: {_final_err}")

                # Always signal end of stream so _iterate_response_queue unblocks.
                await response_queue.put(None)
                intercepted_request_finished.set()

            if (
                not aborted
                and (not intercepted_request_abort.is_set())
                and not self.abort_requested
                and route_resolved
            ):
                Logger.success("Response streaming completed.")

        # ----------------------------------------------------------------
        # Interception strategy:
        # DeepSeek changes their API paths periodically. Using two hard-coded
        # exact patterns (**/api/v0/chat/completion and **/api/v0/chat/regenerate)
        # silently fails the moment they bump the version or rename the endpoint.
        # Instead, intercept ALL POST requests under chat.deepseek.com/api/ and
        # let handle_route decide whether each request is a completion call.
        # ----------------------------------------------------------------
        _DEEPSEEK_API_PATTERN = "https://chat.deepseek.com/api/**"

        # Diagnostic listener: when completion_armed, log every outbound POST to
        # DeepSeek so the actual endpoint URL is always visible in the log.
        def _on_request_diagnostic(request) -> None:
            if not completion_armed.is_set():
                return
            if request.method.upper() != "POST":
                return
            url = str(request.url or "")
            if "deepseek.com" not in url:
                return
            Logger.debug(f"DeepSeek outbound POST (armed): {url}")

        # Set up interception using the permanent dispatcher to avoid per-request routing teardown/rebuild
        await self._setup_routing_dispatcher(_DEEPSEEK_API_PATTERN)
        self._current_route_handler = handle_route
        
        try:
            # Apply formatting
            formatted_message = self._format_messages(message_for_formatting)
            self._capture_diagnostics_prompt_snapshot(
                formatted_message,
                metadata={
                    "model": resolved_model,
                    "model_type": effective_model_type,
                    "deepthink_enabled": bool(effective_deepthink),
                    "search_enabled": bool(enable_search),
                    "send_as_text_file": bool(send_as_text_file),
                    "vision_attachments": len(vision_attachments or []),
                },
            )
            
            # Browserless Mode Execution Path
            enable_browserless = True
            try:
                enable_browserless = bool(self.config_manager.get_setting("application_settings", "enable_browserless"))
            except Exception:
                pass

            try:
                import curl_cffi
                self._browserless_available = True
            except ImportError:
                self._browserless_available = False

            self._browserless_mode = enable_browserless and self._browserless_available

            if self._browserless_mode:
                success = await self._generate_browserless_response_impl(
                    formatted_message=formatted_message,
                    effective_deepthink=effective_deepthink,
                    enable_search=enable_search,
                    effective_model_type=effective_model_type,
                    response_queue=response_queue,
                    abort_event=abort_event,
                    vision_attachments=vision_attachments,
                )
                if success:
                    async def _yield_queue():
                        while True:
                            item = await response_queue.get()
                            if item is None:
                                break
                            yield item
                    
                    async for item in _yield_queue():
                        yield item
                    return
                
                # If browserless failed, fallback dynamically
                Logger.warning("DeepSeek: Browserless mode failed or requires manual login. Falling back to Browser Mode...")
                self._browserless_mode = False
                
                try:
                    await super().start()
                    await self.login()
                    await self.page.bring_to_front()
                except Exception as launch_err:
                    Logger.error(f"DeepSeek Fallback: Failed to launch browser context: {launch_err}")
                    yield f"data: {json.dumps({'error': f'Browserless failed and browser fallback failed: {launch_err}'})}\n\n"
                    return

            # Check for Clean Regeneration
            clean_regeneration = bool(
                self.config_manager.get_setting("deepseek_behavior", "clean_regeneration")
            )
            if has_vision_attachments and clean_regeneration:
                Logger.info("DeepSeek: Clean Regeneration skipped for vision request.")
                clean_regeneration = False
            multi_slot_cache_enabled = bool(
                clean_regeneration
                and self.config_manager.get_setting("deepseek_behavior", "multi_slot_cache")
            )
            try:
                auto_delete_requested = bool(
                    self.config_manager.get_setting("deepseek_behavior", "auto_delete_chats")
                )
            except Exception:
                auto_delete_requested = False
            auto_delete_enabled = bool(auto_delete_requested and (not clean_regeneration))
            if auto_delete_requested and clean_regeneration:
                Logger.warning(
                    "DeepSeek: Delete Chat After Reply is skipped for this request because "
                    "Reuse Matching Chat is enabled."
                )
            regenerated = False
            current_cache_matched = False
            should_record_multi_slot = False
            clean_regen_state = None
            multi_slot_state = None
            
            if clean_regeneration:
                clean_regen_state = self._build_multi_slot_cache_state(
                    effective_deepthink=bool(effective_deepthink),
                    enable_search=bool(enable_search),
                    send_as_text_file=bool(send_as_text_file),
                    model_type=effective_model_type,
                )
                multi_slot_state = dict(clean_regen_state)

                last_message = self.cache_manager.read_cache(self.clean_regen_message_cache_key)
                last_state = self._read_clean_regeneration_state()

                message_matches = last_message == formatted_message
                state_matches = last_state == clean_regen_state

                if message_matches and state_matches:
                    current_cache_matched = True
                    Logger.info("Clean Regeneration: Message and settings match cache. Attempting to regenerate...")
                    completion_armed.set()
                    if await self._click_regenerate():
                        Logger.info("Clean Regeneration: Button clicked. Regenerating...")
                        try:
                            await asyncio.wait_for(completion_started.wait(), timeout=20.0)
                        except asyncio.TimeoutError:
                            Logger.warning(
                                "Clean Regeneration: completion request not observed after clicking "
                                "Regenerate. Falling back to new chat."
                            )
                        else:
                            regenerated = True
                            self.cache_manager.write_cache(self.clean_regen_message_cache_key, formatted_message)
                            self._write_clean_regeneration_state(clean_regen_state)
                    else:
                        Logger.warning("Clean Regeneration: Button not found or disabled. Falling back to new chat.")
                elif message_matches and not state_matches:
                    Logger.info("Clean Regeneration: Message matches cache but settings changed. Creating new chat.")
                else:
                    Logger.debug("Clean Regeneration: Message differs from cache. Creating new chat.")

            if (
                (not regenerated)
                and multi_slot_cache_enabled
                and multi_slot_state
                and (not current_cache_matched)
            ):
                regenerated = await self._try_multi_slot_regeneration(
                    formatted_message=formatted_message,
                    multi_slot_state=multi_slot_state,
                    completion_armed=completion_armed,
                    completion_started=completion_started,
                )
                if regenerated and clean_regen_state:
                    self.cache_manager.write_cache(self.clean_regen_message_cache_key, formatted_message)
                    self._write_clean_regeneration_state(clean_regen_state)
            
            if not regenerated:
                # Trigger UI interaction
                # Clear previous chat by clicking New Chat
                Logger.info("Preparing new chat session...")
                await self._click_new_chat()
                # Wait for the new chat textarea to be ready before doing anything else.
                # DeepSeek navigates to a new URL on "New Chat" — a blind sleep(0.1) is not enough.
                # If _enter_message runs before the new page renders, fill() lands on a stale DOM
                # node that gets discarded, the new textarea stays empty, all Enter presses are
                # ignored, and the 30s completion_started timeout fires with a frozen browser spinner.
                try:
                    await self.page.wait_for_selector(
                        "textarea[placeholder='Message DeepSeek'], textarea",
                        state="visible",
                        timeout=15000,
                    )
                except Exception as _wait_err:
                    Logger.warning(f"DeepSeek: textarea did not appear after new chat ({_wait_err}). Proceeding anyway.")

                # Apply settings before sending
                await self.set_model_type_state(effective_model_type)
                await self.set_deepthink_state(effective_deepthink)
                await self.set_search_state(enable_search)
                
                # Small delay for the toggles to take effect
                await asyncio.sleep(0.1)
                
                # Check if we should send as text file
                if send_as_text_file:
                    Logger.info("Sending message as text file...")
                    file_payload = {
                        "name": "prompt.txt",
                        "mimeType": "text/plain",
                        "buffer": formatted_message.encode("utf-8"),
                    }
                    await self._upload_file(file_payload)
                    await self.upload_vision_attachments(vision_attachments)
                    
                    # Get timeout from settings
                    upload_timeout = self.config_manager.get_setting("deepseek_behavior", "file_upload_timeout")
                    Logger.info("Sending request to DeepSeek...")
                    completion_armed.set()
                    await self._send_message(timeout=upload_timeout)
                else:
                    if has_vision_attachments:
                        await self.upload_vision_attachments(vision_attachments)
                    await self._enter_message(formatted_message)
                    Logger.info("Sending request to DeepSeek...")
                    completion_armed.set()
                    if has_vision_attachments:
                        upload_timeout = self.config_manager.get_setting("deepseek_behavior", "file_upload_timeout")
                        await self._send_message(timeout=upload_timeout)
                    else:
                        await self._send_message()
                
                # Update cache
                if clean_regeneration:
                    self.cache_manager.write_cache(self.clean_regen_message_cache_key, formatted_message)
                    self._write_clean_regeneration_state(clean_regen_state)
                    should_record_multi_slot = bool(multi_slot_cache_enabled and multi_slot_state)

            if not completion_started.is_set():
                # ── Retry loop: re-attempt sending if completion request wasn't observed ──
                # DeepSeek's React sometimes swallows the first click/Enter without actually
                # dispatching the API request. We retry the send action up to 2 more times
                # with short waits between attempts before giving up.
                _SEND_RETRY_WAIT_S = 8.0
                _SEND_MAX_RETRIES = 2
                for _retry_idx in range(_SEND_MAX_RETRIES + 1):
                    _wait_label = "initial" if _retry_idx == 0 else f"retry {_retry_idx}"
                    try:
                        await asyncio.wait_for(completion_started.wait(), timeout=_SEND_RETRY_WAIT_S)
                        Logger.debug(f"DeepSeek: completion request observed ({_wait_label}).")
                        break
                    except asyncio.TimeoutError:
                        if _retry_idx < _SEND_MAX_RETRIES:
                            Logger.warning(
                                f"DeepSeek: completion request not observed after "
                                f"{_SEND_RETRY_WAIT_S:.0f}s ({_wait_label}). "
                                f"Re-attempting send (retry {_retry_idx + 1}/{_SEND_MAX_RETRIES})..."
                            )
                            try:
                                Logger.debug(f"DeepSeek: Re-entering message before retry {_retry_idx + 1}...")
                                if send_as_text_file:
                                    file_payload = {
                                        "name": "prompt.txt",
                                        "mimeType": "text/plain",
                                        "buffer": formatted_message.encode("utf-8"),
                                    }
                                    await self._upload_file(file_payload)
                                    if has_vision_attachments:
                                        await self.upload_vision_attachments(vision_attachments)
                                    upload_timeout = self.config_manager.get_setting("deepseek_behavior", "file_upload_timeout")
                                    await self._send_message(timeout=upload_timeout)
                                else:
                                    if has_vision_attachments:
                                        await self.upload_vision_attachments(vision_attachments)
                                    await self._enter_message(formatted_message)
                                    await asyncio.sleep(0.5)
                                    if has_vision_attachments:
                                        upload_timeout = self.config_manager.get_setting("deepseek_behavior", "file_upload_timeout")
                                        await self._send_message(timeout=upload_timeout)
                                    else:
                                        await self._send_message()
                            except Exception as _resend_err:
                                Logger.debug(f"DeepSeek: re-send failed: {_resend_err}")
                        else:
                            Logger.error(
                                "DeepSeek: completion request was not observed after "
                                f"{(_SEND_MAX_RETRIES + 1) * _SEND_RETRY_WAIT_S:.0f}s "
                                f"({_SEND_MAX_RETRIES + 1} attempts). "
                                "The UI may have swallowed every click or the API endpoint changed. "
                                "Attempting to click Stop to unfreeze the browser UI..."
                            )
                            try:
                                await self._click_stop_button()
                            except Exception as _stop_err:
                                Logger.debug(f"DeepSeek: stop click after timeout failed: {_stop_err}")
                            yield f"data: {json.dumps({'error': 'DeepSeek: completion request not observed (send retry exhausted)'})}\n\n"
                            return
            
            # Yield responses from queue
            stream_had_error = False
            async for item in self._iterate_response_queue(
                response_queue,
                abort_event=abort_event,
                first_chunk_timeout_s=self._get_first_chunk_timeout_s(),
                idle_timeout_s=self.INTERCEPT_IDLE_TIMEOUT_S,
                on_timeout=abort_intercepted_request,
                activity_counter=get_intercepted_activity_count,
            ):
                if item is None:
                    break
                if isinstance(item, dict) and "error" in item:
                    stream_had_error = True
                    yield f"data: {json.dumps(item)}\n\n"
                    break
                
                yield item

            # --- Post-stream RP Feature Processing ---
            if (not stream_had_error) and (not self.abort_requested):
                self._run_post_stream_rp_features(message_for_formatting)

            if should_record_multi_slot and (not stream_had_error) and (not self.abort_requested):
                if self._last_generation_censored and not anti_censorship:
                    Logger.info(
                        "Multi-Slot Cache (DeepSeek): skipping cache save because the conversation "
                        "was censored."
                    )
                else:
                    conversation_info = await self._wait_for_current_conversation_info(timeout_ms=6000)
                    if conversation_info is None:
                        Logger.debug(
                            "Multi-Slot Cache (DeepSeek): could not resolve conversation URL after "
                            "generation; skipping cache save."
                        )
                    else:
                        upsert_multi_slot_cache_entry(
                            self.cache_manager,
                            self.multi_slot_cache_key,
                            self._get_multi_slot_cache_account_key(),
                            {
                                "conversation_id": conversation_info["conversation_id"],
                                "conversation_url": conversation_info["conversation_url"],
                                "prompt": formatted_message,
                                "state": multi_slot_state,
                            },
                            log_label="Multi-Slot Cache (DeepSeek)",
                        )

            if (
                auto_delete_enabled
                and (not stream_had_error)
                and (not self.abort_requested)
                and not (abort_event and abort_event.is_set())
            ):
                await self._auto_delete_current_chat()
                
        finally:
            if completion_started.is_set() and not intercepted_request_finished.is_set():
                try:
                    await asyncio.wait_for(intercepted_request_finished.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    Logger.debug("DeepSeek: timed out waiting for intercepted request cleanup.")
            # Cleanup interception
            self.current_abort_event = None
            self.abort_requested = False
            self.current_model = None
            self.current_send_deepthink = None
            self._last_generation_censored = False
            self._current_macro_overrides = {}
            self._reset_stream_parser()
            try:
                self.page.remove_listener("request", _on_request_diagnostic)
            except Exception:
                pass
            self._current_route_handler = None

            # Open new chat and refresh page on request complete or error to clear state
            if self.page and not getattr(self, "_browserless_mode", False):
                try:
                    if not self.page.is_closed():
                        Logger.info("DeepSeek: Request complete or error. Opening new chat and refreshing page...")
                        await self._click_new_chat()
                        await asyncio.sleep(0.5)
                        await self.page.reload(wait_until="domcontentloaded", timeout=45000)
                        Logger.success("DeepSeek: Page refreshed successfully.")
                except Exception as reload_err:
                    Logger.warning(f"DeepSeek: failed to open new chat and refresh page: {reload_err}")

    async def abort_generation(self):
        """
        Aborts the current generation request.
        Called by the API when client disconnects.
        """
        Logger.info("Abort generation requested...")
        self.abort_requested = True
        if self.current_abort_event:
            self.current_abort_event.set()
        # Click the stop button in DeepSeek UI
        await self._click_stop_button()

    def _deepseek_signature_looks_like_stop(self, signature: str | None) -> bool:
        if not signature:
            return False
        lowered = signature.lower()
        return any(token in lowered for token in ("stop", "cancel", "abort", "pause", "square"))

    async def _click_stop_button(self):
        """
        Clicks the Stop button in DeepSeek UI to cancel the ongoing generation.
        The Stop button appears in place of the Send button during generation.
        """
        try:
            stop_button = await self._locate_send_button()
            if stop_button is None or await stop_button.count() == 0:
                Logger.debug("Stop button not found.")

                return False

            is_disabled = await stop_button.get_attribute("aria-disabled")
            if is_disabled == "true":
                Logger.debug("Stop button is disabled (generation may have already stopped).")
                return False

            current_signature = await self._read_control_signature(stop_button)
            cached_send_signature = getattr(self, "_send_control_signature", None)
            if cached_send_signature and current_signature == cached_send_signature:
                Logger.debug("Composer control matches send mode. Skipping stop click.")
                return False
            if (not cached_send_signature) and (not self._deepseek_signature_looks_like_stop(current_signature)):
                Logger.debug("Composer control could not be verified as stop mode.")
                return False

            Logger.debug("Clicking Stop button...")
            await self._safe_click(stop_button, timeout_ms=3000)
            Logger.debug("Stop button clicked successfully.")
            return True
        except Exception as e:
            Logger.error(f"Error clicking stop button: {e}")
            return False

    def _format_messages(self, messages: Union[str, List[Any]]) -> str:
        # Gather RP context for injection
        reasoning_ctx = ""
        char_state_ctx = ""

        try:
            reasoning_enabled = bool(
                self.config_manager.get_setting("deepseek_behavior", "reasoning_context_carryover")
            )
        except Exception:
            reasoning_enabled = False

        if reasoning_enabled:
            reasoning_ctx = self._reasoning_carryover.get_context_block()

        try:
            char_tracking = bool(
                self.config_manager.get_setting("deepseek_behavior", "character_state_tracking")
            )
        except Exception:
            char_tracking = False

        if char_tracking:
            # Try to extract character name from messages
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
        """Try to extract the assistant/character name from the message list."""
        if isinstance(messages, list):
            for msg in messages:
                try:
                    role = msg.get("role", "") if isinstance(msg, dict) else getattr(msg, "role", "")
                    name = msg.get("name", "") if isinstance(msg, dict) else getattr(msg, "name", "")
                    if str(role) == "assistant" and name:
                        return str(name)
                except Exception:
                    continue
        # Fallback to config
        try:
            return str(
                self.config_manager.get_setting("formatting", "assistant_display_name") or "Character"
            )
        except Exception:
            return "Character"

    def _run_post_stream_rp_features(self, original_messages: Union[str, List[Any]]) -> None:
        """Run all post-stream RP feature processing.

        Called after a successful stream completes. Handles:
        - Feature 2: Reasoning context extraction from thinking output
        - Feature 5: Character state tracking from response
        - Feature 3: Response quality validation and logging
        """
        response_text = self._stream_full_response_text
        thinking_text = self._stream_thinking_text

        # --- Feature 2: Reasoning Context Carryover ---
        try:
            reasoning_enabled = bool(
                self.config_manager.get_setting("deepseek_behavior", "reasoning_context_carryover")
            )
        except Exception:
            reasoning_enabled = False

        if reasoning_enabled and thinking_text.strip():
            self._reasoning_carryover._current_thinking_buffer = thinking_text
            insights = self._reasoning_carryover.finalize_thinking()
            if insights:
                Logger.info(f"RP Reasoning Context: captured {len(insights)} insights for next request")

        # --- Feature 5: Character State Tracking ---
        try:
            char_tracking = bool(
                self.config_manager.get_setting("deepseek_behavior", "character_state_tracking")
            )
        except Exception:
            char_tracking = False

        if char_tracking and response_text.strip():
            char_name = self._extract_char_name_from_messages(original_messages)
            if char_name:
                changes = self._char_state_manager.update_from_response(char_name, response_text)
                if changes:
                    Logger.info(f"RP Character State ({char_name}): {', '.join(changes)}")

        # --- Feature 3: Response Quality Validation ---
        try:
            quality_enabled = bool(
                self.config_manager.get_setting("deepseek_behavior", "quality_validator")
            )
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

    @staticmethod
    def _get_stream_fragment_base_path(path: str | None) -> Optional[str]:
        normalized = str(path or "").strip()
        if not normalized:
            return None

        if normalized.startswith("response/fragments/"):
            parts = normalized.split("/")
            if len(parts) >= 3:
                return "/".join(parts[:3])
            return None

        if normalized.startswith("fragments/"):
            parts = normalized.split("/")
            if len(parts) >= 2:
                return "/".join(parts[:2])

        return None

    def _resolve_fragment_type_for_path(self, path: str | None) -> Optional[str]:
        normalized = str(path or "").strip()
        if not normalized or not hasattr(self, "fragment_types_list"):
            return None

        parts = normalized.split("/")
        try:
            if normalized.startswith("response/fragments/") and len(parts) >= 3:
                index = int(parts[2])
            elif normalized.startswith("fragments/") and len(parts) >= 2:
                index = int(parts[1])
            else:
                return None
        except ValueError:
            return None

        if not self.fragment_types_list:
            return None

        try:
            return str(self.fragment_types_list[index] or "").upper() or None
        except (IndexError, TypeError):
            return None

    def _remember_active_fragment(self, path: str | None) -> Optional[str]:
        base_path = self._get_stream_fragment_base_path(path)
        if base_path is None:
            return None

        self._stream_active_fragment_base_path = base_path
        fragment_type = self._resolve_fragment_type_for_path(base_path)
        if fragment_type:
            self._stream_active_fragment_type = fragment_type
        return fragment_type

    @staticmethod
    def _is_stream_text_fragment(fragment_type: str | None) -> bool:
        normalized = str(fragment_type or "").strip().upper()
        return normalized not in {"", "SEARCH", "TOOL_SEARCH"}

    def _append_stream_text(self, value: Any, *, send_deepthink: bool) -> str:
        text = str(value or "")
        fragment_type = str(self._stream_active_fragment_type or "").strip().upper()
        if not fragment_type:
            if getattr(self, "thinking_active", False):
                # Accumulate thinking text for reasoning carryover (Feature 2)
                self._stream_thinking_text += text
                return text if send_deepthink else ""
            # Non-thinking content: accumulate for quality validation + state tracking
            self._stream_full_response_text += text
            return text

        if fragment_type == "THINK":
            # Accumulate thinking text regardless of whether we send it
            self._stream_thinking_text += text
            return text if send_deepthink else ""
        if not self._is_stream_text_fragment(fragment_type):
            return ""
        # RESPONSE or other text fragment: accumulate for post-processing
        self._stream_full_response_text += text
        return text

    def _expand_relative_stream_ops(
        self,
        value: Any,
        *,
        base_path: str | None,
    ) -> list[dict[str, Any]]:
        if not isinstance(value, list):
            return []

        out: list[dict[str, Any]] = []
        for item in value:
            if not isinstance(item, dict):
                continue

            normalized_item = dict(item)
            item_path = str(normalized_item.get("p") or "").strip()
            if (
                base_path
                and item_path
                and not item_path.startswith("response/")
                and not item_path.startswith("fragments/")
            ):
                normalized_item["p"] = f"{base_path}/{item_path}"
            out.append(normalized_item)

        return out

    @staticmethod
    def _looks_like_stream_op_list(value: Any) -> bool:
        if not isinstance(value, list) or not value:
            return False
        return any(isinstance(item, dict) and ("p" in item) for item in value)

    async def _process_sse_line(self, line: str, queue: asyncio.Queue) -> None:
        if not line.startswith("data:"):
            return

        data_str = line[len("data:") :].strip()
        if data_str == "[DONE]":
            return

        try:
            # Cache settings once per chunk processing
            anti_censorship = self.config_manager.get_setting("deepseek_behavior", "anti_censorship")
            send_deepthink = (
                self.current_send_deepthink
                if self.current_send_deepthink is not None
                else self.config_manager.get_setting("deepseek_behavior", "send_deepthink")
            )
            data = json.loads(data_str)
            content = ""
            finish_reason = None
            
            # Normalize updates to a list of operations
            ops = []
            
            if "v" in data:
                v = data["v"]
                p = data.get("p")
                o = data.get("o")
                relative_base_path = p or self._stream_active_fragment_base_path

                # Case 1: Batch update (v is list of ops)

                # ---------------- RYAN!! ----------------
                    # TO RYAN: STOP REMOVING COMMENTS
                    # I KNOW YOU HATE THEIR COLOR BUT THEY'RE FOR CONTRIBUTORS
                    # YOU CAN JUST USE A DARK THEME IF IT BOTHERS YOU
                # ---------------- RYAN!! ----------------

                if p is None or (p == "response" and o == "BATCH"):
                    if self._looks_like_stream_op_list(v):
                        ops = self._expand_relative_stream_ops(v, base_path=relative_base_path)
                    elif isinstance(v, str):
                        # Direct content update (inconsistent here - once I caught this happening but it seems like a bug on their side)
                        content = self._append_stream_text(v, send_deepthink=bool(send_deepthink))
                    elif isinstance(v, dict):
                        # Initial response payload: {"response": {"fragments": [...]}}
                        # DeepSeek now sends the first fragment inline in the
                        # opening payload rather than as a separate APPEND event
                        response_obj = v.get("response", v)
                        if isinstance(response_obj, dict):
                            fragments = response_obj.get("fragments")
                            if isinstance(fragments, list) and fragments:
                                ops = [{"p": "response/fragments", "o": "APPEND", "v": fragments}]
            
                # Case 2: Single Path-based update
                else:
                    if self._looks_like_stream_op_list(v):
                        expanded_ops = self._expand_relative_stream_ops(v, base_path=p)
                        ops = expanded_ops or [{"p": p, "o": o, "v": v}]
                    else:
                        ops = [{"p": p, "o": o, "v": v}]

            # Process all operations
            should_stop_processing = False
            
            for item in ops:
                if not isinstance(item, dict):
                    continue
                    
                item_p = item.get("p")
                item_o = item.get("o")
                item_v = item.get("v")
                

                # Check for Anti-Censorship (CONTENT_FILTER)
                if item_p in ("status", "response/status") and item_v == "CONTENT_FILTER":
                    self._last_generation_censored = True

                if anti_censorship:
                    if item_p in ("status", "response/status") and item_v == "CONTENT_FILTER":
                        Logger.info("Anti-Censorship triggered: returning stop gracefully")
                        finish_reason = "stop"
                        if getattr(self, "thinking_active", False):
                            if send_deepthink:
                                content += "</think>"
                            self.thinking_active = False
                        should_stop_processing = True
                        break

                # Status update
                if item_p in ("status", "response/status"):
                    if item_v == "FINISHED":
                        finish_reason = "stop"
                        # Close think tag if open
                        if getattr(self, "thinking_active", False):
                            if send_deepthink:
                                content += "</think>"
                            self.thinking_active = False
                
                # Fragments append (New Fragment)
                # Handle both 'fragments' and 'response/fragments'
                elif (item_p == "fragments" or item_p == "response/fragments") and item_o == "APPEND":
                    fragments = item_v
                    if isinstance(fragments, list):
                        for frag in fragments:
                            if isinstance(frag, dict):
                                frag_type = str(frag.get("type") or "").upper()
                                # Store type by index (len of list before append)
                                if not hasattr(self, "fragment_types_list"):
                                    self.fragment_types_list = []
                                self.fragment_types_list.append(frag_type)
                                self._stream_active_fragment_type = frag_type
                                self._stream_active_fragment_base_path = (
                                    "response/fragments/-1"
                                    if str(item_p).startswith("response/")
                                    else "fragments/-1"
                                )
                                

                                
                                # Handle THINK start
                                if frag_type == "THINK":
                                    if send_deepthink:
                                        content += "<think>"
                                    self.thinking_active = True
                                
                                # Handle RESPONSE start (end of THINK if active)
                                if frag_type == "RESPONSE" and getattr(self, "thinking_active", False):
                                    if send_deepthink:
                                        content += "</think>"
                                    self.thinking_active = False
                                
                                # Initial content
                                if "content" in frag:
                                    content += self._append_stream_text(
                                        frag["content"],
                                        send_deepthink=bool(send_deepthink),
                                    )

                # Content update: response/fragments/0/content OR fragments/0/content
                elif item_p and (item_p.startswith("response/fragments/") or item_p.startswith("fragments/")) and item_p.endswith("/content"):
                    self._remember_active_fragment(item_p)
                    content += self._append_stream_text(
                        item_v,
                        send_deepthink=bool(send_deepthink),
                    )
                        
                # Status update: response/fragments/0/status
                elif item_p and (item_p.startswith("response/fragments/") or item_p.startswith("fragments/")) and item_p.endswith("/status"):
                    self._remember_active_fragment(item_p)
                    if item_v == "FINISHED":
                        pass

            if should_stop_processing:
                pass

            if content or finish_reason:
                model_name = self.current_model or "deepseek-auto"
                openai_chunk = {
                    "id": "chatcmpl-custom",
                    "object": "chat.completion.chunk",
                    "created": int(time.time()),
                    "model": model_name,
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": content} if content else {},
                            "finish_reason": finish_reason
                        }
                    ]
                }
                await queue.put(f"data: {json.dumps(openai_chunk)}\n\n")
                
        except json.JSONDecodeError:
            pass
        except Exception as e:
            Logger.error(f"Error processing stream line: {e}")

    async def _process_chunk(self, chunk: bytes, queue: asyncio.Queue, *, final: bool = False):
        try:
            self._stream_text_buffer += self._stream_text_decoder.decode(chunk, final=final)

            while True:
                newline_idx = self._stream_text_buffer.find("\n")
                if newline_idx == -1:
                    break

                line = self._stream_text_buffer[:newline_idx].rstrip("\r")
                self._stream_text_buffer = self._stream_text_buffer[newline_idx + 1 :]
                await self._process_sse_line(line, queue)

            if final and self._stream_text_buffer.strip():
                line = self._stream_text_buffer.rstrip("\r")
                self._stream_text_buffer = ""
                await self._process_sse_line(line, queue)
        except Exception as e:
            Logger.error(f"Error processing chunk: {e}")

    async def set_deepthink_state(self, state: bool):
        """
        Toggles the DeepThink mode to the desired state.
        """
        # this toggle used to be a <button>, but is now often a <div role="button">.
        button = self.page.locator(".ds-toggle-button", has_text="DeepThink")
        if await button.count() == 0:
            button = self.page.locator("[role='button']", has_text="DeepThink")
        
        if await button.count() == 0:
            Logger.warning("DeepThink button not found.")
            return

        class_attr = await button.first.get_attribute("class") or ""
        is_selected = "ds-toggle-button--selected" in class_attr
        
        if is_selected != state:
            Logger.debug(f"Toggling DeepThink to {state}...")
            await self._safe_click(button.first, timeout_ms=3000)
        else:
            Logger.debug(f"DeepThink is already {state}.")

    async def set_search_state(self, state: bool):
        """
        Toggles the Search mode to the desired state.
        """
        # this toggle used to be a <button>, but is now often a <div role="button">.
        button = self.page.locator(".ds-toggle-button", has_text="Search")
        if await button.count() == 0:
            button = self.page.locator("[role='button']", has_text="Search")
        
        if await button.count() == 0:
            Logger.warning("Search button not found.")
            return

        class_attr = await button.first.get_attribute("class") or ""
        is_selected = "ds-toggle-button--selected" in class_attr
        
        if is_selected != state:
            Logger.debug(f"Toggling Search to {state}...")
            await self._safe_click(button.first, timeout_ms=3000)
        else:
            Logger.debug(f"Search is already {state}.")

    async def set_model_type_state(self, model_type: str) -> None:
        desired_type = (
            DEEPSEEK_MODEL_TYPE_EXPERT
            if str(model_type or "").strip().lower() == DEEPSEEK_MODEL_TYPE_EXPERT
            else DEEPSEEK_MODEL_TYPE_DEFAULT
        )
        option = self.page.locator(
            f"div._9f2341b._7ac2123[data-model-type='{desired_type}']"
        )
        try:
            await option.first.wait_for(state="visible", timeout=4000)
        except Exception:
            Logger.warning(f"DeepSeek model type option '{desired_type}' not found.")
            return

        selected_class = "_31a22b0"
        class_attr = await option.first.get_attribute("class") or ""
        if selected_class in class_attr:
            Logger.debug(f"DeepSeek model type is already '{desired_type}'.")
            return

        Logger.debug(f"Switching DeepSeek model type to '{desired_type}'...")
        await self._safe_click(option.first, timeout_ms=2000)

        try:
            await self.page.wait_for_function(
                """
                ([targetType, selectedClass]) => {
                    const option = document.querySelector(
                        `div._9f2341b._7ac2123[data-model-type="${targetType}"]`
                    );
                    return Boolean(option && option.classList.contains(selectedClass));
                }
                """,
                arg=[desired_type, selected_class],
                timeout=3000,
            )
        except Exception:
            Logger.debug(
                f"DeepSeek model type '{desired_type}' click completed, but selection confirmation timed out."
            )

    async def set_sidebar_status(self, open: bool):
        """
        Sets the sidebar status to open or closed.
        """
        # Sidebar visibility is controlled via hashed classes that DeepSeek changes frequently.
        # when hidden, the sidebar container gains "a02af2e6" (removed when visible).

        sidebar_wrapper_selector = "div.dc04ec1d"
        sidebar_hidden_class = "a02af2e6"
        close_button_selector = "div.ds-icon-button._7d1f5e2"
        open_button_selector = "div.e5bf614e >> div.ds-icon-button._4f3769f >> nth=0"

        async def _is_sidebar_hidden() -> Optional[bool]:
            wrapper = self.page.locator(sidebar_wrapper_selector)
            if await wrapper.count() > 0:
                class_attr = await wrapper.first.get_attribute("class") or ""
                return sidebar_hidden_class in class_attr

            # Fallback heuristics if wrapper selector changes.
            close_btn = self.page.locator(close_button_selector)
            if await close_btn.count() > 0 and await close_btn.first.is_visible():
                return False

            open_btn = self.page.locator(open_button_selector)
            if await open_btn.count() > 0 and await open_btn.first.is_visible():
                return True

            return None

        is_hidden = await _is_sidebar_hidden()

        if open:
            if is_hidden is False:
                Logger.debug("Sidebar is already open.")
                return

            Logger.debug("Opening sidebar...")
            open_btn = self.page.locator(open_button_selector)
            if await open_btn.count() == 0:
                Logger.warning("Open sidebar button not found.")
                return

            try:
                await open_btn.click(timeout=2000)
            except Exception as e:
                Logger.warning(f"Failed to click open sidebar button: {e}")
                return

        else:
            if is_hidden is True:
                Logger.debug("Sidebar is already closed.")
                return

            Logger.debug("Closing sidebar...")
            close_btn = self.page.locator(close_button_selector)
            if await close_btn.count() == 0:
                Logger.warning("Close sidebar button not found.")
                return

            try:
                await close_btn.click(timeout=2000)
            except Exception as e:
                Logger.warning(f"Failed to click close sidebar button: {e}")
                return

    async def _safe_click(self, locator: Any, timeout_ms: int = 4000) -> bool:
        """
        Clicks an element with a standard user click first.
        If that times out or fails (due to overlay, occlusion, or lag),
        performs a full-sequence JavaScript-based click (pointerdown, mousedown, mouseup, click)
        to guarantee event execution even in complex background-throttled React apps.
        """
        if locator is None:
            return False
        try:
            # Try to bring the page to front first to resolve any occlusions
            try:
                await self.page.bring_to_front()
            except Exception:
                pass
            # Standard click with a reasonable timeout
            await locator.click(timeout=timeout_ms)
            return True
        except Exception as click_err:
            Logger.debug(f"Standard click failed or timed out: {click_err}. Attempting JavaScript full-sequence click fallback...")
            try:
                # Full sequence JS event dispatching
                await locator.evaluate("""el => {
                    const rect = el.getBoundingClientRect();
                    const clientX = rect.left + rect.width / 2;
                    const clientY = rect.top + rect.height / 2;
                    
                    const eventInit = {
                        bubbles: true,
                        cancelable: true,
                        view: window,
                        clientX: clientX,
                        clientY: clientY,
                        button: 0,
                        buttons: 1
                    };
                    
                    el.dispatchEvent(new PointerEvent('pointerdown', eventInit));
                    el.dispatchEvent(new MouseEvent('mousedown', eventInit));
                    el.focus();
                    el.dispatchEvent(new PointerEvent('pointerup', eventInit));
                    el.dispatchEvent(new MouseEvent('mouseup', eventInit));
                    el.dispatchEvent(new MouseEvent('click', eventInit));
                }""")
                Logger.debug("JavaScript full-sequence click fallback succeeded.")
                return True
            except Exception as js_err:
                Logger.error(f"JavaScript click fallback also failed: {js_err}")
                return False

    async def click_new_chat(self, source: str = "auto"):
        """
        Clicks the New Chat button.
        """
        # DeepSeek changes their UI classes often; still relying on hashes because the structure is messed up.
        # Sidebar open: "New chat" is a text button.
        # Sidebar closed: quick actions show 2 icon buttons.
        # Note: quick actions are removed from DOM when sidebar is open. The sidebar is NOT removed when closed, it just gets a new class.

        sidebar_wrapper_selector = "div.dc04ec1d"
        sidebar_hidden_class = "a02af2e6"
        quick_action_container_selector = "div.e5bf614e"
        quick_action_button_class = "_4f3769f"
        sidebar_new_chat_selector = "div._5a8ac7a.a084f19e"

        quick_new_chat_selector = (
            f"{quick_action_container_selector} >> div.ds-icon-button.{quick_action_button_class} >> nth=1"
        )

        async def _is_sidebar_hidden() -> Optional[bool]:
            wrapper = self.page.locator(sidebar_wrapper_selector)
            if await wrapper.count() > 0:
                class_attr = await wrapper.first.get_attribute("class") or ""
                return sidebar_hidden_class in class_attr

            # Fallback heuristics if wrapper selector changes.
            close_btn = self.page.locator("div.ds-icon-button._7d1f5e2")
            if await close_btn.count() > 0 and await close_btn.first.is_visible():
                return False

            quick_actions = self.page.locator(quick_action_container_selector)
            if await quick_actions.count() > 0 and await quick_actions.first.is_visible():
                return True

            return None

        async def _click_sidebar_new_chat() -> bool:
            btn = self.page.locator(sidebar_new_chat_selector)
            if await btn.count() > 0 and await btn.first.is_visible():
                is_disabled = (await btn.first.get_attribute("aria-disabled")) == "true"
                if not is_disabled:
                    Logger.debug("Clicking New Chat (Sidebar)...")
                    if await self._safe_click(btn.first):
                        return True

            # Fallback: locate by visible text
            btn = self.page.locator("div[tabindex='0']", has_text="New chat")
            if await btn.count() > 0 and await btn.first.is_visible():
                Logger.debug("Clicking New Chat (Sidebar text)...")
                if await self._safe_click(btn.first):
                    return True

            return False

        async def _click_quick_new_chat() -> bool:
            btn = self.page.locator(quick_new_chat_selector)
            if await btn.count() > 0 and await btn.first.is_visible():
                is_disabled = (await btn.first.get_attribute("aria-disabled")) == "true"
                if not is_disabled:
                    Logger.debug("Clicking New Chat (Quick action)...")
                    if await self._safe_click(btn.first):
                        return True
            return False

        try:
            if source == "sidebar":
                if not await _click_sidebar_new_chat():
                    Logger.warning("New Chat (Sidebar) button not found.")
                return

            if source == "simple":
                if not await _click_quick_new_chat():
                    Logger.warning("New Chat (Quick action) button not found.")
                return

            if source != "auto":
                Logger.warning(f"Unknown source: {source}")
                return

            Logger.debug("Attempting to click New Chat (Auto)...")
            is_hidden = await _is_sidebar_hidden()

            # If sidebar is open, quick actions are removed; prefer the sidebar button.
            if is_hidden is False:
                if await _click_sidebar_new_chat():
                    return
                # If our state detection is wrong or UI changed, try quick action as a fallback.
                if await _click_quick_new_chat():
                    return
                Logger.warning("Sidebar appears open, but New Chat button was not found.")
                return

            # If sidebar is hidden, quick actions should exist; prefer quick action.
            if is_hidden is True:
                if await _click_quick_new_chat():
                    return
                # Fallback: open sidebar and try the sidebar button.
                await self.set_sidebar_status(open=True)
                if await _click_sidebar_new_chat():
                    return
                Logger.warning("Sidebar appears hidden, but New Chat button was not found.")
                return

            # Unknown state: try both, then try opening sidebar as a last resort.
            if await _click_quick_new_chat():
                return
            if await _click_sidebar_new_chat():
                return

            await self.set_sidebar_status(open=True)
            if await _click_sidebar_new_chat():
                return

            Logger.warning("Could not find New Chat button in either mode.")
        except Exception as e:
            Logger.error(f"Error clicking New Chat: {e}")

    async def enter_message(self, message: str):
        """
        Public wrapper for entering a message.
        """
        await self._enter_message(message)

    async def send_message(self, timeout: int = None):
        """
        Public wrapper for sending a message.
        """
        await self._send_message(timeout=timeout)

    async def _get_chat_input(self):
        """
        Locates the primary chat input element (textarea or contenteditable div) on the page.
        Prioritizes visible elements and exact placeholders to avoid hidden elements.
        """
        # Try textarea with placeholder first
        textarea_placeholder = self.page.locator("textarea[placeholder='Message DeepSeek']")
        if await textarea_placeholder.count() > 0:
            for i in range(await textarea_placeholder.count()):
                ta = textarea_placeholder.nth(i)
                if await ta.is_visible():
                    return ta
            return textarea_placeholder.last

        # Try plain visible textarea next
        plain_textarea = self.page.locator("textarea")
        if await plain_textarea.count() > 0:
            visible_tas = []
            for i in range(await plain_textarea.count()):
                ta = plain_textarea.nth(i)
                if await ta.is_visible():
                    visible_tas.append(ta)
            if visible_tas:
                return visible_tas[-1]  # The main chat input is generally the last visible textarea
            return plain_textarea.last

        # Try contenteditable div with placeholder next
        ce_placeholder = self.page.locator("div[contenteditable='true'][placeholder='Message DeepSeek']")
        if await ce_placeholder.count() > 0:
            for i in range(await ce_placeholder.count()):
                ce = ce_placeholder.nth(i)
                if await ce.is_visible():
                    return ce
            return ce_placeholder.last

        # Try any visible contenteditable div next
        ce_plain = self.page.locator("div[contenteditable='true']")
        if await ce_plain.count() > 0:
            visible_ces = []
            for i in range(await ce_plain.count()):
                ce = ce_plain.nth(i)
                if await ce.is_visible():
                    visible_ces.append(ce)
            if visible_ces:
                return visible_ces[-1]
            return ce_plain.last

        return None

    async def _fast_inject_text(self, target_input: Any, text: str):
        """
        Injects a massive prompt directly into the input element via fast JS manipulation,
        disabling spellcheck/autocorrect to eliminate rendering freezes and lag in Chromium.
        """
        try:
            # Disable spellcheck and autocompletion overhead
            await target_input.evaluate("""el => {
                el.setAttribute('spellcheck', 'false');
                el.setAttribute('autocomplete', 'off');
                el.setAttribute('autocorrect', 'off');
                el.setAttribute('autocapitalize', 'off');
            }""")
            
            tag_name = await target_input.evaluate("el => el.tagName.toLowerCase()")
            if tag_name == "textarea":
                # React-compliant direct value injection bypassing setter overrides
                await target_input.evaluate("""(el, val) => {
                    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value").set;
                    nativeSetter.call(el, val);
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                }""", text)
            else:
                # Contenteditable direct injection
                await target_input.evaluate("""(el, val) => {
                    el.innerText = val;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                }""", text)
            Logger.debug("Fast prompt injection completed successfully.")
        except Exception as e:
            Logger.warning(f"Fast injection failed: {e}. Falling back to standard fill.")
            await target_input.fill(text)

    async def _locate_send_button(self):
        """Find the active Send button in the composer area."""
        # Strategy 1: Find relative to the chat input container (highly robust)
        target_input = await self._get_chat_input()
        if target_input is not None:
            # Traverse up 1 to 4 levels of ancestors to find the composer container
            for level in range(1, 5):
                xpath_up = "xpath=" + "/..".join([""] * (level + 1))
                ancestor = target_input.locator(xpath_up)
                if await ancestor.count() == 0:
                    continue
                # Look for role='button' or button tag in this ancestor
                for sel in ["div[role='button']", "button"]:
                    candidates = ancestor.locator(sel)
                    count = await candidates.count()
                    # The send button is typically the last button inside the composer
                    for i in range(count - 1, -1, -1):
                        btn = candidates.nth(i)
                        if await btn.is_visible():
                            aria_label = await btn.get_attribute("aria-label") or ""
                            if any(x in aria_label.lower() for x in ["send", "发送", "message"]) or not aria_label:
                                # Double check we're not clicking sidebar or formatting bar
                                html_id = await btn.get_attribute("id") or ""
                                html_class = await btn.get_attribute("class") or ""
                                if "input" not in html_id.lower() and "sidebar" not in html_class.lower():
                                    return btn

        # Strategy 2: Global selectors (supporting multi-language placeholders)
        for sel in [
            "div[role='button'][aria-label*='Send']",
            "div[role='button'][aria-label*='发送']",
            "button[aria-label*='Send']",
            "button[aria-label*='发送']",
            "div[role='button'][aria-label*='send']",
            "div.ds-icon-button._52c986b",
        ]:
            loc = self.page.locator(sel)
            if await loc.count() > 0 and await loc.first.is_visible():
                return loc.first

        # Strategy 3: fallback to the last visible button on the page that is likely in the composer
        buttons = self.page.locator("div[role='button']")
        for i in range(await buttons.count() - 1, -1, -1):
            btn = buttons.nth(i)
            if await btn.is_visible():
                aria_label = await btn.get_attribute("aria-label") or ""
                if any(x in aria_label.lower() for x in ["send", "发送", "message"]) or not aria_label:
                    return btn

        # Strategy 4: last icon button in the page
        return self.page.locator("div[role='button']").last

    async def _enter_message(self, message: str):
        """
        Enters the message into the chat input.
        Handles both <textarea> and <div contenteditable> inputs (DeepSeek has used both).
        """
        target_input = await self._get_chat_input()
        if target_input is not None:
            tag_name = await target_input.evaluate("el => el.tagName.toLowerCase()")
            Logger.debug(f"Entering message via {tag_name}: {message[:50]}..." if len(message) > 50 else f"Entering message via {tag_name}: {message}")
            await self._fast_inject_text(target_input, message)
            return

        Logger.warning("Message input not found (tried textarea and contenteditable).")

    async def _send_message(self, timeout: int = None):
        """
        Sends the message via multiple strategies in priority order:
          1. Click the Send/composer button directly (most reliable)
          2. Enter-key polling on the textarea (fallback)
          3. Keyboard combos (Meta+Enter, Control+Enter)
        """
        async def _input_is_empty(locator) -> bool:
            """Returns True if the input element appears cleared (message sent)."""
            try:
                # input_value() works for <textarea> and <input>
                val = await locator.input_value()
                if val.strip():
                    return False
                # Also check innerText for contenteditable divs
                inner = await locator.evaluate("el => (el.innerText || '').trim()")
                return not inner
            except Exception:
                # If we can't read the value, assume it might be empty (don't block forever)
                return True

        try:
            # Find the primary input element
            target_input = await self._get_chat_input()

            # ── Strategy 1: click the Send button directly ─────────────────
            # This is the most reliable mechanism and does not depend on React
            # handling Enter key events correctly. Try it first.
            send_btn = await self._locate_send_button()
            if send_btn is not None and await send_btn.count() > 0:
                try:
                    is_disabled = (await send_btn.get_attribute("aria-disabled")) == "true"
                    if not is_disabled:
                        Logger.debug("Sending via Send button click (primary)...")
                        await self._safe_click(send_btn, timeout_ms=3000)
                        await asyncio.sleep(0.3)
                        # Verify the input cleared (i.e. the click actually submitted)
                        if target_input is not None and await _input_is_empty(target_input):
                            Logger.debug("Send button click confirmed (input cleared).")
                            return
                        Logger.debug("Send button clicked but input not cleared — trying Enter fallback.")
                except Exception as _btn_err:
                    Logger.debug(f"Send button click failed: {_btn_err}")

            # ── Strategy 2: Enter-key polling ──────────────────────────────
            if target_input is not None:
                try:
                    await target_input.click()
                except Exception:
                    pass

                for attempt in range(10):
                    try:
                        await target_input.press("Enter")
                    except Exception:
                        break
                    await asyncio.sleep(0.15)
                    if await _input_is_empty(target_input):
                        Logger.debug(f"Message sent via Enter key (attempt {attempt + 1}).")
                        return

                # ── Strategy 3: keyboard combos ────────────────────────────
                Logger.warning("Enter polling exhausted. Trying keyboard combos...")
                for combo in ("Meta+Enter", "Control+Enter"):
                    try:
                        await target_input.press(combo)
                    except Exception:
                        continue
                    await asyncio.sleep(0.15)
                    if await _input_is_empty(target_input):
                        Logger.debug(f"Message sent via {combo}.")
                        return

            Logger.warning("All send strategies exhausted — message may not have been submitted.")

        except Exception as e:
            Logger.error(f"Failed to send message: {e}")

    async def _click_new_chat(self):
        """
        Clicks the New Chat button.
        """
        await self.click_new_chat(source="auto")

    async def _click_regenerate(self) -> bool:
        """
        Clicks the regenerate button.
        Returns True if successful, False otherwise.
        """
        # DeepSeek changes their UI classes often; hence we avoid relying on hashed class names.
        # In the current UI, regenerate is the 2nd "control" icon-button (nth=1) in the control bar
        # that appears right after the last assistant message.
        try:
            assistant_messages = self.page.locator("div.ds-message:has(.ds-markdown)")
            assistant_count = await assistant_messages.count()

            candidate_containers = []

            if assistant_count > 0:
                last_assistant = assistant_messages.nth(assistant_count - 1)
                # The control bar is typically the first ds-flex sibling after the message that contains icon buttons.
                candidate_containers.append(
                    last_assistant.locator(
                        "xpath=following-sibling::*[self::div[contains(@class,'ds-flex')] and .//div[contains(@class,'ds-icon-button')]][1]"
                    )
                )

            # Fallback: scan for the last visible ds-flex that has at least 2 icon buttons (excluding the input area).
            candidate_containers.append(self.page.locator("div.ds-flex:has(.ds-icon-button)"))

            for container in candidate_containers:
                container_count = await container.count()
                for i in range(container_count - 1, -1, -1):
                    bar = container.nth(i)
                    # Skip the composer/input area.
                    if await bar.locator("textarea").count() > 0:
                        continue

                    buttons = bar.locator(".ds-icon-button")
                    if await buttons.count() < 2:
                        continue

                    regen_button = buttons.nth(1)
                    if not await regen_button.is_visible():
                        continue

                    is_disabled = (await regen_button.get_attribute("aria-disabled")) == "true"
                    if is_disabled:
                        Logger.warning("Regenerate button is disabled (likely due to censorship).")
                        return False

                    Logger.debug("Clicking regenerate button...")
                    if await self._safe_click(regen_button, timeout_ms=3000):
                        return True
                    return False

            Logger.warning("Regenerate button not found.")
            return False
        except Exception as e:
            Logger.error(f"Error clicking regenerate button: {e}")
            return False

    async def upload_file(self, file_spec: Any) -> None:
        """
        Public wrapper for uploading a file.
        """
        await self._upload_file(file_spec)

    async def _upload_file(self, file_spec: Any):
        """
        Uploads a file to the chat.

        file_spec can be a path (str/Path) or a file payload dict supported by Playwright
        (e.g. {"name": "...", "mimeType": "...", "buffer": b"..."}).
        """
        try:
            if isinstance(file_spec, dict):
                name = file_spec.get("name", "<payload>")
                buffer = file_spec.get("buffer")
                size = len(buffer) if isinstance(buffer, (bytes, bytearray)) else None
                size_info = f" ({size} bytes)" if size is not None else ""
                Logger.debug(f"Uploading file payload: {name}{size_info}")
            else:
                Logger.debug(f"Uploading file: {file_spec}")
        except Exception:
            Logger.debug("Uploading file (details unavailable).")
        
        # The file input is hidden or styled, but we can target it by type="file"
        file_input = self.page.locator("input[type='file']")
        
        if await file_input.count() > 0:
            await file_input.set_input_files(file_spec)
            Logger.debug("File set to input.")
            
            # Wait a bit for the upload to be processed by the UI
            # You might need to wait for a specific indicator that the file is ready
            await asyncio.sleep(0.2) 
        else:
            Logger.warning("File input not found.")
