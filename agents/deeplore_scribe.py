import json
import re
import time
import asyncio

from utils.deeplore_circuit_breaker import AiCircuitBreaker

from utils.logger import Logger
from utils.obsidian_client import ObsidianClient


class DeepLoreScribeAgent:
    # ── Class-level state (shared across all invocations) ──────────────────────
    _lock: asyncio.Lock = None          # created lazily (event-loop must exist)
    _last_scribe_turn: int = 0          # last chat length (# messages) that triggered a write
    _scribe_in_progress: bool = False   # soft flag; the Lock is the real guard
    # ────────────────────────────────────────────────────────────────────────────

    @classmethod
    def _get_lock(cls) -> asyncio.Lock:
        """Lazily create the lock inside the running event loop."""
        if cls._lock is None:
            cls._lock = asyncio.Lock()
        return cls._lock
    @classmethod
    async def run_scribe_summary(cls, driver, chat_history: list, assistant_response: str, config_manager) -> None:
        """
        Periodically summarizes the chat history and appends it to the campaign journal in Obsidian.
        Race-condition safe: uses a class-level asyncio.Lock so that two concurrent
        create_task() calls for the same turn produce only one chapter write.
        """
        if not config_manager or not config_manager.get_setting("deeplore", "scribe_enabled"):
            return

        scribe_interval = int(config_manager.get_setting("deeplore", "scribe_interval") or 5)

        # 1. Count assistant messages to determine turn number
        assistant_msgs = []
        for msg in chat_history:
            role = msg.get("role", "user") if isinstance(msg, dict) else getattr(msg, "role", "user")
            if role == "assistant":
                content = msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", "")
                if content:
                    assistant_msgs.append(content)

        # Include the current (in-flight) response in the count
        total_turns = len(assistant_msgs) + 1

        if total_turns == 0 or total_turns % scribe_interval != 0:
            return  # Not time to scribe yet

        # 2. Deduplication guard — acquire lock so only ONE coroutine proceeds
        lock = cls._get_lock()
        if lock.locked():
            # Another scribe task is already running for this turn; skip
            Logger.debug("[Scribe] Another scribe task is already running — skipping duplicate.")
            return

        async with lock:
            # Double-check: if a previous holder already wrote this turn, bail out
            if cls._last_scribe_turn == total_turns:
                Logger.debug(f"[Scribe] Chapter for turn {total_turns} was already written — skipping.")
                return

            cls._scribe_in_progress = True
            try:
                await cls._do_scribe(driver, chat_history, assistant_response, config_manager, total_turns, scribe_interval)
                cls._last_scribe_turn = total_turns
            finally:
                cls._scribe_in_progress = False

    @classmethod
    async def _do_scribe(cls, driver, chat_history: list, assistant_response: str, config_manager, total_turns: int, scribe_interval: int) -> None:
        """Internal: performs the actual LLM summarisation + Obsidian write."""
        Logger.info(f"[Scribe] Starting periodic campaign chapter summary (Turn {total_turns})...")

        # 2. Compile conversation history for the summary window (last interval*2 messages)
        recent_window_size = scribe_interval * 2
        recent_history = chat_history[-recent_window_size:] if len(chat_history) > recent_window_size else chat_history
        
        history_msgs = []
        for msg in recent_history:
            role = msg.get("role", "user") if isinstance(msg, dict) else getattr(msg, "role", "user")
            content = msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", "")
            history_msgs.append(f"{role}: {content}")
        history_msgs.append(f"assistant: {assistant_response}")
        
        history_text = "\n".join(history_msgs)

        # 3. Construct prompt for summarization
        system_prompt = (
            "You are the Campaign Scribe. Your job is to write a detailed, engaging narrative summary "
            "of the latest events in the roleplay conversation. Write a short, immersive 1-2 paragraph "
            "journal entry/chronicle covering the recent interaction.\n"
            "Style: immersive, detailed, in the tone of a campaign chronicle or history book.\n"
            "Return ONLY the markdown summary text, with no other text, no introductions, no wrap."
        )

        from api import Message
        prompt_messages = [
            Message(role="system", content=system_prompt),
            Message(role="user", content=history_text)
        ]

        model = ""
        try:
            provider = driver.provider
            model = config_manager.get_setting("providers_credentials", f"{provider.key}_model") or ""
        except Exception:
            pass

        # ── Circuit breaker guard ─────────────────────────────────────────────
        if await AiCircuitBreaker.is_open():
            # Breaker is open; try to acquire a half-open probe slot
            if not await AiCircuitBreaker.try_acquire_probe():
                Logger.warning("[Scribe] Circuit breaker is OPEN — skipping LLM call.")
                return
        # ─────────────────────────────────────────────────────────────────────

        content_parts = []
        try:
            # Query LLM via internally streaming generate_response
            async for chunk in driver.generate_response(
                message=prompt_messages,
                model=model,
                stream=True,
                temperature=0.3,
                max_tokens=800
            ):
                if chunk.startswith("data: "):
                    data_str = chunk[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        parsed = json.loads(data_str)
                        choices = parsed.get("choices")
                        if choices:
                            delta = choices[0].get("delta", {})
                            text = delta.get("content")
                            if text:
                                content_parts.append(text)
                    except Exception:
                        pass
            
            summary = "".join(content_parts).strip()
            if not summary:
                Logger.warning("[Scribe] Generated summary was empty.")
                await AiCircuitBreaker.record_failure()
                return

            await AiCircuitBreaker.record_success()

            # 4. Fetch the existing log file from Obsidian
            host = str(config_manager.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
            port = int(config_manager.get_setting("deeplore", "obsidian_port") or 27123)
            api_key = str(config_manager.get_setting("deeplore", "obsidian_api_key") or "")
            use_https = bool(config_manager.get_setting("deeplore", "obsidian_https"))
            filename = str(config_manager.get_setting("deeplore", "scribe_note_path") or "Logs/Campaign Journal.md")
            
            if not filename.lower().endswith(".md"):
                filename += ".md"

            # Check if file exists by reading it
            existing_content = ""
            chapter_number = 1
            try:
                # Read file
                path = f"/vault/{ObsidianClient.encode_vault_path(filename)}"
                status, text = await ObsidianClient.obsidian_fetch(
                    host=host,
                    port=port,
                    api_key=api_key,
                    path=path,
                    method="GET",
                    use_https=use_https
                )
                if status == 200:
                    existing_content = text or ""
                    # Estimate next chapter number from number of ## headers
                    chapter_number = len(re.findall(r'^## Chapter \d+', existing_content, re.MULTILINE)) + 1
            except Exception as read_err:
                Logger.info(f"[Scribe] Journal file not found, creating a new one: {read_err}")
                existing_content = ""

            # 5. Format new entry
            timestamp_str = time.strftime("%Y-%m-%d %H:%M:%S")
            new_entry = (
                f"\n## Chapter {chapter_number} - {timestamp_str}\n\n"
                f"{summary}\n"
            )
            
            if not existing_content.strip():
                # Add header for new journal
                final_content = f"# Campaign Journal\n\nGenerated by IntenseRP Campaign Scribe.\n\n{new_entry}"
            else:
                final_content = existing_content.rstrip() + "\n" + new_entry

            # 6. Save back to Obsidian
            res = await ObsidianClient.write_note(
                host=host,
                port=port,
                api_key=api_key,
                filename=filename,
                content=final_content,
                use_https=use_https
            )
            
            if res.get("ok"):
                Logger.success(f"[Scribe] Successfully wrote Campaign Journal Chapter {chapter_number} to Obsidian.")
            else:
                Logger.error(f"[Scribe] Failed to write Campaign Journal: {res.get('error')}")

        except Exception as err:
            Logger.error(f"[Scribe] Error during campaign logging: {err}")
            await AiCircuitBreaker.record_failure()
