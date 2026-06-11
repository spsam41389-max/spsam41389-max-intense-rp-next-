"""Advanced RP features: quality validation, character state tracking, reasoning context, and realism macros.

These are modular components that integrate into the existing driver/formatting pipeline
without touching provider-specific stream logic directly.
"""

from __future__ import annotations

import json
import re
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from utils.logger import Logger


# ──────────────────────────────────────────────────────────────────────
# Feature 3: Response Quality Validator
# ──────────────────────────────────────────────────────────────────────

# Common OOC / refusal / slop markers
_OOC_MARKERS = [
    "(OOC:",
    "(OOC)",
    "((OOC",
    "((OOC:",
    "[OOC:",
    "[OOC]",
    "as an AI",
    "as a language model",
    "I cannot",
    "I can't",
    "I apologize",
    "I'm sorry, but",
    "I must clarify",
    "I need to point out",
    "it's important to note that",
    "I should mention",
    "content policy",
    "I'm not able to",
    "I am not able to",
    "I don't feel comfortable",
]

_OOC_PATTERN = re.compile(
    r"\(\((?:OOC|out of character)[:\s]",
    flags=re.IGNORECASE,
)


def _compute_ngram_repetition(text: str, n: int = 4) -> float:
    """Return the ratio of repeated n-grams to total n-grams."""
    words = text.lower().split()
    if len(words) < n:
        return 0.0

    ngrams = [tuple(words[i : i + n]) for i in range(len(words) - n + 1)]
    total = len(ngrams)
    if total == 0:
        return 0.0

    counts = Counter(ngrams)
    repeated = sum(count - 1 for count in counts.values() if count > 1)
    return repeated / total


def _has_ooc_markers(text: str) -> bool:
    """Check for common OOC / meta / refusal markers."""
    lowered = text.lower()
    for marker in _OOC_MARKERS:
        if marker.lower() in lowered:
            return True
    return bool(_OOC_PATTERN.search(text))


