from __future__ import annotations

import asyncio
import json
import secrets
import string
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Callable, Iterable, List, Optional, Union

from patchright.async_api import Browser, BrowserContext, Page, async_playwright

from drivers.providers import DriverProvider, get_playwright_profile_dir
from ece.manager import EceManager
from ece.models import CredentialPair
from utils.browser_manager import install_chromium_browser, probe_browser_executable_path
from utils.diagnostics import capture_prompt_snapshot
from utils.logger import Logger


class PlaywrightSubprocessProxy:
    def __init__(self, parent_driver, object_type: str):
        self._parent = parent_driver
        self._object_type = object_type
        self._is_closed = False
        self._is_connected = True

    @property
    def pages(self):
        if self._object_type == "context":
            return [self._parent.page]
        return []

    def is_closed(self) -> bool:
        return self._is_closed

    def is_connected(self) -> bool:
        return self._is_connected

    async def close(self):
        self._is_closed = True
        self._is_connected = False
        return await self._parent._execute_worker_action(
            action="call_method",
            args={
                "object": self._object_type,
                "method": "close",
                "args": [],
                "kwargs": {}
            }
        )

    def locator(self, selector: str, **kwargs):
        return LocatorProxy(self._parent, selector)

    def __getattr__(self, name):
        async def _proxy_method(*args, **kwargs):
            return await self._parent._execute_worker_action(
                action="call_method",
                args={
                    "object": self._object_type,
                    "method": name,
                    "args": args,
                    "kwargs": kwargs
                }
            )
        return _proxy_method

class LocatorProxy:
    def __init__(self, parent_driver, selector: str, nth: int = None, last: bool = False):
        self._parent = parent_driver
        self._selector = selector
        self._nth = nth
        self._last = last

    def nth(self, idx: int):
        return LocatorProxy(self._parent, self._selector, nth=idx, last=self._last)

    @property
    def last(self):
        return LocatorProxy(self._parent, self._selector, nth=self._nth, last=True)

    @property
    def first(self):
        return LocatorProxy(self._parent, self._selector, nth=0, last=self._last)

    def __getattr__(self, name):
        async def _locator_method(*args, **kwargs):
            return await self._parent._execute_worker_action(
                action="locator_action",
                args={
                    "selector": self._selector,
                    "nth": self._nth,
                    "last": self._last,
                    "method": name,
                    "args": args,
                    "kwargs": kwargs
                }
            )
        return _locator_method

