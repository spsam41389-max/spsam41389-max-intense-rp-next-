import json
import asyncio
from PySide6.QtWidgets import QApplication

from utils.logger import Logger
from utils.deeplore_pipeline import DeepLorePipeline
from agents.deeplore_emma import extract_json

class DeepLoreAutoSuggestAgent:
    _message_counter = 0

    @classmethod
    async def run_auto_suggest_check(cls, driver, chat_history: list, assistant_response: str, config_manager) -> None:
        """
        Periodically runs the Auto-Suggest agent based on message count interval.
        """
        if not config_manager or not config_manager.get_setting("deeplore", "auto_suggest_enabled"):
            return

        interval = int(config_manager.get_setting("deeplore", "auto_suggest_interval") or 5)
        
        # Count assistant messages
        assistant_turns = 0
        for msg in chat_history:
            role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", "user")
            if role == "assistant":
                content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
                if content:
                    assistant_turns += 1

        total_turns = assistant_turns + 1

        if total_turns == 0 or total_turns % interval != 0:
            return

        Logger.info(f"[Auto-Suggest] Starting background auto-suggest analysis (Turn {total_turns})...")

        # 1. Fetch vault titles for context to avoid suggesting existing entries
        try:
            await DeepLorePipeline.refresh_index(config_manager)
            vault_entries = DeepLorePipeline._vault_index or []
            existing_notes = [e["title"] for e in vault_entries]
        except Exception as e:
            Logger.warning(f"[Auto-Suggest] Could not retrieve vault index: {e}")
            existing_notes = []

        # 2. Formulate recent conversation history text
        recent = chat_history[-6:] if len(chat_history) > 6 else chat_history
        context_msgs = []
        for msg in recent:
            role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", "user")
            content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
            context_msgs.append(f"{role}: {content}")
        context_msgs.append(f"assistant: {assistant_response}")
        conversation_text = "\n".join(context_msgs)

        # 3. Formulate prompt
        system_prompt = (
            "You are the Lorebook Assistant. Your job is to analyze the recent conversation and suggest "
            "new lorebook entries (characters, locations, items, factions, rules) that are mentioned but "
            "do NOT exist in the current Obsidian vault index.\n\n"
            "Here is the list of existing notes in the vault:\n"
            f"{json.dumps(existing_notes)}\n\n"
            "Based on the conversation, suggest up to 3 new notes that should be created. "
            "For each note, output a JSON object containing its title, keys, and frontmatter markdown content. "
            "Output EXACTLY a JSON list matching this structure, with no markdown headers, wrapping, or extra text:\n"
            "[\n"
            "  {\n"
            '    "title": "Characters/Pink Elf.md",\n'
            '    "keys": ["pink elf", "playful elf"],\n'
            '    "content": "---\\ntags:\\n  - lorebook\\nkeys:\\n  - pink elf\\n  - playful elf\\npriority: 50\\n---\\n\\nThe pink elf is...\"\n'
            "  }\n"
            "]\n\n"
            "If no new notes are needed, return an empty JSON list: []"
        )

        from api import Message
        messages = [
            Message(role="system", content=system_prompt),
            Message(role="user", content=conversation_text)
        ]

        model = ""
        try:
            provider = driver.provider
            model = config_manager.get_setting("providers_credentials", f"{provider.key}_model") or ""
        except Exception:
            pass

        content_parts = []
        try:
            async for chunk in driver.generate_response(
                message=messages,
                model=model,
                stream=True,
                temperature=0.3,
                max_tokens=1500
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
            
            raw_result = "".join(content_parts).strip()
            if not raw_result:
                Logger.warning("[Auto-Suggest] Empty response from auto-suggest query.")
                return

            try:
                suggestions = extract_json(raw_result)
                if isinstance(suggestions, list) and len(suggestions) > 0:
                    Logger.success(f"[Auto-Suggest] Lore suggestion analysis complete. Found {len(suggestions)} proposed notes.")
                    
                    async def trigger_ui():
                        from ui.windows.deeplore_autosuggest_dialog import DeepLoreAutoSuggestDialog
                        parent = QApplication.activeWindow()
                        dialog = DeepLoreAutoSuggestDialog(suggestions, config_manager, parent=parent)
                        dialog.exec()

                    asyncio.create_task(trigger_ui())
                else:
                    Logger.info("[Auto-Suggest] Lore suggestion complete. No new notes proposed.")
            except Exception as parse_err:
                Logger.warning(f"[Auto-Suggest] Failed to parse suggestions JSON: {parse_err}. Raw output was: {raw_result}")

        except Exception as query_err:
            Logger.error(f"[Auto-Suggest] Error during auto-suggest generation: {query_err}")