def _strip_ooc_content(text: str) -> str:
    """Best-effort removal of ((OOC: ...)) blocks from the response."""
    # Remove ((OOC: ...)) or (OOC: ...) blocks
    cleaned = re.sub(r"\(\(OOC[:\s].*?\)\)", "", text, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"\(OOC[:\s].*?\)", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"\[OOC[:\s].*?\]", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    return cleaned.strip()


class ResponseQualityResult:
    """Result of a response quality validation pass."""

    def __init__(
        self,
        *,
        passed: bool,
        issues: List[str],
        repetition_score: float = 0.0,
        cleaned_text: Optional[str] = None,
    ):
        self.passed = passed
        self.issues = list(issues)
        self.repetition_score = repetition_score
        self.cleaned_text = cleaned_text

    def __repr__(self) -> str:
        return (
            f"ResponseQualityResult(passed={self.passed}, issues={self.issues}, "
            f"repetition={self.repetition_score:.2f})"
        )


class ResponseQualityValidator:
    """Lightweight post-stream response quality checker.

    Catches common RP quality issues:
    - High n-gram repetition (lazy/looping outputs)
    - Out-of-character (OOC) / meta breaks
    - Suspiciously short responses
    """

    DEFAULT_REPETITION_THRESHOLD = 0.35
    DEFAULT_MIN_RESPONSE_LENGTH = 50

    def __init__(
        self,
        *,
        repetition_threshold: float = DEFAULT_REPETITION_THRESHOLD,
        min_response_length: int = DEFAULT_MIN_RESPONSE_LENGTH,
        strip_ooc: bool = True,
    ):
        self.repetition_threshold = float(repetition_threshold)
        self.min_response_length = int(min_response_length)
        self.strip_ooc = bool(strip_ooc)

    def validate(self, response_text: str) -> ResponseQualityResult:
        """Run all quality checks on the completed response text."""
        text = str(response_text or "").strip()
        issues: List[str] = []
        cleaned = text

        # Check repetition
        rep_score = _compute_ngram_repetition(text)
        if rep_score > self.repetition_threshold:
            issues.append("high_repetition")

        # Check OOC
        if _has_ooc_markers(text):
            issues.append("ooc_detected")
            if self.strip_ooc:
                cleaned = _strip_ooc_content(text)

        # Check length
        if len(text) < self.min_response_length:
            issues.append("too_short")

        return ResponseQualityResult(
            passed=len(issues) == 0,
            issues=issues,
            repetition_score=rep_score,
            cleaned_text=cleaned if cleaned != text else None,
        )


# ──────────────────────────────────────────────────────────────────────
# Feature 5: Character State Tracker
# ──────────────────────────────────────────────────────────────────────

# Regex patterns for extracting state updates from model responses
_LOCATION_PATTERNS = [
    re.compile(r"(?:walked|moved|went|traveled|headed|ran|stepped)\s+(?:to|into|toward|towards)\s+(?:the\s+)?(.{3,60}?)(?:\.|,|;|\n)", re.IGNORECASE),
    re.compile(r"(?:arrived|entered|reached)\s+(?:at\s+)?(?:the\s+)?(.{3,60}?)(?:\.|,|;|\n)", re.IGNORECASE),
]

_EMOTION_PATTERNS = [
    re.compile(r"(?:felt|feeling|was\s+feeling)\s+([\w\s]{3,30}?)(?:\.|,|;|\n|and\b)", re.IGNORECASE),
    re.compile(r"(?:a\s+(?:wave|surge|pang)\s+of)\s+([\w\s]{3,30}?)(?:\.|,|;|\n)", re.IGNORECASE),
]

_ITEM_PICKUP_PATTERNS = [
    re.compile(r"(?:picked\s+up|grabbed|took|pocketed|snatched)\s+(?:the\s+|a\s+|an\s+)?(.{3,40}?)(?:\.|,|;|\n)", re.IGNORECASE),
]

_ITEM_DROP_PATTERNS = [
    re.compile(r"(?:dropped|discarded|threw\s+away|lost|placed\s+down)\s+(?:the\s+|a\s+|an\s+)?(.{3,40}?)(?:\.|,|;|\n)", re.IGNORECASE),
]


def _normalize_extracted(text: str) -> str:
    """Clean up regex-extracted text fragments."""
    cleaned = text.strip().rstrip(".,;:!?")
    # Remove trailing articles/prepositions
    for suffix in (" the", " a", " an", " to", " in", " at", " on"):
        if cleaned.lower().endswith(suffix):
            cleaned = cleaned[: -len(suffix)].strip()
    return cleaned[:80]  # Cap length


class CharacterState:
    """Persistent per-character state tracker for RP sessions."""

    MAX_INVENTORY_SIZE = 20
    MAX_RELATIONSHIPS = 15
    MAX_PLOT_FLAGS = 20

    def __init__(self, character_name: str = "Character"):
        self.character: str = str(character_name or "Character")
        self.emotional_state: str = "neutral"
        self.location: str = "unknown"
        self.inventory: List[str] = []
        self.relationships: Dict[str, str] = {}
        self.plot_flags: Dict[str, bool] = {}
        self.last_updated: str = ""
        self._touch()

    def _touch(self) -> None:
        self.last_updated = time.strftime("%Y-%m-%dT%H:%M:%S")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "character": self.character,
            "emotional_state": self.emotional_state,
            "location": self.location,
            "inventory": list(self.inventory),
            "relationships": dict(self.relationships),
            "plot_flags": dict(self.plot_flags),
            "last_updated": self.last_updated,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CharacterState":
        state = cls(character_name=str(data.get("character") or "Character"))
        state.emotional_state = str(data.get("emotional_state") or "neutral")
        state.location = str(data.get("location") or "unknown")
        raw_inv = data.get("inventory")
        if isinstance(raw_inv, list):
            state.inventory = [str(item) for item in raw_inv[:cls.MAX_INVENTORY_SIZE]]
        raw_rel = data.get("relationships")
        if isinstance(raw_rel, dict):
            state.relationships = {
                str(k): str(v) for k, v in list(raw_rel.items())[:cls.MAX_RELATIONSHIPS]
            }
        raw_flags = data.get("plot_flags")
        if isinstance(raw_flags, dict):
            state.plot_flags = {
                str(k): bool(v) for k, v in list(raw_flags.items())[:cls.MAX_PLOT_FLAGS]
            }
        state.last_updated = str(data.get("last_updated") or "")
        return state

    def update_from_response(self, response_text: str) -> List[str]:
        """Parse the model response and extract state changes.

        Returns a list of human-readable change descriptions.
        """
        changes: List[str] = []
        text = str(response_text or "")

        # Extract location changes
        for pattern in _LOCATION_PATTERNS:
            match = pattern.search(text)
            if match:
                new_location = _normalize_extracted(match.group(1))
                if new_location and new_location.lower() != self.location.lower():
                    old = self.location
                    self.location = new_location
                    changes.append(f"location: {old} → {new_location}")
                break

        # Extract emotional state
        for pattern in _EMOTION_PATTERNS:
            match = pattern.search(text)
            if match:
                new_emotion = _normalize_extracted(match.group(1)).lower()
                if new_emotion and new_emotion != self.emotional_state:
                    old = self.emotional_state
                    self.emotional_state = new_emotion
                    changes.append(f"emotion: {old} → {new_emotion}")
                break

        # Extract item pickups
        for pattern in _ITEM_PICKUP_PATTERNS:
            for match in pattern.finditer(text):
                item = _normalize_extracted(match.group(1))
                if item and item not in self.inventory:
                    if len(self.inventory) < self.MAX_INVENTORY_SIZE:
                        self.inventory.append(item)
                        changes.append(f"picked up: {item}")

        # Extract item drops
        for pattern in _ITEM_DROP_PATTERNS:
            for match in pattern.finditer(text):
                item = _normalize_extracted(match.group(1))
                # Try fuzzy match against inventory
                for existing in list(self.inventory):
                    if item.lower() in existing.lower() or existing.lower() in item.lower():
                        self.inventory.remove(existing)
                        changes.append(f"dropped: {existing}")
                        break

        if changes:
            self._touch()
        return changes

    def render_context_block(self) -> str:
        """Render the current state as a context block for prompt injection."""
        lines = [
            f"[Character State — {self.character}]",
            f"- Emotional state: {self.emotional_state}",
            f"- Current location: {self.location}",
        ]
        if self.inventory:
            lines.append(f"- Carrying: {', '.join(self.inventory)}")
        if self.relationships:
            rel_parts = [f"{name} ({desc})" for name, desc in self.relationships.items()]
            lines.append(f"- Relationships: {', '.join(rel_parts)}")
        if self.plot_flags:
            active_flags = [k for k, v in self.plot_flags.items() if v]
            if active_flags:
                lines.append(f"- Active plot points: {', '.join(active_flags)}")
        lines.append(f"[/Character State]")
        return "\n".join(lines)


class CharacterStateManager:
    """Manages character state persistence via cache manager."""

    CACHE_KEY_PREFIX = "rp_state_"

    def __init__(self, cache_manager: Any):
        self.cache_manager = cache_manager
        self._states: Dict[str, CharacterState] = {}

    def _cache_key(self, character_name: str) -> str:
        safe_name = re.sub(r"[^\w]", "_", character_name.lower().strip())
        return f"{self.CACHE_KEY_PREFIX}{safe_name}.json"

    def get_state(self, character_name: str) -> CharacterState:
        """Get or create character state."""
        key = character_name.strip()
        if key not in self._states:
            self._load_state(key)
        return self._states.get(key) or CharacterState(key)

    def _load_state(self, character_name: str) -> None:
        """Load state from cache."""
        cache_key = self._cache_key(character_name)
        raw = self.cache_manager.read_cache(cache_key)
        if raw is None:
            self._states[character_name] = CharacterState(character_name)
            return

        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                self._states[character_name] = CharacterState.from_dict(data)
            else:
                self._states[character_name] = CharacterState(character_name)
        except Exception:
            self._states[character_name] = CharacterState(character_name)

    def save_state(self, character_name: str) -> None:
        """Persist state to cache."""
        state = self._states.get(character_name.strip())
        if state is None:
            return

        cache_key = self._cache_key(character_name)
        try:
            self.cache_manager.write_cache(
                cache_key,
                json.dumps(state.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True),
            )
        except Exception as e:
            Logger.warning(f"Character State: failed to save state for {character_name}: {e}")

    def update_from_response(self, character_name: str, response_text: str) -> List[str]:
        """Update character state from a response and persist."""
        state = self.get_state(character_name)
        changes = state.update_from_response(response_text)
        if changes:
            self.save_state(character_name)
            Logger.debug(f"Character State ({character_name}): {', '.join(changes)}")
        return changes

    def get_context_block(self, character_name: str) -> str:
        """Get the rendered context block for injection."""
        state = self.get_state(character_name)
        return state.render_context_block()

    def reset_state(self, character_name: str) -> None:
        """Reset character state."""
        key = character_name.strip()
        self._states[key] = CharacterState(key)
        self.save_state(key)

    def list_characters(self) -> List[str]:
        """Return list of tracked character names."""
        return list(self._states.keys())

    def get_all_states(self) -> Dict[str, Dict[str, Any]]:
        """Return all character states as dicts."""
        return {name: state.to_dict() for name, state in self._states.items()}


# ──────────────────────────────────────────────────────────────────────
# Feature 2: Thinking-as-Context (reasoning carryover)
# ──────────────────────────────────────────────────────────────────────

_THINKING_INSIGHT_PATTERNS = [
    # Character analysis
    re.compile(r"(?:the character|they|he|she)\s+(?:would|should|might|is\s+likely\s+to)\s+(.{10,120}?)(?:\.|$)", re.IGNORECASE),
    # Emotional reasoning
    re.compile(r"(?:emotionally|psychologically),?\s+(.{10,120}?)(?:\.|$)", re.IGNORECASE),
    # Logical constraints
    re.compile(r"(?:logically|realistically|given\s+(?:the|this)),?\s+(.{10,120}?)(?:\.|$)", re.IGNORECASE),
    # Motivation
    re.compile(r"(?:motivation|motivates?|driven\s+by)\s+(.{10,120}?)(?:\.|$)", re.IGNORECASE),
]


def extract_reasoning_insights(thinking_text: str) -> List[str]:
    """Extract structured insights from a model's thinking/reasoning output.

    Returns a list of short insight strings suitable for context injection.
    """
    if not thinking_text or not isinstance(thinking_text, str):
        return []

    insights: List[str] = []
    seen_lowered: set = set()

    for pattern in _THINKING_INSIGHT_PATTERNS:
        for match in pattern.finditer(thinking_text):
            insight = match.group(1).strip().rstrip(".,;:!?")
            if len(insight) < 10:
                continue
            lowered = insight.lower()
            if lowered not in seen_lowered:
                seen_lowered.add(lowered)
                insights.append(insight)

    # Cap at a reasonable number
    return insights[:8]


def build_reasoning_context_block(insights: List[str]) -> str:
    """Format extracted reasoning insights as a context injection block."""
    if not insights:
        return ""

    lines = ["[Reasoning Context — from previous analysis]"]
    for insight in insights:
        lines.append(f"- {insight}")
    lines.append("[/Reasoning Context]")
    return "\n".join(lines)


class ReasoningContextCarryover:
    """Manages the storage and retrieval of reasoning context between requests."""

    CACHE_KEY = "reasoning_context_latest.json"

    def __init__(self, cache_manager: Any):
        self.cache_manager = cache_manager
        self._current_thinking_buffer: str = ""
        self._last_insights: List[str] = []

    def append_thinking(self, text: str) -> None:
        """Append text from a THINK fragment during streaming."""
        self._current_thinking_buffer += str(text or "")

    def finalize_thinking(self) -> List[str]:
        """Extract insights from the accumulated thinking buffer and persist."""
        if not self._current_thinking_buffer.strip():
            self._current_thinking_buffer = ""
            return []

        insights = extract_reasoning_insights(self._current_thinking_buffer)
        self._last_insights = insights
        self._current_thinking_buffer = ""

        if insights:
            self._persist(insights)
            Logger.debug(f"Reasoning Context: extracted {len(insights)} insights from thinking output")

        return insights

    def reset(self) -> None:
        """Reset the thinking buffer for a new generation."""
        self._current_thinking_buffer = ""

    def get_context_block(self) -> str:
        """Return the last reasoning context block for injection."""
        insights = self._load()
        if not insights:
            return ""
        return build_reasoning_context_block(insights)

    def _persist(self, insights: List[str]) -> None:
        try:
            payload = json.dumps(
                {"insights": insights, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")},
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=True,
            )
            self.cache_manager.write_cache(self.CACHE_KEY, payload)
        except Exception as e:
            Logger.debug(f"Reasoning Context: failed to persist: {e}")

    def _load(self) -> List[str]:
        raw = self.cache_manager.read_cache(self.CACHE_KEY)
        if raw is None:
            return []

        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                insights = data.get("insights")
                if isinstance(insights, list):
                    return [str(i) for i in insights[:8]]
        except Exception:
            pass
        return []


# ──────────────────────────────────────────────────────────────────────
# Feature 6: Realism instruction blocks for macro injection
# ──────────────────────────────────────────────────────────────────────

REALISM_INSTRUCTION_BLOCK = """[Realism Instructions]
- Consider physical constraints, time of day, weather, character injuries and exhaustion
- Characters should react based on their established personality and history, not plot convenience
- Include sensory details: sounds, smells, temperature, lighting, textures
- If a character would logically refuse, hesitate, or feel conflicted — show that authentically
- Actions have consequences — injuries hurt, distances take time, resources are finite
- Dialogue should match the character's education level, background, and current emotional state
[/Realism Instructions]"""

LOGICAL_INSTRUCTION_BLOCK = """[Logical Reasoning Instructions]
- Before responding, consider the cause-and-effect chain of recent events
- Maintain strict continuity with established facts (names, locations, relationships, timeline)
- Characters should only know what they have plausibly learned or witnessed
- If information contradicts established canon, prioritize what was established first
- Consider spatial awareness: where characters are standing, what they can see/hear
- Track time progression naturally — conversations take minutes, travel takes hours
[/Logical Reasoning Instructions]"""

VERBOSE_INSTRUCTION_BLOCK = """[Verbose Response Instructions]
- Provide rich, detailed descriptions of settings, character actions, and emotional states
- Include internal monologue or thought processes where appropriate
- Describe body language, micro-expressions, and subtle non-verbal communication
- Paint the scene with atmospheric details before diving into dialogue
- Show character reactions through physical sensations and involuntary responses
[/Verbose Instructions]"""


def get_macro_instruction_blocks(overrides: Dict[str, Any]) -> str:
    """Build combined instruction blocks from active macro overrides."""
    blocks: List[str] = []

    if overrides.get("realism_mode"):
        blocks.append(REALISM_INSTRUCTION_BLOCK)

    if overrides.get("logical_mode"):
        blocks.append(LOGICAL_INSTRUCTION_BLOCK)

    if overrides.get("verbose_mode"):
        blocks.append(VERBOSE_INSTRUCTION_BLOCK)

    return "\n\n".join(blocks)


# ──────────────────────────────────────────────────────────────────────
# Feature 4: Context Window Summarizer helpers
# ──────────────────────────────────────────────────────────────────────

def summarize_old_messages(messages: List[Any], max_sentences: int = 3) -> str:
    """Create a compressed summary of older chat messages.

    This is a heuristic summarizer — it extracts the first meaningful sentence
    from each message to create a 'Previously...' block. No LLM call needed.
    """
    if not messages:
        return ""

    summary_parts: List[str] = []
    sentence_split = re.compile(r'(?<=[.!?])\s+')

    for msg in messages:
        # Support both dict-like and object-like messages
        try:
            content = msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", "")
            role = msg.get("role", "") if isinstance(msg, dict) else getattr(msg, "role", "")
        except Exception:
            continue

        content = str(content or "").strip()
        role = str(role or "").strip()
        if not content:
            continue

        # Extract first sentence
        sentences = sentence_split.split(content)
        first_sentence = ""
        for s in sentences:
            s = s.strip()
            if len(s) > 15:  # Skip very short fragments
                first_sentence = s
                break

        if first_sentence:
            # Cap individual summary at 150 chars
            if len(first_sentence) > 150:
                first_sentence = first_sentence[:147] + "..."

            role_label = "User" if role == "user" else "Character" if role == "assistant" else "System"
            summary_parts.append(f"{role_label}: {first_sentence}")

    if not summary_parts:
        return ""

    # Keep only the most relevant entries
    limited = summary_parts[-max_sentences * 2:]  # Keep recent ones

    return "[Summary of earlier events]\n" + "\n".join(limited) + "\n[/Summary]"


def apply_context_budget(
    messages: List[Any],
    *,
    mode: str = "off",
    recent_count: int = 10,
) -> List[Any]:
    """Apply context budget management to a message list.

    Args:
        messages: Full message list.
        mode: "off" | "summarize_old" | "truncate_old"
        recent_count: Number of recent messages to keep verbatim.

    Returns:
        Processed message list with old messages summarized or truncated.
    """
    if mode == "off" or not messages:
        return messages

    # Split system messages from chat history
    system_messages: List[Any] = []
    chat_messages: List[Any] = []

    for msg in messages:
        try:
            role = msg.get("role", "") if isinstance(msg, dict) else getattr(msg, "role", "")
        except Exception:
            role = ""

        if str(role).strip().lower() == "system" and not chat_messages:
            system_messages.append(msg)
        else:
            chat_messages.append(msg)

    if len(chat_messages) <= recent_count:
        return messages  # Nothing to compress

    old_messages = chat_messages[:-recent_count]
    recent_messages = chat_messages[-recent_count:]

    if mode == "truncate_old":
        return system_messages + recent_messages

    if mode == "summarize_old":
        summary = summarize_old_messages(old_messages)
        if summary:
            summary_msg = {"role": "system", "content": summary}
            return system_messages + [summary_msg] + recent_messages
        else:
            return system_messages + recent_messages

    return messages