class BaseDriver(ABC):
    _browser_install_verified: bool = False
    _browser_install_lock: asyncio.Lock | None = None
    _browser_executable_path: str | None = None
    _BROWSER_LOCALE_MAP: dict[str, str] = {
        "English (en-US)": "en-US",
    }
    _BROWSER_TIMEZONE_MAP: dict[str, str] = {
        "New York (America/New_York)": "America/New_York",
    }

    def __init__(self, config_manager: Any, provider: DriverProvider):
        self.config_manager = config_manager
        self.provider = provider

        self.playwright = None
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None

        self.is_running = False
        self.on_crash_callback = None
        self.monitoring_active = False
        self.generation_active = False
        self._monitor_task: Optional[asyncio.Task] = None
        self.notify_user_callback: Optional[Callable[[str, str, str], None]] = None
        self.request_user_text_callback: Optional[Callable[..., Any]] = None

        # Abort handling (provider-specific use; common surface)
        self.current_abort_event: asyncio.Event | None = None
        self.abort_requested = False
        self._send_control_signature: str | None = None

        # Subprocess Isolation parameters (Phase 3)
        self._subprocess_mode = False
        self._worker_process = None
        self._worker_reader_task = None
        self._worker_req_id = 0
        self._worker_pending_futures = {}

        # Optional provider UI language detection (providers may opt in)
        self.last_document_lang: Optional[str] = None

        # Account selection state (set during start(), used by login() and re-auth rotation)
        self._ece_manager: EceManager | None = None
        self._ece_active_pair: CredentialPair | None = None
        self._ece_active_pair_is_pinned: bool = False
        self._ece_active_profile_slot: int = 0
        self._ece_pending_pair: CredentialPair | None = None
        self._ece_pending_profile_slot: int | None = None
        self._ece_disable_profile_slot_rotation: bool = False
        self._ece_die_on_failed_rotation: bool = False
        self._ece_rotation_exclude_emails_callback: Optional[Callable[[], Iterable[str]]] = None

    def _ece_select_least_used(self) -> bool:
        try:
            return bool(self.config_manager.get_setting("providers_credentials", "select_least_used"))
        except Exception:
            return False

    def _ece_reauth_on_no_content(self) -> bool:
        try:
            return bool(self.config_manager.get_setting("providers_credentials", "reload_on_failure"))
        except Exception:
            return False

    def configure_parallel_ece_identity(
        self,
        *,
        pair: CredentialPair,
        slot: int = 0,
        disable_profile_slot_rotation: bool = False,
        die_on_failed_rotation: bool = False,
        rotation_exclude_emails_callback: Optional[Callable[[], Iterable[str]]] = None,
    ) -> None:
        """
        Preselect the account/profile this driver should use on its next start.

        Full Parallelization creates several driver instances for the same provider.
        Each instance gets a specific saved account so browser profile directories
        do not collide and retry rotation can avoid accounts already used by siblings.
        """
        self._ece_pending_pair = pair
        self._ece_pending_profile_slot = max(0, int(slot or 0))
        self._ece_disable_profile_slot_rotation = bool(disable_profile_slot_rotation)
        self._ece_die_on_failed_rotation = bool(die_on_failed_rotation)
        self._ece_rotation_exclude_emails_callback = rotation_exclude_emails_callback

    async def _get_context_cookie_dict(self) -> dict[str, str]:
        """Return the current browser-context cookies as a simple name/value mapping."""
        context = getattr(self, "context", None)
        if context is None:
            return {}

        try:
            cookies = await context.cookies()
        except Exception:
            return {}

        cookie_dict: dict[str, str] = {}
        for cookie in cookies or []:
            try:
                name = str(cookie.get("name") or "").strip()
                value = str(cookie.get("value") or "")
            except Exception:
                continue
            if name:
                cookie_dict[name] = value
        return cookie_dict

    async def _run_browser_request(
        self,
        *,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        body: Any = None,
        use_xhr: bool = False,
        referrer: str | None = None,
        timeout_ms: int = 15000,
    ) -> dict[str, Any]:
        """Run a same-session browser request from the active page.

        This is handy for provider follow-up actions like chat cleanup, where the
        provider expects the currently authenticated browser session and cookies.
        """
        if self.page is None:
            return {"ok": False, "status": 0, "error": "Browser page is not available."}

        payload = {
            "method": str(method or "GET").strip().upper() or "GET",
            "url": str(url or "").strip(),
            "headers": dict(headers or {}),
            "body": body,
            "has_body": body is not None,
            "use_xhr": bool(use_xhr),
            "referrer": str(referrer or "").strip() or None,
            "timeout_ms": max(int(timeout_ms or 0), 1000),
        }
        return await self.page.evaluate(
            """async (args) => {
                const normalizeText = async (resp) => {
                    try {
                        return await resp.text();
                    } catch (e) {
                        return "";
                    }
                };

                const buildBodyText = () => {
                    if (!args.has_body) {
                        return undefined;
                    }
                    return (typeof args.body === "string") ? args.body : JSON.stringify(args.body);
                };

                const ensureContentType = (headers) => {
                    if (!args.has_body) {
                        return headers;
                    }
                    const hasContentType = Object.keys(headers).some(
                        (key) => String(key || "").toLowerCase() === "content-type"
                    );
                    if (!hasContentType) {
                        headers["content-type"] = "application/json";
                    }
                    return headers;
                };

                if (!args.url) {
                    return { ok: false, status: 0, error: "Missing URL." };
                }

                const requestHeaders = ensureContentType({ ...(args.headers || {}) });
                const bodyText = buildBodyText();

                if (args.use_xhr) {
                    return await new Promise((resolve) => {
                        try {
                            const xhr = new XMLHttpRequest();
                            xhr.open(args.method || "GET", args.url, true);
                            xhr.withCredentials = true;
                            xhr.timeout = args.timeout_ms || 15000;

                            Object.entries(requestHeaders).forEach(([key, value]) => {
                                if (value === undefined || value === null || value === "") {
                                    return;
                                }
                                xhr.setRequestHeader(key, String(value));
                            });

                            xhr.onreadystatechange = () => {
                                if (xhr.readyState !== XMLHttpRequest.DONE) {
                                    return;
                                }
                                resolve({
                                    ok: xhr.status >= 200 && xhr.status < 300,
                                    status: xhr.status || 0,
                                    text: xhr.responseText || "",
                                });
                            };
                            xhr.onerror = () => resolve({
                                ok: false,
                                status: xhr.status || 0,
                                text: xhr.responseText || "",
                                error: "XMLHttpRequest failed.",
                            });
                            xhr.ontimeout = () => resolve({
                                ok: false,
                                status: xhr.status || 0,
                                text: xhr.responseText || "",
                                error: "XMLHttpRequest timed out.",
                            });
                            xhr.send(bodyText ?? null);
                        } catch (error) {
                            resolve({ ok: false, status: 0, error: String(error) });
                        }
                    });
                }

                try {
                    const response = await fetch(args.url, {
                        method: args.method || "GET",
                        credentials: "include",
                        headers: requestHeaders,
                        referrer: args.referrer || undefined,
                        body: bodyText,
                    });
                    return {
                        ok: !!response.ok,
                        status: response.status || 0,
                        text: await normalizeText(response),
                    };
                } catch (error) {
                    return { ok: false, status: 0, error: String(error) };
                }
            }""",
            payload,
        )

    def _ece_requires_auto_login(self) -> bool:
        """
        Whether this provider requires Auto Login to enable account/profile selection.

        Default is True for providers where credentials are actively used in login flow.
        Providers with manual-only auth flows can override this to False.
        """
        return True

    def ece_reauth_enabled(self) -> bool:
        if not self._ece_reauth_on_no_content():
            return False

        if not self._ece_requires_auto_login():
            return True

        try:
            return bool(self.config_manager.get_setting("providers_credentials", "auto_login"))
        except Exception:
            return False

    def _get_ece_manager(self) -> EceManager:
        mgr = getattr(self, "_ece_manager", None)
        if mgr:
            return mgr
        config_dir = getattr(self.config_manager, "config_dir", None) or "config_data"
        mgr = EceManager(config_dir)
        self._ece_manager = mgr
        return mgr

    def _ece_is_pair_pinned(self, pair: CredentialPair | None) -> bool:
        email = str(getattr(pair, "email", "") or "").strip()
        if not email:
            return False

        try:
            return self._get_ece_manager().is_email_pinned(self.provider, email)
        except Exception:
            return False

    def _log_selected_startup_profile(self) -> None:
        pair = self.ece_active_pair()
        profile_label = str(getattr(pair, "email", "") or "").strip() or "manual"
        slot = int(getattr(self, "_ece_active_profile_slot", 0))
        if slot > 0:
            profile_label = f"{profile_label} (slot {slot})"
        if getattr(self, "_ece_active_pair_is_pinned", False):
            profile_label = f"{profile_label} [PINNED]"
        Logger.info(f"{self.provider_label}: startup profile -> {profile_label}")

    def _ece_prepare_for_start(self) -> None:
        """
        Prepare account selection state before launching the browser.

        This is called from start() so we can pick a profile directory (accounts use their own
        profile base dir under playwright_profiles/accounts).
        """
        auto_login = False
        try:
            auto_login = bool(self.config_manager.get_setting("providers_credentials", "auto_login"))
        except Exception:
            auto_login = False

        pending_pair = getattr(self, "_ece_pending_pair", None)
        pending_slot = getattr(self, "_ece_pending_profile_slot", None)
        if pending_pair is not None:
            self._ece_active_pair = pending_pair
            self._ece_active_pair_is_pinned = self._ece_is_pair_pinned(pending_pair)
            self._ece_active_profile_slot = int(pending_slot or 0)
            self._ece_pending_pair = None
            self._ece_pending_profile_slot = None
            return

        # Providers can require Auto Login for account selection. Some providers may still support manual-only auth
        # flows, so we allow bypassing this requirement for them when needed
        if self._ece_requires_auto_login() and (not auto_login):
            self._ece_active_pair = None
            self._ece_active_pair_is_pinned = False
            self._ece_active_profile_slot = 0
            return

        try:
            pair = self._get_ece_manager().select_pair(
                self.provider,
                least_used=self._ece_select_least_used(),
                prefer_pinned=True,
            )
        except Exception as exc:
            Logger.warning(f"Account selection: failed to select account: {exc}")
            pair = None

        self._ece_active_pair = pair
        self._ece_active_pair_is_pinned = self._ece_is_pair_pinned(pair)
        self._ece_active_profile_slot = 0

    def ece_active_pair(self) -> CredentialPair | None:
        return getattr(self, "_ece_active_pair", None)

    def _get_multi_slot_cache_account_key(self) -> str:
        """
        Return a stable account bucket for provider-scoped multi-slot cache entries.

        Prefer the selected Credential Manager email when available. When the active
        account is unknown (for example manual-login flows), fall back to the active
        browser profile path so different provider profiles do not share chat IDs.
        """
        pair = self.ece_active_pair()
        email = str(getattr(pair, "email", "") or "").strip().lower()
        if email:
            return f"email:{email}"

        try:
            profile_dir = Path(self._get_persistent_profile_dir()).resolve()
            profile_text = profile_dir.as_posix().strip()
            if profile_text:
                return f"profile:{profile_text}"
        except Exception:
            pass

        return "profile:default"

    def _read_cached_prompt(self, cache_manager: Any, cache_key: str) -> str | None:
        """Read the last cached prompt used for duplicate-prompt heuristics."""
        if cache_manager is None:
            return None

        try:
            cached_prompt = cache_manager.read_cache(cache_key)
        except Exception:
            return None

        if cached_prompt is None:
            return None

        return str(cached_prompt)

    def _write_cached_prompt(self, cache_manager: Any, cache_key: str, prompt: str) -> None:
        """Persist the latest prompt text for provider-side duplicate checks."""
        if cache_manager is None:
            return

        try:
            cache_manager.write_cache(cache_key, str(prompt))
        except Exception:
            return

    def _cached_prompt_matches(self, cache_manager: Any, cache_key: str, prompt: str) -> bool:
        """Return True when the provided prompt matches the last cached prompt."""
        return self._read_cached_prompt(cache_manager, cache_key) == str(prompt)

    def _read_account_scoped_prompt_cache(self, cache_manager: Any, cache_key: str) -> dict[str, str]:
        """Load a simple account/profile -> prompt cache payload."""
        if cache_manager is None:
            return {}

        try:
            raw_payload = cache_manager.read_cache(cache_key)
        except Exception:
            return {}

        if raw_payload is None:
            return {}

        try:
            parsed = json.loads(raw_payload)
        except Exception:
            return {}

        if not isinstance(parsed, dict):
            return {}

        raw_accounts = parsed.get("accounts")
        if not isinstance(raw_accounts, dict):
            return {}

        normalized: dict[str, str] = {}
        for raw_account_key, raw_prompt in raw_accounts.items():
            account_key = str(raw_account_key or "").strip()
            if not account_key or not isinstance(raw_prompt, str):
                continue
            normalized[account_key] = raw_prompt

        return normalized

    def _read_account_scoped_cached_prompt(
        self,
        cache_manager: Any,
        cache_key: str,
        *,
        account_key: str | None = None,
    ) -> str | None:
        """Read the cached prompt for the active account/profile bucket."""
        normalized_account_key = str(account_key or self._get_multi_slot_cache_account_key() or "").strip()
        if not normalized_account_key:
            return None

        return self._read_account_scoped_prompt_cache(cache_manager, cache_key).get(normalized_account_key)

    def _write_account_scoped_cached_prompt(
        self,
        cache_manager: Any,
        cache_key: str,
        prompt: str,
        *,
        account_key: str | None = None,
    ) -> None:
        """Persist the latest prompt for the active account/profile bucket."""
        if cache_manager is None:
            return

        normalized_account_key = str(account_key or self._get_multi_slot_cache_account_key() or "").strip()
        if not normalized_account_key:
            return

        payload = {
            "version": 1,
            "accounts": self._read_account_scoped_prompt_cache(cache_manager, cache_key),
        }
        payload["accounts"][normalized_account_key] = str(prompt)

        try:
            cache_manager.write_cache(
                cache_key,
                json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True),
            )
        except Exception:
            return

    def _account_scoped_cached_prompt_matches(
        self,
        cache_manager: Any,
        cache_key: str,
        prompt: str,
        *,
        account_key: str | None = None,
    ) -> bool:
        """Return True when the provided prompt matches the active account/profile cache."""
        return self._read_account_scoped_cached_prompt(
            cache_manager,
            cache_key,
            account_key=account_key,
        ) == str(prompt)

    def _capture_diagnostics_prompt_snapshot(
        self,
        prompt: str,
        *,
        system_prompt_text: str = "",
        extra_prompt_texts: dict[str, str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Persist the latest provider-ready prompt for bug-report bundles."""
        try:
            capture_prompt_snapshot(
                self.config_manager,
                self.provider,
                str(prompt or ""),
                system_prompt_text=str(system_prompt_text or ""),
                extra_prompt_texts=extra_prompt_texts,
                metadata=metadata,
            )
        except Exception:
            return

    @staticmethod
    def _generate_repetition_buster_text(length: int = 128) -> str:
        """Generate a plain-ASCII cache-buster string for repetition-buster flows."""
        try:
            size = max(int(length), 1)
        except Exception:
            size = 128

        alphabet = string.ascii_letters + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(size))

    def ece_mark_used(self, email: str) -> None:
        if not email:
            return
        try:
            self._get_ece_manager().mark_used(self.provider, email)
        except Exception:
            return

    def _mark_active_ece_pair_used(self) -> None:
        """Mark the currently active account as used (timestamp update)."""
        pair = self.ece_active_pair()
        email = getattr(pair, "email", None) if pair else None
        if isinstance(email, str) and email.strip():
            self.ece_mark_used(email)

    def ece_rotate_identity(self, reason: str) -> bool:
        """
        Rotate to a different identity (account and/or profile slot) for this provider.

        Returns True if a different identity was selected and queued for next start.
        """
        auto_login = False
        try:
            auto_login = bool(self.config_manager.get_setting("providers_credentials", "auto_login"))
        except Exception:
            auto_login = False

        if self._ece_requires_auto_login() and (not auto_login):
            return False

        current = getattr(self, "_ece_active_pair", None)
        current_email = current.email if current else None
        excluded_emails: set[str] = set()
        if current_email:
            excluded_emails.add(str(current_email))

        exclude_callback = getattr(self, "_ece_rotation_exclude_emails_callback", None)
        if callable(exclude_callback):
            try:
                excluded_emails.update(str(email or "") for email in (exclude_callback() or []))
            except Exception:
                pass

        next_pair = None
        try:
            next_pair = self._get_ece_manager().select_pair(
                self.provider,
                least_used=self._ece_select_least_used(),
                exclude_emails=excluded_emails,
            )
        except Exception:
            next_pair = None

        # Prefer switching accounts when possible
        if next_pair is not None:
            self._ece_pending_pair = next_pair
            self._ece_pending_profile_slot = 0
            Logger.warning(f"Account rotation: switching accounts due to: {reason}")
            return True

        if getattr(self, "_ece_disable_profile_slot_rotation", False):
            Logger.warning(
                "Account rotation: no spare account available; this instance will stay offline "
                "until the next service restart."
            )
            return False

        # Fallback: same account, new profile slot
        if current_email:
            try:
                new_slot = self._get_ece_manager().rotate_profile_slot(
                    self.provider,
                    current_email,
                    getattr(self, "_ece_active_profile_slot", 0),
                )
            except Exception:
                new_slot = int(getattr(self, "_ece_active_profile_slot", 0)) + 1

            self._ece_pending_pair = current
            self._ece_pending_profile_slot = int(new_slot)
            Logger.warning(f"Account rotation: switching profile slot due to: {reason}")
            return True

        return False

    async def ece_restart_with_rotation(
        self,
        reason: str,
        status_callback: Optional[Callable[[str], None]] = None,
        *,
        die_on_no_rotation: bool = False,
    ) -> bool:
        """
        Rotate identity (account/profile) and restart the driver to re-auth.

        Returns True only when rotation succeeded and the driver restarted successfully.
        """
        prepare_loadouts = getattr(self.config_manager, "prepare_runtime_loadouts", None)
        if callable(prepare_loadouts):
            try:
                prepare_loadouts(required_providers=[self.provider])
            except Exception as exc:
                Logger.error(f"Account rotation: loadouts validation failed: {exc}")
                return False

        if not self.ece_rotate_identity(reason):
            if die_on_no_rotation:
                try:
                    await self.close()
                except Exception as e:
                    Logger.warning(f"Account rotation: driver close failed while disabling instance: {e}")
            return False

        Logger.warning("Account rotation: restarting driver to re-auth with a different profile...")
        try:
            await self.close()
        except Exception as e:
            Logger.warning(f"Account rotation: driver close failed during restart: {e}")

        try:
            await self.start(status_callback=status_callback)
            return True
        except Exception as e:
            Logger.error(f"Account rotation: driver restart failed: {e}")
            return False

    def notify_user(self, title: str, message: str, level: str = "info") -> None:
        cb = getattr(self, "notify_user_callback", None)
        if not cb:
            return

        try:
            cb(str(title or ""), str(message or ""), str(level or "info"))
        except Exception:
            return

    async def request_user_text(
        self,
        title: str,
        message: str,
        *,
        label: str = "Input",
        placeholder: str = "",
        max_length: int = 0,
        min_length: int = 0,
        digits_only: bool = False,
        level: str = "info",
        force_notify: bool = False,
    ) -> str | None:
        cb = getattr(self, "request_user_text_callback", None)
        if not cb:
            self.notify_user(title, message, level=level)
            return None

        result = cb(
            str(title or ""),
            str(message or ""),
            label=str(label or "Input"),
            placeholder=str(placeholder or ""),
            max_length=int(max_length or 0),
            min_length=int(min_length or 0),
            digits_only=bool(digits_only),
            level=str(level or "info"),
            force_notify=bool(force_notify),
        )
        if asyncio.iscoroutine(result) or hasattr(result, "__await__"):
            result = await result
        if result is None:
            return None
        return str(result)

    def _notify_on_driver_crash_enabled(self) -> bool:
        try:
            return bool(self.config_manager.get_setting("system_settings", "notify_on_driver_crash"))
        except Exception:
            return True

    @property
    def provider_label(self) -> str:
        return self.provider.value

    @property
    def required_ui_language_label(self) -> str:
        """
        Human-friendly UI language requirement for providers that enforce one.

        Providers that do not enforce a specific UI language should simply leave
        the default `check_ui_language()` implementation in place.
        """
        return "English (en-US)"

    async def check_ui_language(
        self, status_callback: Optional[Callable[[str], None]] = None
    ) -> bool:
        """
        Optional UI language check.

        Default behavior is to opt out (returns True), since many providers either:
        - do not rely on visible UI text, or
        - do not allow changing UI language.
        """
        return True

    def _get_browser_context_options(self) -> dict[str, Any]:
        """
        Build shared browser-context options for provider launches.

        We prefer Playwright's first-class context emulation instead of raw
        Chromium flags so the behavior stays consistent for both persistent and
        non-persistent sessions.
        """
        options: dict[str, Any] = {}

        try:
            locale_setting = str(
                self.config_manager.get_setting("system_settings", "browser_locale") or ""
            ).strip()
        except Exception:
            locale_setting = ""
        locale = self._BROWSER_LOCALE_MAP.get(locale_setting)
        if locale:
            options["locale"] = locale

        try:
            timezone_setting = str(
                self.config_manager.get_setting("system_settings", "browser_timezone") or ""
            ).strip()
        except Exception:
            timezone_setting = ""
        timezone_id = self._BROWSER_TIMEZONE_MAP.get(timezone_setting)
        if timezone_id:
            options["timezone_id"] = timezone_id

        return options

    def _get_persistent_profile_dir(self) -> str:
        config_dir = getattr(self.config_manager, "config_dir", None)
        pair = getattr(self, "_ece_active_pair", None)
        slot = int(getattr(self, "_ece_active_profile_slot", 0))
        try:
            return str(
                self._get_ece_manager().get_profile_dir(
                    self.provider, email=pair.email if pair else None, slot=slot
                )
            )
        except Exception:
            pass
        return str(get_playwright_profile_dir(config_dir, self.provider))

    async def ensure_browser_installed(
        self, status_callback: Optional[Callable[[str], None]] = None
    ) -> bool:
        """
        Ensures the patchright chromium browser is installed.
        Returns True if installation was performed/verified, False if failed.
        """
        cached_path = BaseDriver._browser_executable_path
        if BaseDriver._browser_install_verified and cached_path and Path(cached_path).exists():
            return True

        lock = self._get_browser_install_lock()
        async with lock:
            cached_path = BaseDriver._browser_executable_path
            if BaseDriver._browser_install_verified and cached_path and Path(cached_path).exists():
                return True

            if await self._has_installed_browser():
                BaseDriver._browser_install_verified = True
                Logger.debug("Chromium browser already installed. Skipping patchright install.")
                return True

            installed = await self._install_browser_via_cli(status_callback)
            BaseDriver._browser_install_verified = bool(installed)
            if installed:
                await self._has_installed_browser()
            return installed

    @classmethod
    def _get_browser_install_lock(cls) -> asyncio.Lock:
        lock = BaseDriver._browser_install_lock
        if lock is None:
            lock = asyncio.Lock()
            BaseDriver._browser_install_lock = lock
        return lock

    async def _has_installed_browser(self) -> bool:
        cached_path = BaseDriver._browser_executable_path
        if cached_path and Path(cached_path).exists():
            return True

        browser_path = await probe_browser_executable_path()
        BaseDriver._browser_executable_path = browser_path or None
        return bool(browser_path)

    async def _install_browser_via_cli(
        self, status_callback: Optional[Callable[[str], None]] = None
    ) -> bool:
        """
        Run the browser installation using the patchright CLI (async).
        """
        try:
            await install_chromium_browser(status_callback=status_callback)
            return True
        except Exception:
            raise

    def request_abort(self) -> None:
        """
        Best-effort, non-blocking request to abort the current generation.

        Providers may additionally click a "Stop" button or cancel streams; this method
        is intentionally lightweight for use from disconnect/cancellation paths.
        """
        self.abort_requested = True
        abort_event = getattr(self, "current_abort_event", None)
        if abort_event:
            try:
                abort_event.set()
            except Exception:
                pass

    async def _iterate_response_queue(
        self,
        response_queue: asyncio.Queue,
        *,
        abort_event: asyncio.Event | None = None,
        first_chunk_timeout_s: float | None = None,
        idle_timeout_s: float | None = None,
        on_timeout: Callable[[], Any] | None = None,
        activity_counter: Callable[[], int] | None = None,
    ):
        """
        Yield provider stream items while guarding against silently stalled streams.

        The drivers all use an internal queue between the intercepted provider request
        and the async generator returned to the API layer. If the provider starts the
        request but never produces a first chunk (or stops producing follow-up chunks),
        waiting forever feels like client-side buffering. This helper surfaces a clear
        error instead and lets providers perform a best-effort UI stop action.
        """
        received_stream_item = False
        provider_activity_seen = False
        loop = asyncio.get_running_loop()
        last_activity_count: int | None = None
        if callable(activity_counter):
            try:
                last_activity_count = max(0, int(activity_counter()))
                provider_activity_seen = last_activity_count > 0
            except Exception:
                last_activity_count = None

        while True:
            if self.abort_requested or (abort_event and abort_event.is_set()):
                Logger.debug(f"Abort detected in {self.provider_label} response loop, breaking...")
                break

            wait_timeout_s = idle_timeout_s if (received_stream_item or provider_activity_seen) else first_chunk_timeout_s
            if wait_timeout_s and wait_timeout_s > 0:
                deadline = loop.time() + wait_timeout_s
                while True:
                    timeout_left = deadline - loop.time()
                    if timeout_left <= 0:
                        wait_phase = (
                            "intercepted first chunk" if not received_stream_item else "next stream chunk"
                        )
                        Logger.error(
                            f"{self.provider_label}: timed out waiting for {wait_phase} "
                            f"({wait_timeout_s:.0f}s)."
                        )
                        self.abort_requested = True
                        if callable(on_timeout):
                            try:
                                timeout_result = on_timeout()
                                if asyncio.iscoroutine(timeout_result):
                                    await timeout_result
                            except Exception as exc:
                                Logger.debug(f"{self.provider_label}: timeout handler failed: {exc}")
                        yield {
                            "error": (
                                f"{self.provider_label} timeout: no {wait_phase} "
                                f"within {wait_timeout_s:.0f}s."
                            )
                        }
                        return

                    try:
                        item = await asyncio.wait_for(
                            response_queue.get(),
                            timeout=min(timeout_left, 0.5),
                        )
                        break
                    except asyncio.TimeoutError:
                        if callable(activity_counter):
                            try:
                                current_activity_count = max(0, int(activity_counter()))
                            except Exception:
                                current_activity_count = last_activity_count
                            if (
                                current_activity_count is not None
                                and current_activity_count != last_activity_count
                            ):
                                last_activity_count = current_activity_count
                                provider_activity_seen = True
                                next_timeout_s = idle_timeout_s if idle_timeout_s and idle_timeout_s > 0 else wait_timeout_s
                                wait_timeout_s = next_timeout_s
                                deadline = loop.time() + next_timeout_s
                        if self.abort_requested or (abort_event and abort_event.is_set()):
                            Logger.debug(
                                f"Abort detected in {self.provider_label} response loop while waiting for queue data."
                            )
                            return
            else:
                item = await response_queue.get()

            if item is None:
                break

            received_stream_item = True
            yield item

    @abstractmethod
    def get_start_url(self) -> str:
        raise NotImplementedError

    @abstractmethod
    async def login(self) -> None:
        raise NotImplementedError

    async def after_start(
        self, status_callback: Optional[Callable[[str], None]] = None
    ) -> None:
        return None

    async def before_initial_navigation(self) -> None:
        """
        Optional hook: register routes/listeners before the first page navigation.

        This is useful for providers that need to observe startup requests that fire
        immediately when the landing page opens.
        """
        return None

    async def cleanup_background_tasks(self) -> None:
        return None

    async def apply_configured_model(self) -> None:
        """
        Optional hook: make sure the provider's *real* model selection is applied.

        Notes:
        - This is intentionally separate from the OpenAI-compatible request `model` field,
          which IntenseRP uses as a behavior preset (mode) selector.
        (NOTE FOR SELF: Might want to make the request `model` field configurable.)
        - Providers without a model selector can keep the default no-op implementation.
        """
        return None

    def should_apply_configured_model_before_request(self) -> bool:
        """
        Whether the API worker should apply the provider UI model before a request.

        Most providers keep model state across chats, so applying it before entering
        the request is harmless. Providers that reset model state when creating a
        new chat can return False and apply it inside their request flow instead.
        """
        return True

    async def _navigate_to_start_url(self, start_url: str) -> None:
        """
        Navigate to provider start URL with tolerant readiness rules.

        Some provider pages keep the tab spinner active indefinitely due to long-lived
        network connections. Waiting for full `load` can timeout despite a usable UI.
        """
        if not self.page:
            raise RuntimeError("Page is not initialized.")

        nav_timeout_ms = 45000

        try:
            await self.page.goto(
                start_url,
                wait_until="domcontentloaded",
                timeout=nav_timeout_ms,
            )
            return
        except Exception as e:
            msg = str(e)
            is_timeout = ("timeout" in msg.lower())
            if not is_timeout:
                raise

            Logger.warning(
                f"Navigation to {start_url} timed out waiting for DOM content "
                f"({nav_timeout_ms}ms). Checking page usability..."
            )

            # Best-effort fallback: continue if page is clearly usable
            current_url = ""
            try:
                current_url = str(self.page.url or "")
            except Exception:
                current_url = ""

            ready_state = ""
            try:
                ready_state = str(await self.page.evaluate("() => document.readyState || ''"))
            except Exception:
                ready_state = ""

            body_present = False
            try:
                body_present = bool(await self.page.evaluate("() => !!document.body"))
            except Exception:
                body_present = False

            looks_usable = (
                bool(current_url)
                and (current_url != "about:blank")
                and body_present
                and (ready_state in {"interactive", "complete"})
            )
            if looks_usable:
                Logger.warning(
                    f"Proceeding after navigation timeout because page appears usable "
                    f"(url='{current_url}', readyState='{ready_state}')."
                )
                return

            raise

    async def start(self, status_callback: Optional[Callable[[str], None]] = None) -> None:
        """
        Starts the browser and navigates to the provider.

        Args:
            status_callback: Optional callback to report status updates (e.g., for UI updates)
        """
        Logger.info(f"Starting {self.provider_label} Driver...")

        self._ece_prepare_for_start()
        self._log_selected_startup_profile()

        await self.ensure_browser_installed(status_callback)

        if status_callback:
            status_callback("Launching Browser...")

        try:
            from utils.browser_manager import SharedBrowserManager
            import os

            persistent_sessions = bool(
                self.config_manager.get_setting("system_settings", "persistent_sessions")
            )
            
            enable_isolation = True
            try:
                enable_isolation = bool(self.config_manager.get_setting("application_settings", "subprocess_isolation"))
            except Exception:
                pass
                
            self._subprocess_mode = enable_isolation

            if self._subprocess_mode:
                launch_args = {
                    "headless": False,
                    "args": [
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-background-timer-throttling",
                        "--disable-backgrounding-occluded-windows",
                        "--disable-renderer-backgrounding",
                        "--disable-background-media-suspend",
                        "--disable-ipc-flooding-protection",
                        "--disable-gpu",
                        "--disable-software-rasterizer",
                        "--disable-extensions",
                        "--disable-component-extensions-with-background-pages",
                        "--disable-default-apps",
                        "--disable-hang-monitor",
                        "--disable-prompt-on-repost",
                        "--disable-sync",
                        "--metrics-recording-only",
                        "--no-first-run",
                        "--disable-breakpad",
                        "--disable-features=TranslateUI",
                        "--disable-features=IsolateOrigins",
                        "--js-flags=--max-old-space-size=512",
                    ]
                }
                if persistent_sessions:
                    user_data_dir = self._get_persistent_profile_dir()
                    os.makedirs(user_data_dir, exist_ok=True)
                    self._storage_state_file = os.path.join(user_data_dir, "storage_state.json")
                else:
                    self._storage_state_file = None
                    
                await self._start_browser_subprocess(launch_args)
            else:
                self.browser = await SharedBrowserManager.get_browser()
                browser_context_options = self._get_browser_context_options()

                if browser_context_options.get("locale"):
                    Logger.info(
                        f"Provider browser locale override enabled: {browser_context_options['locale']}"
                    )
                if browser_context_options.get("timezone_id"):
                    Logger.info(
                        "Provider browser timezone override enabled: "
                        f"{browser_context_options['timezone_id']}"
                    )

                if persistent_sessions:
                    user_data_dir = self._get_persistent_profile_dir()
                    os.makedirs(user_data_dir, exist_ok=True)
                    state_file = os.path.join(user_data_dir, "storage_state.json")
                    storage_state = state_file if os.path.exists(state_file) else None
                    self._storage_state_file = state_file
                    
                    Logger.info("Launching isolated Tab (Persistent Sessions enabled)...")
                    Logger.debug(f"Persistent state file: {state_file}")

                    try:
                        self.context = await self.browser.new_context(
                            storage_state=storage_state,
                            **browser_context_options
                        )
                    except Exception as e:
                        Logger.error(f"Failed to launch persistent tab context: {e}")
                        Logger.warning("Falling back to non-persistent tab session...")
                        self._storage_state_file = None
                        self.context = await self.browser.new_context(**browser_context_options)
                else:
                    Logger.info("Launching isolated Tab...")
                    self._storage_state_file = None
                    self.context = await self.browser.new_context(**browser_context_options)

                try:
                    pages = getattr(self.context, "pages", [])
                    self.page = pages[0] if pages else await self.context.new_page()
                except Exception:
                    self.page = await self.context.new_page()

            await self.before_initial_navigation()

            start_url = self.get_start_url()
            Logger.info(f"Navigating to {start_url} ...")
            await self._navigate_to_start_url(start_url)

            await self.login()
            await self.after_start(status_callback=status_callback)

            self.is_running = True
            Logger.success(f"{self.provider_label} Driver started successfully.")

            self.monitoring_active = True
            self._monitor_task = asyncio.create_task(self._monitor_browser_loop())
        except Exception:
            Logger.warning(f"{self.provider_label} Driver failed during startup. Cleaning up...")
            try:
                await self.close()
            except Exception as close_error:
                Logger.debug(f"Cleanup after failed startup raised: {close_error}")
            raise

    async def _cancel_task(
        self,
        task: asyncio.Task | None,
        *,
        label: str,
        timeout_s: float = 2.0,
    ) -> None:
        if not task or task.done():
            return

        current_task = asyncio.current_task()
        if task is current_task:
            return

        try:
            task.cancel()
            done, pending = await asyncio.wait({task}, timeout=timeout_s)
            if pending:
                Logger.warning(f"Timeout while {label}.")
                return
            if done:
                try:
                    task.exception()
                except asyncio.CancelledError:
                    pass
                except Exception:
                    pass
        except asyncio.CancelledError:
            raise
        except Exception as e:
            Logger.debug(f"Error while {label}: {e}")

    async def _read_control_signature(self, locator: Any) -> str | None:
        if locator is None:
            return None

        candidate = locator
        try:
            count = await candidate.count()
        except Exception:
            count = None

        if isinstance(count, int):
            if count <= 0:
                return None
            candidate = candidate.first

        try:
            return await candidate.evaluate(
                """(el) => {
                    const normalize = (value) => (value || '').toString().replace(/\\s+/g, ' ').trim();
                    const svgSummary = Array.from(el.querySelectorAll('svg')).slice(0, 6).map((svg) => {
                        return [
                            normalize(svg.getAttribute('name')),
                            normalize(svg.getAttribute('aria-label')),
                            normalize(svg.getAttribute('data-icon')),
                            normalize(svg.getAttribute('title')),
                            normalize(svg.innerHTML)
                        ].join('|');
                    }).join('||');
                    return JSON.stringify({
                        tag: normalize(el.tagName),
                        role: normalize(el.getAttribute('role')),
                        ariaLabel: normalize(el.getAttribute('aria-label')),
                        title: normalize(el.getAttribute('title')),
                        dataTestId: normalize(el.getAttribute('data-testid')),
                        text: normalize(el.textContent),
                        svg: svgSummary,
                        html: normalize(el.innerHTML),
                    });
                }"""
            )
        except Exception:
            return None

    async def _remember_send_control_signature(self, locator: Any) -> str | None:
        signature = await self._read_control_signature(locator)
        if signature:
            self._send_control_signature = signature
        return signature

    async def close(self, *, preserve_http_client: bool = False) -> None:
        """
        Closes the browser and playwright.
        """
        Logger.info(f"Closing {self.provider_label} Driver...")
        # Tell any in-flight generation to unwind before we tear down the browser/session
        self.request_abort()
        self.monitoring_active = False
        monitor_task = getattr(self, "_monitor_task", None)
        try:
            await self._cancel_task(monitor_task, label="stopping monitor task")
        except asyncio.CancelledError:
            pass
        self._monitor_task = None

        try:
            await self.cleanup_background_tasks()
        except Exception as e:
            Logger.debug(f"Error while cleaning up provider background tasks: {e}")
            
        if not preserve_http_client:
            try:
                if getattr(self, "_http_client", None) and not self._http_client.is_closed:
                    await self._http_client.aclose()
            except Exception as e:
                Logger.debug(f"Error while closing HTTP client: {e}")
            finally:
                self._http_client = None
        else:
            Logger.debug("HTTP client pool preserved for browser hot-restart.")

        async def _await_with_timeout(coro, timeout_s: float, label: str) -> None:
            try:
                task = asyncio.create_task(coro)
            except Exception as e:
                Logger.debug(f"Error while creating task for {label}: {e}")
                return

            try:
                done, pending = await asyncio.wait({task}, timeout=timeout_s)
                if pending:
                    Logger.warning(f"Timeout while {label}.")
                    task.cancel()
                    await asyncio.wait({task}, timeout=1.0)
                    return

                try:
                    await task
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    Logger.debug(f"Error while {label}: {e}")
            except asyncio.CancelledError:
                # Best-effort cleanup should not prevent outer cancellation.
                task.cancel()
                raise

        if getattr(self, "_subprocess_mode", False):
            if getattr(self, "_storage_state_file", None) and self.context:
                try:
                    await self._execute_worker_action("save_state", {"path": self._storage_state_file})
                except Exception as e:
                    Logger.debug(f"Error saving storage state in worker: {e}")

            try:
                if self._worker_process and self._worker_process.returncode is None:
                    await self._execute_worker_action("close", {})
            except Exception:
                pass

            try:
                if self._worker_process and self._worker_process.returncode is None:
                    self._worker_process.terminate()
                    await self._worker_process.wait()
            except Exception:
                pass

            reader_task = getattr(self, "_worker_reader_task", None)
            if reader_task:
                reader_task.cancel()

            stderr_task = getattr(self, "_worker_stderr_task", None)
            if stderr_task:
                stderr_task.cancel()

            self._worker_process = None
            self._worker_reader_task = None
            self._worker_stderr_task = None
        else:
            if getattr(self, "_storage_state_file", None) and self.context:
                try:
                    await _await_with_timeout(self.context.storage_state(path=self._storage_state_file), 5.0, "saving storage state")
                except Exception as e:
                    Logger.debug(f"Error saving storage state: {e}")

            if self.context:
                try:
                    await _await_with_timeout(self.context.close(), 10.0, "closing browser context")
                except Exception as e:
                    Logger.debug(f"Error closing browser context: {e}")

        self.page = None
        self.context = None
        self.browser = None
        self.playwright = None
        self._send_control_signature = None

        self.is_running = False
        Logger.info(f"{self.provider_label} Driver closed.")

    async def _setup_routing_dispatcher(self, route_glob: str, handler_name: str = "_current_route_handler") -> None:
        """
        Registers a permanent route handler dispatcher for route_glob on self.page / self.context if not already registered.
        """
        registered_on = getattr(self, f"_routing_dispatcher_registered_on_{route_glob}", None)
        route_owner = self.context or self.page
        if route_owner and registered_on is not route_owner:
            async def _dispatch_route(route):
                handler = getattr(self, handler_name, None)
                if handler:
                    await handler(route)
                else:
                    await route.continue_()
            
            await route_owner.route(route_glob, _dispatch_route)
            setattr(self, f"_routing_dispatcher_registered_on_{route_glob}", route_owner)

    async def _reset_http_client(self) -> None:
        """
        Closes and discards the persistent HTTP client to recover from connection/pool corruption.
        """
        client = getattr(self, "_http_client", None)
        if client:
            try:
                if not client.is_closed:
                    await client.aclose()
            except Exception as e:
                Logger.debug(f"Error while resetting HTTP client: {e}")
            finally:
                self._http_client = None
    async def _start_browser_subprocess(self, launch_args: dict) -> None:
        """
        Launches the browser worker subprocess and establishes communication pipes.
        """
        import sys
        import os
        
        Logger.info(f"Spawning isolated browser worker subprocess for {self.provider_label}...")
        
        worker_path = os.path.join("drivers", "browser_worker.py")
        
        self._worker_process = await asyncio.create_subprocess_exec(
            sys.executable,
            worker_path,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        self._worker_req_id = 0
        self._worker_pending_futures = {}
        self._worker_reader_task = asyncio.create_task(self._worker_stdout_loop())
        self._worker_stderr_task = asyncio.create_task(self._worker_stderr_loop())
        
        storage_state = None
        if getattr(self, "_storage_state_file", None) and os.path.exists(self._storage_state_file):
            storage_state = self._storage_state_file
            
        await self._execute_worker_action(
            action="launch",
            args={
                "headless": launch_args.get("headless", False),
                "args": launch_args.get("args", []),
                "storage_state": storage_state,
                "context_options": self._get_browser_context_options()
            }
        )
        
        self.page = PlaywrightSubprocessProxy(self, "page")
        self.context = PlaywrightSubprocessProxy(self, "context")
        self.browser = PlaywrightSubprocessProxy(self, "browser")

    async def _worker_stdout_loop(self) -> None:
        """
        Background reader loop that processes responses from the worker subprocess.
        """
        try:
            while self._worker_process and self._worker_process.stdout:
                line_bytes = await self._worker_process.stdout.readline()
                if not line_bytes:
                    break
                line = line_bytes.decode("utf-8").strip()
                if not line:
                    continue
                    
                try:
                    resp = json.loads(line)
                    req_id = resp.get("id")
                    status = resp.get("status")
                    
                    future = self._worker_pending_futures.pop(req_id, None)
                    if future and not future.done():
                        if status == "success":
                            future.set_result(resp.get("result"))
                        else:
                            future.set_exception(RuntimeError(resp.get("message", "Unknown worker error")))
                except Exception as e:
                    Logger.extra_debug(f"Error parsing worker response line: {e}")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            Logger.error(f"Error in worker stdout reader: {e}")
        finally:
            if getattr(self, "is_running", False) and getattr(self, "_subprocess_mode", False):
                Logger.error(f"Browser worker subprocess for {self.provider_label} exited unexpectedly!")
                asyncio.create_task(self._handle_worker_crash())

    async def _worker_stderr_loop(self) -> None:
        """
        Background reader loop that processes stderr from the worker subprocess to prevent pipe clogging.
        """
        try:
            while self._worker_process and self._worker_process.stderr:
                line_bytes = await self._worker_process.stderr.readline()
                if not line_bytes:
                    break
                line = line_bytes.decode("utf-8").strip()
                if line:
                    Logger.debug(f"[BrowserWorker STDERR] {line}")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            Logger.debug(f"Error in worker stderr reader: {e}")

    async def _execute_worker_action(self, action: str, args: dict, timeout: float | None = None) -> Any:
        """
        Sends an action to the worker subprocess and awaits the response.
        """
        if not self._worker_process or self._worker_process.returncode is not None:
            raise RuntimeError("Browser worker subprocess is not running.")
            
        self._worker_req_id += 1
        req_id = self._worker_req_id
        
        future = asyncio.get_event_loop().create_future()
        self._worker_pending_futures[req_id] = future
        
        req = {"id": req_id, "action": action, "args": args}
        payload = json.dumps(req) + "\n"
        
        try:
            self._worker_process.stdin.write(payload.encode("utf-8"))
            await self._worker_process.stdin.drain()
        except Exception as e:
            self._worker_pending_futures.pop(req_id, None)
            raise RuntimeError(f"Failed to write to worker subprocess: {e}")
            
        if timeout is not None:
            try:
                return await asyncio.wait_for(future, timeout=timeout)
            except asyncio.TimeoutError:
                self._worker_pending_futures.pop(req_id, None)
                raise
                
        return await future

    async def _handle_worker_crash(self) -> None:
        """
        Handles worker subprocess crash by triggering the standard driver crash handler.
        """
        self.is_running = False
        await self._handle_crash()

    async def _monitor_browser_loop(self) -> None:
        """
        Periodically checks if the browser is still open.
        """
        Logger.debug("Starting browser monitoring loop...")
        consecutive_failures = 0

        while self.monitoring_active:
            try:
                is_generating = getattr(self, "generation_active", False)
                max_failures = 15 if is_generating else 3

                if getattr(self, "_subprocess_mode", False):
                    # In subprocess mode, ping the worker to ensure it and the browser are responsive
                    if self._worker_process and self._worker_process.returncode is None:
                        try:
                            # 5 second timeout on the IPC call
                            pong_res = await self._execute_worker_action("ping", {}, timeout=5.0)
                            if isinstance(pong_res, dict) and pong_res.get("result") == "pong":
                                info = pong_res.get("info", {})
                                if info.get("browser_connected", False) and not info.get("page_closed", True):
                                    if info.get("responsive", False):
                                        consecutive_failures = 0
                                    else:
                                        consecutive_failures += 1
                                        Logger.warning(f"Browser subprocess ping failed: Playwright unresponsve ({consecutive_failures}/{max_failures})")
                                else:
                                    consecutive_failures += 1
                                    Logger.warning(f"Browser subprocess ping failed: Browser/Page closed ({consecutive_failures}/{max_failures})")
                            else:
                                consecutive_failures += 1
                                Logger.warning(f"Browser subprocess ping invalid response ({consecutive_failures}/{max_failures})")
                        except asyncio.TimeoutError:
                            consecutive_failures += 1
                            Logger.warning(f"Browser subprocess ping timed out ({consecutive_failures}/{max_failures})")
                        except Exception as e:
                            consecutive_failures += 1
                            Logger.warning(f"Browser subprocess ping failed ({consecutive_failures}/{max_failures}): {e}")
                            
                        if consecutive_failures >= max_failures:
                            await self._handle_crash()
                            break
                    else:
                        consecutive_failures += 1
                        Logger.warning(f"Browser subprocess health check failed (process dead) ({consecutive_failures}/{max_failures})")
                        if consecutive_failures >= max_failures:
                            await self._handle_crash()
                            break
                else:
                    browser = getattr(self, "browser", None)
                    browser_ok = browser and browser.is_connected()

                    page = getattr(self, "page", None)
                    page_ok = page and not page.is_closed()

                    context = getattr(self, "context", None)
                    context_ok = context and len(context.pages) > 0

                    if browser_ok and page_ok and context_ok:
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1
                        Logger.warning(f"Browser health check failed ({consecutive_failures}/{max_failures})")
                        if consecutive_failures >= max_failures:
                            await self._handle_crash()
                            break

            except Exception as e:
                Logger.debug(f"Error in monitoring loop: {e}")
                is_generating = getattr(self, "generation_active", False)
                max_failures = 15 if is_generating else 3
                consecutive_failures += 1
                if consecutive_failures >= max_failures:
                    await self._handle_crash()
                    break

            await asyncio.sleep(2.0)

    async def _handle_crash(self) -> None:
        """
        Handles the crash event.
        """
        if not self.monitoring_active:
            return

        Logger.warning("Browser crash detected!")
        self.is_running = False
        self.monitoring_active = False
        
        # Abort any pending worker futures to unblock the API
        if getattr(self, "_subprocess_mode", False):
            futures = getattr(self, "_worker_pending_futures", {})
            for req_id, future in list(futures.items()):
                if not future.done():
                    future.set_exception(RuntimeError("Browser crashed or became unresponsive."))
            futures.clear()

        if self._notify_on_driver_crash_enabled():
            self.notify_user(
                f"{self.provider_label} Driver",
                "Browser was closed or crashed. Click Start to relaunch the driver.",
                level="warning",
            )

        callback = getattr(self, "on_crash_callback", None)
        if not callback:
            return

        if asyncio.iscoroutinefunction(callback):
            await callback()
            return

        callback()

    # Common provider actions (vague hooks)
    async def open_sidebar(self) -> None:
        await self.set_sidebar_status(open=True)

    async def close_sidebar(self) -> None:
        await self.set_sidebar_status(open=False)

    async def create_new_chat(self) -> None:
        await self.click_new_chat(source="auto")

    async def paste_text(self, text: str) -> None:
        await self.enter_message(text)

    async def upload_vision_attachments(self, attachments: Optional[List[Any]]) -> int:
        """Upload OpenAI vision image payloads through the provider file UI."""
        if not attachments:
            return 0

        uploaded = 0
        for attachment in attachments:
            await self.upload_file(attachment)
            uploaded += 1
        return uploaded

    @abstractmethod
    async def set_sidebar_status(self, open: bool) -> None:
        raise NotImplementedError

    @abstractmethod
    async def click_new_chat(self, source: str = "auto") -> None:
        raise NotImplementedError

    @abstractmethod
    async def set_deepthink_state(self, state: bool) -> None:
        raise NotImplementedError

    @abstractmethod
    async def set_search_state(self, state: bool) -> None:
        raise NotImplementedError

    @abstractmethod
    async def upload_file(self, file_spec: Any) -> None:
        raise NotImplementedError

    @abstractmethod
    async def enter_message(self, message: str) -> None:
        raise NotImplementedError

    @abstractmethod
    async def send_message(self, timeout: int | None = None) -> None:
        raise NotImplementedError

    @abstractmethod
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
    ):
        raise NotImplementedError
