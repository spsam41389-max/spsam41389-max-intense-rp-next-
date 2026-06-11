import json
import os
import re
import hashlib
from pathlib import Path
from utils.logger import Logger
from drivers.shared_utils import _resolve_display_names

class DeepLoreNotebook:
    @staticmethod
    def get_session_key(config_manager, messages: list) -> str:
        """
        Generate a unique session key for this conversation based on character/user names
        and a hash of the first user message content.
        """
        user_name, char_name = "User", "Character"
        try:
            user_name, char_name = _resolve_display_names(config_manager, messages)
        except Exception:
            pass

        first_user_content = ""
        for msg in messages:
            role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
            if str(role).strip().lower() == "user":
                content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
                if content and isinstance(content, str):
                    first_user_content = content
                    break

        h = hashlib.md5(first_user_content.encode("utf-8", errors="ignore")).hexdigest()[:12]
        
        safe_char = "".join(c for c in char_name if c.isalnum() or c in ("-", "_")).strip()
        safe_user = "".join(c for c in user_name if c.isalnum() or c in ("-", "_")).strip()
        
        if not safe_char:
            safe_char = "Character"
        if not safe_user:
            safe_user = "User"

        return f"{safe_char}_{safe_user}_{h}"

    @staticmethod
    def _get_storage_path(config_manager) -> Path:
        """Get path to storage directory for notebooks."""
        base_dir = Path("config_data")
        if config_manager and hasattr(config_manager, "config_dir"):
            base_dir = Path(config_manager.config_dir)
        return (base_dir / "deeplore_notebooks.json").resolve()

    @classmethod
    def load_notes(cls, config_manager) -> dict:
        """Load the notes database from disk."""
        path = cls._get_storage_path(config_manager)
        if not path.parent.exists():
            path.parent.mkdir(parents=True, exist_ok=True)

        if not path.exists():
            return {"notes_by_hash": {}, "author_notebooks": {}}

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if not isinstance(data, dict):
                    return {"notes_by_hash": {}, "author_notebooks": {}}
                if "notes_by_hash" not in data:
                    data["notes_by_hash"] = {}
                if "author_notebooks" not in data:
                    data["author_notebooks"] = {}
                return data
        except Exception as e:
            Logger.warning(f"[DeepLore] Failed to load notebook database: {e}")
            return {"notes_by_hash": {}, "author_notebooks": {}}

    @classmethod
    def save_notes(cls, config_manager, data: dict) -> None:
        """Save the notes database to disk."""
        path = cls._get_storage_path(config_manager)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
        except Exception as e:
            Logger.error(f"[DeepLore] Failed to save notebook database: {e}")

    @staticmethod
    def _get_content_hash(text: str) -> str:
        """MD5 hash of message content for lookup keying."""
        return hashlib.md5(str(text or "").strip().encode("utf-8", errors="ignore")).hexdigest()

    @classmethod
    def extract_tag_notes(cls, response_text: str) -> tuple[str, str]:
        """
        Parse <dle-notes>...</dle-notes> tags from response.
        Returns (cleaned_response, notes_content).
        """
        if not response_text:
            return "", ""

        # Match tags case-insensitively, optionally spanning multiple lines
        pattern = r"<dle-notes>(.*?)</dle-notes>"
        match = re.search(pattern, response_text, re.DOTALL | re.IGNORECASE)
        if match:
            notes = match.group(1).strip()
            # Clean response by replacing the matched tags block
            cleaned = re.sub(pattern, "", response_text, flags=re.DOTALL | re.IGNORECASE).strip()
            return cleaned, notes
        return response_text, ""

    @classmethod
    def save_message_notes(cls, config_manager, cleaned_response: str, notes: str) -> None:
        """Save notes mapped to the hash of the cleaned response."""
        if not notes.strip() or not cleaned_response.strip():
            return
        
        data = cls.load_notes(config_manager)
        h = cls._get_content_hash(cleaned_response)
        data["notes_by_hash"][h] = notes.strip()
        cls.save_notes(config_manager, data)
        Logger.info(f"[DeepLore] Saved AI Notebook notes for message hash {h}.")

    @classmethod
    def cap_notepad(cls, text: str, max_chars: int = 65536) -> str:
        """Cuts text to stay under max_chars, keeping paragraph boundaries."""
        if len(text) <= max_chars:
            return text
        
        # Trim from beginning (oldest first)
        truncated = text[-max_chars:]
        # Align on next paragraph boundary
        first_boundary = truncated.find("\n\n")
        if first_boundary != -1:
            return truncated[first_boundary+2:]
        return truncated

    @classmethod
    def get_active_notes(cls, config_manager, messages: list) -> str:
        """
        Reconstructs the active AI Notepad by concatenating notes of all
        assistant messages currently present in the chat history.
        This provides automatic rollback on swipes, deletions, or edits.
        """
        data = cls.load_notes(config_manager)
        notes_by_hash = data.get("notes_by_hash", {})
        
        active_blocks = []
        for msg in messages:
            role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
            if str(role).strip().lower() == "assistant":
                content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
                if content and isinstance(content, str):
                    h = cls._get_content_hash(content)
                    if h in notes_by_hash:
                        active_blocks.append(notes_by_hash[h])

        if not active_blocks:
            return ""

        full_notepad = "\n\n".join(active_blocks)
        return cls.cap_notepad(full_notepad)

    @classmethod
    async def run_extract_notes(cls, driver, chat_history: list, assistant_response: str, config_manager) -> str:
        """
        Asynchronously queries the active driver to extract session notes about
        the latest turn and registers it in the database.
        """
        if not assistant_response.strip():
            return ""

        Logger.info("[DeepLore] Running background AI Notebook extraction...")

        # Formulate turn context
        recent = chat_history[-2:] if len(chat_history) > 2 else chat_history
        context_msgs = []
        for msg in recent:
            role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
            content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
            context_msgs.append(f"{role}: {content}")
        context_msgs.append(f"assistant: {assistant_response}")
        turn_text = "\n".join(context_msgs)

        system_prompt = (
            "You are the session note-taker. Write a concise summary of the key facts, details, "
            "and context changes introduced in the latest conversation turn. "
            "Style: brief bullet points outlining new character status, location details, or plot progress.\n"
            "Return ONLY the concise bullet points. Do not write any introductions, conversational padding, or wrapping."
        )

        from api import Message
        prompt_messages = [
            Message(role="system", content=system_prompt),
            Message(role="user", content=turn_text)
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
                message=prompt_messages,
                model=model,
                stream=True,
                temperature=0.2,
                max_tokens=600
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
            
            notes = "".join(content_parts).strip()
            if notes:
                cls.save_message_notes(config_manager, assistant_response, notes)
                return notes
            else:
                Logger.warning("[DeepLore] Async note extraction returned empty content.")
        except Exception as err:
            Logger.error(f"[DeepLore] Async note extraction failed: {err}")
        return ""

    @classmethod
    def get_injected_notebook_context(cls, config_manager, messages: list) -> str:
        """
        Gathers AI Notepad and Author's Notebook contents and formats them
        for context injection.
        """
        injected_blocks = []

        # 1. AI Notebook (Session Notes)
        if config_manager and config_manager.get_setting("deeplore", "notebook_enabled"):
            notes = cls.get_active_notes(config_manager, messages)
            if notes.strip():
                injected_blocks.append(f"[Session Notes]\n{notes}\n[/Session Notes]")

        # 2. Author's Notebook
        if config_manager:
            author_notes = config_manager.get_setting("deeplore", "author_notebook") or ""
            if author_notes.strip():
                injected_blocks.append(f"[Author's Notebook]\n{author_notes}\n[/Author's Notebook]")

        if not injected_blocks:
            return ""

        return "\n\n".join(injected_blocks)
