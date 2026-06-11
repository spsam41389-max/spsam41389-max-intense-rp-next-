import re
import json
import asyncio
from PySide6.QtWidgets import QApplication

from utils.logger import Logger
from utils.deeplore_pipeline import DeepLorePipeline

def extract_json(text: str) -> dict:
    # Strip markdown headers if any
    match = re.search(r"```json\s*\n(.*?)\n```", text, re.DOTALL | re.IGNORECASE)
    if match:
        content = match.group(1).strip()
    else:
        match_generic = re.search(r"```\s*\n(.*?)\n```", text, re.DOTALL)
        if match_generic:
            content = match_generic.group(1).strip()
        else:
            start_dict = text.find('{')
            start_list = text.find('[')
            
            if start_dict != -1 and (start_list == -1 or start_dict < start_list):
                start = start_dict
                end = text.rfind('}')
            elif start_list != -1:
                start = start_list
                end = text.rfind(']')
            else:
                start = -1
                end = -1
                
            if start != -1 and end != -1 and end > start:
                content = text[start:end+1].strip()
            else:
                content = text.strip()
    return json.loads(content)

class EmmaLibrarianAgent:
    @classmethod
    async def run_gap_analysis(cls, driver, chat_history: list, assistant_response: str, config_manager) -> None:
        """
        Background worker that runs Emma's gap analysis after a chat completion finishes.
        """
        if not config_manager or not config_manager.get_setting("deeplore", "emma_enabled"):
            return

        Logger.info("[Emma Librarian] Starting background lore gap analysis...")
        
        # 1. Fetch vault titles for context
        try:
            # Make sure index is updated
            await DeepLorePipeline.refresh_index(config_manager)
            vault_entries = DeepLorePipeline._vault_index or []
            existing_notes = [e["title"] for e in vault_entries]
        except Exception as e:
            Logger.warning(f"[Emma Librarian] Could not retrieve vault index: {e}")
            existing_notes = []

        # 2. Formulate recent conversation history text
        recent_msgs = []
        for msg in chat_history[-3:]:
            role = msg.get("role", "user") if isinstance(msg, dict) else getattr(msg, "role", "user")
            content = msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", "")
            recent_msgs.append(f"{role}: {content}")
        recent_msgs.append(f"assistant: {assistant_response}")
        conversation_text = "\n".join(recent_msgs)

        # 3. Formulate the system prompt
        system_prompt = (
            "You are Emma Librarian, an AI co-authoring assistant. Your job is to analyze the recent conversation "
            "between a user and an AI character, and identify if there is any entity, character, location, concept, item, rule, or lore "
            "mentioned in the conversation that does NOT exist in the current Obsidian vault index (indicating a lore gap) "
            "or if there is a gap/contradiction with existing lore.\n\n"
            "Here is the list of existing notes in the vault:\n"
            f"{json.dumps(existing_notes)}\n\n"
            "Based on the recent conversation, decide if a new lore note should be created to fill this gap.\n"
            "If a new note is needed, output a JSON object containing the proposed note. If not, output needs_note: false.\n\n"
            "Output format must be EXACTLY this JSON structure, with no markdown wrappers, no explanations, no other text:\n"
            "{\n"
            '  "needs_note": true,\n'
            '  "title": "Proposed Note Title (e.g. Characters/Pink Elf.md)",\n'
            '  "keys": ["pink elf", "playful elf"],\n'
            '  "summary": "Brief 1-sentence explanation of why this note is needed",\n'
            '  "content": "---\\ntags:\\n  - lorebook\\nkeys:\\n  - pink elf\\n  - playful elf\\npriority: 50\\n---\\n\\nDetails of the character or concept...\"\n'
            "}\n\n"
            "If no new note is needed, output:\n"
            "{\n"
            '  "needs_note": false\n'
            "}"
        )

        # 4. Invoke model using the active driver
        from api import Message
        messages = [
            Message(role="system", content=system_prompt),
            Message(role="user", content=conversation_text)
        ]

        # Resolve active model for provider
        model = ""
        try:
            provider = driver.provider
            model = config_manager.get_setting("providers_credentials", f"{provider.key}_model") or ""
        except Exception:
            pass

        content_parts = []
        try:
            # internal non-streaming simulation using internally streaming generate_response
            async for chunk in driver.generate_response(
                message=messages,
                model=model,
                stream=True,
                temperature=0.1,
                max_tokens=1500
            ):
                # parse chunk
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
                Logger.warning("[Emma Librarian] Empty response from gap analysis query.")
                return

            # 5. Parse and handle JSON
            try:
                parsed_data = extract_json(raw_result)
                if parsed_data.get("needs_note"):
                    Logger.success(f"[Emma Librarian] Lore gap detected: '{parsed_data.get('title')}'")
                    
                    # Schedule dialog trigger in GUI event loop
                    async def trigger_ui():
                        from ui.windows.deeplore_emma_dialog import DeepLoreEmmaDialog
                        parent = QApplication.activeWindow()
                        dialog = DeepLoreEmmaDialog(parsed_data, config_manager, parent=parent)
                        dialog.exec()

                    # Put on the Qt/qasync event loop
                    asyncio.create_task(trigger_ui())
                else:
                    Logger.info("[Emma Librarian] Analysis complete. No lore gaps detected.")
            except Exception as parse_err:
                Logger.warning(f"[Emma Librarian] Failed to parse analysis result: {parse_err}. Raw output was: {raw_result}")

        except Exception as query_err:
            Logger.error(f"[Emma Librarian] Error querying driver for gap analysis: {query_err}")
