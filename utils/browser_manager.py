from __future__ import annotations

import asyncio
from dataclasses import dataclass
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable

from patchright.async_api import async_playwright

from utils.logger import Logger

class SharedBrowserManager:
    """Manages a singleton Playwright browser instance shared across the application."""
    _playwright = None
    _browser = None
    _launch_lock = asyncio.Lock()

    @classmethod
    async def get_browser(cls):
        """Returns the shared browser instance, launching it if necessary."""
        async with cls._launch_lock:
            if cls._browser is None or not cls._browser.is_connected():
                # Clean up stale resources if necessary
                if cls._browser is not None:
                    try:
                        await cls._browser.close()
                    except Exception:
                        pass
                    cls._browser = None
                if cls._playwright is not None:
                    try:
                        await cls._playwright.stop()
                    except Exception:
                        pass
                    cls._playwright = None

                cls._playwright = await async_playwright().start()
                # Launch ONE Chromium instance
                cls._browser = await cls._playwright.chromium.launch(
                    headless=False,
                    args=[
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
                )
        return cls._browser

    @classmethod
    async def close_browser(cls):
        """Closes the shared browser and stops the Playwright instance."""
        async with cls._launch_lock:
            if cls._browser is not None:
                try:
                    await cls._browser.close()
                except Exception:
                    pass
                cls._browser = None
            if cls._playwright is not None:
                try:
                    await cls._playwright.stop()
                except Exception:
                    pass
                cls._playwright = None



StatusCallback = Callable[[str], None]


@dataclass(frozen=True)
class PatchrightCommandResult:
    """Encapsulates the result of a Playwright/Patchright CLI command execution."""
    args: tuple[str, ...]
    returncode: int
    stdout: str = ""
    stderr: str = ""

    @property
    def combined_output(self) -> str:
        """Merges stdout and stderr into a single string, removing duplicates."""
        parts: list[str] = []
        stdout = (self.stdout or "").strip()
        stderr = (self.stderr or "").strip()

        if stdout:
            parts.append(stdout)
        if stderr and stderr != stdout:
            parts.append(stderr)
        return "\n\n".join(parts).strip()

    @property
    def other_installations_detected(self) -> bool:
        """Checks if the output indicates other Playwright installations are present."""
        return "used by other playwright installations" in self.combined_output.lower()

    @property
    def other_installations_browser_count(self) -> int | None:
        """Attempts to parse the number of other browser installations from the output."""
        match = re.search(
            r"There are still (\d+) browsers left, used by other Playwright installations\.",
            self.combined_output,
            flags=re.IGNORECASE,
        )
        if not match:
            return None

        try:
            return int(match.group(1))
        except Exception:
            return None


def _decode_process_output(stdout: bytes | None, stderr: bytes | None) -> str:
    stderr_text = stderr.decode(errors="replace").strip() if stderr else ""
    stdout_text = stdout.decode(errors="replace").strip() if stdout else ""
    return stderr_text or stdout_text or "Unknown error"


async def _run_patchright_cli(*args: str, timeout_s: float = 300.0) -> PatchrightCommandResult:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "patchright",
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )

    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_s)
    except asyncio.TimeoutError:
        try:
            process.kill()
        except Exception:
            pass
        try:
            await process.communicate()
        except Exception:
            pass
        raise RuntimeError(f"Browser command timed out after {int(timeout_s)} seconds.")

    result = PatchrightCommandResult(
        args=tuple(str(arg) for arg in args),
        returncode=int(process.returncode or 0),
        stdout=stdout.decode(errors="replace").strip() if stdout else "",
        stderr=stderr.decode(errors="replace").strip() if stderr else "",
    )

    if process.returncode == 0:
        return result

    raise RuntimeError(_decode_process_output(stdout, stderr))


async def probe_browser_executable_path() -> str | None:
    playwright = None
    browser_path = ""

    try:
        playwright = await async_playwright().start()
        browser_path = str(playwright.chromium.executable_path or "").strip()
    except Exception as e:
        Logger.debug(f"Browser executable probe failed: {e}")
        return None
    finally:
        if playwright is not None:
            try:
                await playwright.stop()
            except Exception:
                pass

    if not browser_path:
        return None

    path_obj = Path(browser_path)
    return str(path_obj) if path_obj.exists() else None


async def is_browser_installed() -> bool:
    return bool(await probe_browser_executable_path())


async def install_chromium_browser(status_callback: StatusCallback | None = None) -> PatchrightCommandResult:
    Logger.info("Verifying/Installing Chromium browser...")
    if status_callback:
        status_callback("Verifying Browser...")

    try:
        result = await _run_patchright_cli("install", "chromium")
    except Exception as e:
        Logger.error(f"Browser installation failed: {e}")
        raise RuntimeError(f"Browser installation failed: {e}")

    if result.stdout:
        Logger.info(f"Patchright install output:\n{result.stdout}")
    if result.stderr:
        Logger.warning(f"Patchright install stderr:\n{result.stderr}")
    Logger.success("Chromium browser verified/installed.")
    return result


async def uninstall_playwright_browsers(status_callback: StatusCallback | None = None) -> PatchrightCommandResult:
    Logger.info("Removing Playwright browser installation...")
    if status_callback:
        status_callback("Removing Browser...")

    try:
        result = await _run_patchright_cli("uninstall")
    except Exception as e:
        Logger.error(f"Browser removal failed: {e}")
        raise RuntimeError(f"Browser removal failed: {e}")

    if result.stdout:
        Logger.info(f"Patchright uninstall output:\n{result.stdout}")
    if result.stderr:
        Logger.warning(f"Patchright uninstall stderr:\n{result.stderr}")
    Logger.success("Playwright browser installation removed.")
    return result


async def uninstall_playwright_browsers_all(status_callback: StatusCallback | None = None) -> PatchrightCommandResult:
    Logger.info("Removing Playwright browser installation from all Playwright installs...")
    if status_callback:
        status_callback("Removing Browser From All Installs...")

    try:
        result = await _run_patchright_cli("uninstall", "--all")
    except Exception as e:
        Logger.error(f"Browser removal (--all) failed: {e}")
        raise RuntimeError(f"Browser removal (--all) failed: {e}")

    if result.stdout:
        Logger.info(f"Patchright uninstall --all output:\n{result.stdout}")
    if result.stderr:
        Logger.warning(f"Patchright uninstall --all stderr:\n{result.stderr}")
    Logger.success("Playwright browser installation removed from all Playwright installs.")
    return result
