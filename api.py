import asyncio
import json
import random
import re
import secrets
import time
from collections import deque
from dataclasses import dataclass
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict
from typing import List, Optional, Dict, Any, Callable, Literal, Union

from drivers.base_driver import BaseDriver
from drivers.parallel_manager import ParallelDriversManager
from drivers.providers import DriverProvider
from remote_control import RemoteControlActions, RemoteControlWeb
from utils.ip_utils import is_ip_address_allowed
from utils.logger import Logger
from utils.model_ids import (
    build_openai_model_list,
    get_model_ids_for_provider,
    get_model_ids_for_providers,
    get_owned_by_for_provider,
    is_umm_enabled,
    is_supported_model_id,
    resolve_provider_from_model_id,
)
from utils.providers_in_parallel import is_parallel_request_queue_feature_enabled
from utils.vision import VisionInputError, normalize_vision_messages

_RATE_LIMIT_LIKE_RE = re.compile(
    r"(rate\s*limit|too\s*many\s*requests|\b429\b|quota|limit\s*reached)",
    flags=re.IGNORECASE,
)
_NON_RETRYABLE_PROVIDER_ERROR_RE = re.compile(
    r"(peak\s*hours|at\s*capacity|model\s*concurrency\s*limit|concurrency\s*limit)",
    flags=re.IGNORECASE,
)

DEFAULT_MAX_REQUEST_QUEUE_SIZE = 128
QueueStateListener = Callable[[], None]


@dataclass(frozen=True)
class RuntimeExecutionSlot:
    id: str
    provider: DriverProvider
    driver: BaseDriver
    label: str


def _parse_sse_json(chunk: Any) -> dict | None:
    if not isinstance(chunk, str) or not chunk.startswith("data:"):
        return None

    data_str = chunk[5:].strip()

    if not data_str or data_str == "[DONE]":
        return None

    try:
        parsed = json.loads(data_str)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return None


def _extract_error_message(payload: dict) -> str:
    err = payload.get("error")
    if isinstance(err, dict):
        msg = err.get("message")
        return str(msg or "")
    return str(err or "")


def _payload_has_meaningful_content(payload: dict) -> bool:
    try:
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            return False

        choice0 = choices[0]
        if not isinstance(choice0, dict):
            return False

        delta = choice0.get("delta")
        if isinstance(delta, dict):
            content = delta.get("content")
            if isinstance(content, str) and content.strip():
                return True

        # Non-streaming responses can carry content in 'message'
        message = choice0.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str) and content.strip():
                return True
    except Exception:
        return False

    return False


def _is_rate_limit_like_error(message: str) -> bool:
    return bool(_RATE_LIMIT_LIKE_RE.search(str(message or "")))


def _is_non_retryable_provider_error(message: str) -> bool:
    return bool(_NON_RETRYABLE_PROVIDER_ERROR_RE.search(str(message or "")))


def _make_openai_error_sse_chunk(message: str) -> str:
    error_chunk = {
        "error": {
            "message": str(message or ""),
            "type": "internal_error",
            "param": None,
            "code": None,
        }
    }
    return f"data: {json.dumps(error_chunk)}\n\n"


class Message(BaseModel):
    model_config = ConfigDict(extra="allow")

    role: str
    content: Any
    name: Optional[str] = None

class ChatCompletionRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    messages: List[Message]
    model: str = "deepseek-auto"
    stream: bool = False
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    max_tokens: Optional[int] = None
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Union[str, Dict[str, Any]]] = None
    response_format: Optional[Dict[str, Any]] = None



CompletionPromptInput = Union[str, List[str]]
RequestType = Literal["chat", "text"]


class TextCompletionRequest(BaseModel):
    prompt: CompletionPromptInput
    model: str = "deepseek-auto"
    stream: bool = False
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    max_tokens: Optional[int] = None


class EmbeddingRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    input: Union[str, List[str]]
    model: str = "text-embedding-ada-002"
    user: Optional[str] = None


QueuedRequest = Union[ChatCompletionRequest, TextCompletionRequest]



def _append_context_to_last_user_message(messages: List[Any], context: str) -> List[Any]:
    """Append app-generated context to the final user message in a transcript."""
    context_text = str(context or "").strip()
    if not context_text:
        return messages

    updated_messages = list(messages)
    for idx in range(len(updated_messages) - 1, -1, -1):
        message = updated_messages[idx]
        role = getattr(message, "role", None)
        if role is None and isinstance(message, dict):
            role = message.get("role")
        if str(role or "").strip().lower() != "user":
            continue

        content = getattr(message, "content", None)
        if content is None and isinstance(message, dict):
            content = message.get("content", "")
        new_content = f"{str(content or '').rstrip()}\n\n{context_text}".strip()

        model_copy = getattr(message, "model_copy", None)
        if callable(model_copy):
            updated_messages[idx] = model_copy(update={"content": new_content})
        elif isinstance(message, dict):
            copied = dict(message)
            copied["content"] = new_content
            updated_messages[idx] = copied
        else:
            updated_messages[idx] = {"role": role or "user", "content": new_content}
        return updated_messages

    updated_messages.append(Message(role="user", content=context_text))
    return updated_messages


def _normalize_text_completion_prompt(prompt: CompletionPromptInput) -> str:
    if isinstance(prompt, str):
        return prompt

    if not isinstance(prompt, list):
        raise HTTPException(status_code=422, detail="`prompt` must be a string or a list of strings.")

    if not prompt:
        raise HTTPException(status_code=422, detail="`prompt` must not be empty.")

    for item in prompt:
        if not isinstance(item, str):
            raise HTTPException(
                status_code=422,
                detail="Only string prompts are currently supported for `/v1/completions`.",
            )

    if len(prompt) > 1:
        raise HTTPException(
            status_code=400,
            detail="Only a single prompt is currently supported for `/v1/completions`.",
        )

    return prompt[0]


def _normalize_usage_object(usage: Any) -> dict[str, Any]:
    if isinstance(usage, dict):
        usage_obj = dict(usage)
        try:
            usage_obj["prompt_tokens"] = int(usage_obj.get("prompt_tokens") or 0)
        except Exception:
            usage_obj["prompt_tokens"] = 0
        try:
            usage_obj["completion_tokens"] = int(usage_obj.get("completion_tokens") or 0)
        except Exception:
            usage_obj["completion_tokens"] = 0
        try:
            usage_obj["total_tokens"] = int(usage_obj.get("total_tokens") or 0)
        except Exception:
            usage_obj["total_tokens"] = usage_obj["prompt_tokens"] + usage_obj["completion_tokens"]
        return usage_obj

    return {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    }


def _make_text_completion_sse_chunk(parsed: dict, *, default_model: str) -> str | None:
    if "error" in parsed:
        return f"data: {json.dumps(parsed)}\n\n"

    choices = parsed.get("choices")
    if not isinstance(choices, list) or not choices:
        return None

    choice0 = choices[0] if isinstance(choices[0], dict) else {}
    try:
        index = int(choice0.get("index") or 0)
    except Exception:
        index = 0

    text = ""
    delta = choice0.get("delta")
    if isinstance(delta, dict):
        delta_content = delta.get("content")
        if isinstance(delta_content, str):
            text = delta_content

    if not text:
        message = choice0.get("message")
        if isinstance(message, dict):
            message_content = message.get("content")
            if isinstance(message_content, str):
                text = message_content

    finish_reason = choice0.get("finish_reason")
    created = parsed.get("created")
    try:
        created = int(created or 0)
    except Exception:
        created = 0
    if created <= 0:
        created = int(time.time())

    completion_chunk = {
        "id": "cmpl-custom",
        "object": "text_completion",
        "created": created,
        "model": str(parsed.get("model") or default_model or ""),
        "choices": [
            {
                "text": text,
                "index": index,
                "logprobs": None,
                "finish_reason": finish_reason,
            }
        ],
    }
    return f"data: {json.dumps(completion_chunk)}\n\n"

@dataclass
class QueueEntry:
    id: str
    queued_at: float
    request: QueuedRequest
    request_type: RequestType
    target_provider: DriverProvider
    response_queue: asyncio.Queue
    abort_event: asyncio.Event
    target_slot_id: str = ""
    target_slot_label: Optional[str] = None
    api_key_name: Optional[str] = None
    vision_attachments: Optional[List[dict[str, Any]]] = None

class RequestQueueFullError(Exception):
    def __init__(self, *, max_size: int, current_size: int):
        super().__init__(f"Request queue is full ({current_size}/{max_size})")
        self.max_size = max_size
        self.current_size = current_size

class RequestQueue:
    def __init__(self, max_size: int = DEFAULT_MAX_REQUEST_QUEUE_SIZE):
        self._items = deque()
        self._condition = asyncio.Condition()
        self._max_size = max(1, int(max_size))
        self._listeners: list[QueueStateListener] = []

    def add_listener(self, listener: QueueStateListener) -> None:
        if listener not in self._listeners:
            self._listeners.append(listener)

    def remove_listener(self, listener: QueueStateListener) -> None:
        try:
            self._listeners.remove(listener)
        except ValueError:
            pass

    def _notify_listeners(self) -> None:
        for listener in list(self._listeners):
            try:
                listener()
            except Exception as exc:
                Logger.debug(f"RequestQueue listener failed: {exc}")

    @property
    def max_size(self) -> int:
        return self._max_size

    @property
    def size(self) -> int:
        return len(self._items)

    async def put(self, item: QueueEntry) -> None:
        async with self._condition:
            current_size = len(self._items)
            if current_size >= self._max_size:
                raise RequestQueueFullError(
                    max_size=self._max_size,
                    current_size=current_size,
                )
            self._items.append(item)
            self._condition.notify(1)
        self._notify_listeners()

    async def get(self) -> QueueEntry:
        async with self._condition:
            while not self._items:
                await self._condition.wait()
            item = self._items.popleft()
        self._notify_listeners()
        return item

    async def wait_for_item(self) -> None:
        async with self._condition:
            while not self._items:
                await self._condition.wait()

    async def get_nowait(self) -> QueueEntry | None:
        async with self._condition:
            if not self._items:
                return None
            item = self._items.popleft()
        self._notify_listeners()
        return item

    async def snapshot(self) -> list[QueueEntry]:
        async with self._condition:
            return list(self._items)

    async def drain(self) -> list[QueueEntry]:
        async with self._condition:
            drained = list(self._items)
            self._items.clear()
        if drained:
            self._notify_listeners()
        return drained

    async def remove_by_id(self, request_id: str) -> QueueEntry | None:
        normalized_id = str(request_id or "").strip()
        if not normalized_id:
            return None

        async with self._condition:
            if not self._items:
                return None

            removed_entry: QueueEntry | None = None
            kept = deque()
            while self._items:
                item = self._items.popleft()
                if removed_entry is None and str(getattr(item, "id", "") or "") == normalized_id:
                    removed_entry = item
                    continue
                kept.append(item)

            self._items = kept
        if removed_entry is not None:
            self._notify_listeners()
        return removed_entry

    async def remove_by_abort_event(self, abort_event: asyncio.Event) -> bool:
        async with self._condition:
            if not self._items:
                return False

            removed = False
            kept = deque()
            while self._items:
                item = self._items.popleft()
                if (not removed) and item.abort_event is abort_event:
                    removed = True
                    continue
                kept.append(item)

            self._items = kept
        if removed:
            self._notify_listeners()
        return removed

class API:
    def __init__(
        self,
        driver: BaseDriver | ParallelDriversManager,
        *,
        remote_actions: RemoteControlActions | None = None,
        vision_attachment_provider: Callable[[], Any] | None = None,
    ):
        self.app = FastAPI()
        # CORSMiddleware must be registered before routes are added so it wraps
        # ALL responses including HTTP errors — required for Janitor AI.
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["*"],
            max_age=600,
        )
        self.driver = driver
        self.vision_attachment_provider = vision_attachment_provider
        self._queue_state_listeners: list[QueueStateListener] = []
        self._request_queue_listener = self._notify_queue_state_changed
        self._drivers_by_provider: dict[DriverProvider, BaseDriver] = self._build_runtime_drivers_map()
        self._execution_slots = self._build_execution_slots()
        self._execution_slots_by_id: dict[str, RuntimeExecutionSlot] = {
            slot.id: slot for slot in self._execution_slots
        }
        self._execution_slots_by_provider: dict[DriverProvider, list[RuntimeExecutionSlot]] = {}
        for slot in self._execution_slots:
            self._execution_slots_by_provider.setdefault(slot.provider, []).append(slot)

        self._request_queues_by_slot_id: dict[str, RequestQueue] = {
            slot.id: RequestQueue() for slot in self._execution_slots
        }
        for queue in self._request_queues_by_slot_id.values():
            queue.add_listener(self._request_queue_listener)

        self._slot_locks = {slot.id: asyncio.Lock() for slot in self._execution_slots}
        self._parallel_request_queue_enabled = (
            is_parallel_request_queue_feature_enabled(getattr(self.driver, "config_manager", None))
            and len(self._execution_slots) >= 2
        )

        self.request_queue = next(iter(self._request_queues_by_slot_id.values()), RequestQueue())
        self.current_entry: Optional[QueueEntry] = None
        self.current_abort_event: asyncio.Event = None
        self.current_entries_by_slot_id: dict[str, QueueEntry] = {}
        self.current_abort_events_by_slot_id: dict[str, asyncio.Event] = {}
        self._slot_last_used_order: dict[str, int] = {}
        self._slot_use_counter = 0
        self._cleanup_tasks = set()
        self.remote_control: RemoteControlWeb | None = None
        if remote_actions is not None:
            self.remote_control = RemoteControlWeb(
                getattr(self.driver, "config_manager", None),
                enforce_ip_whitelist=self._enforce_ip_whitelist,
                actions=remote_actions,
            )
        self.setup_routes()
        if self.remote_control is not None:
            self.remote_control.register_routes(self.app)
        self.start_worker()


    def _build_runtime_drivers_map(self) -> dict[DriverProvider, BaseDriver]:
        if isinstance(self.driver, ParallelDriversManager):
            drivers_by_provider: dict[DriverProvider, BaseDriver] = {}
            for provider, driver in self.driver.iter_drivers():
                if driver is not None:
                    drivers_by_provider.setdefault(provider, driver)
            return drivers_by_provider

        provider = getattr(self.driver, "provider", None)
        effective_provider = provider if isinstance(provider, DriverProvider) else DriverProvider.DEEPSEEK
        return {effective_provider: self.driver}

    def _build_execution_slots(self) -> list[RuntimeExecutionSlot]:
        slots: list[RuntimeExecutionSlot] = []
        slot_counts_by_provider: dict[DriverProvider, int] = {}

        if isinstance(self.driver, ParallelDriversManager):
            driver_entries = self.driver.iter_drivers()
        else:
            driver_entries = list(self._drivers_by_provider.items())

        for provider, driver in driver_entries:
            next_index = slot_counts_by_provider.get(provider, 0) + 1
            slot_counts_by_provider[provider] = next_index

            label = provider.value if next_index == 1 else f"{provider.value} {next_index}"
            slots.append(
                RuntimeExecutionSlot(
                    id=f"{provider.key}:{next_index}",
                    provider=provider,
                    driver=driver,
                    label=label,
                )
            )

        return slots

    def _is_multi_provider_runtime(self) -> bool:
        return len(self._drivers_by_provider) >= 2

    def _get_default_slot(self) -> RuntimeExecutionSlot:
        if self._execution_slots:
            return self._execution_slots[0]
        return RuntimeExecutionSlot(
            id=f"{DriverProvider.DEEPSEEK.key}:1",
            provider=DriverProvider.DEEPSEEK,
            driver=self.driver,
            label=DriverProvider.DEEPSEEK.value,
        )

    def _get_execution_slot(self, slot_id: str) -> RuntimeExecutionSlot:
        slot = self._execution_slots_by_id.get(slot_id)
        if slot is None:
            raise KeyError(f"No execution slot is registered for slot: {slot_id}")
        return slot

    def _get_execution_slots_for_provider(self, provider: DriverProvider) -> list[RuntimeExecutionSlot]:
        return list(self._execution_slots_by_provider.get(provider) or [])

    def _get_request_queue_for_slot(self, slot_id: str) -> RequestQueue:
        queue = self._request_queues_by_slot_id.get(slot_id)
        if queue is None:
            raise KeyError(f"No request queue is registered for slot: {slot_id}")
        return queue

    def _get_driver_for_provider(self, provider: DriverProvider) -> BaseDriver:
        driver = self._drivers_by_provider.get(provider)
        if driver is None:
            raise KeyError(f"No runtime driver is registered for provider: {provider.value}")
        return driver

    def _get_request_queue_for_provider(self, provider: DriverProvider) -> RequestQueue:
        slots = self._get_execution_slots_for_provider(provider)
        if not slots:
            raise KeyError(f"No request queue is registered for provider: {provider.value}")
        return self._get_request_queue_for_slot(slots[0].id)

    def _get_active_loadout_name_for_provider(self, provider: DriverProvider) -> str | None:
        try:
            driver = self._get_driver_for_provider(provider)
        except Exception:
            driver = None

        config_view = getattr(driver, "config_manager", None)
        getter = getattr(config_view, "get_active_loadout_name", None)
        if callable(getter):
            try:
                return getter(runtime=True)
            except Exception:
                pass

        shared_config = getattr(self.driver, "config_manager", None)
        fallback = getattr(shared_config, "get_runtime_active_loadout_name", None)
        if callable(fallback):
            try:
                return fallback(provider)
            except Exception:
                pass

        return None

    def _get_default_provider(self) -> DriverProvider:
        return self._get_default_slot().provider

    def _select_execution_slot_for_provider(self, provider: DriverProvider) -> RuntimeExecutionSlot:
        all_slots = self._get_execution_slots_for_provider(provider)
        if not all_slots:
            raise KeyError(f"No execution slot is registered for provider: {provider.value}")

        slots = [slot for slot in all_slots if bool(getattr(slot.driver, "is_running", False))]
        if not slots:
            raise HTTPException(
                status_code=503,
                detail=(
                    f"No running {provider.value} instance is available. "
                    "Restart services to relaunch this provider."
                ),
            )

        if len(slots) == 1:
            selected = slots[0]
        else:
            def load_for_slot(slot: RuntimeExecutionSlot) -> int:
                queue = self._request_queues_by_slot_id.get(slot.id)
                queued = int(getattr(queue, "size", 0) or 0)
                processing = 1 if slot.id in self.current_entries_by_slot_id else 0
                return queued + processing

            min_load = min(load_for_slot(slot) for slot in slots)
            least_loaded = [slot for slot in slots if load_for_slot(slot) == min_load]
            unused = [slot for slot in least_loaded if slot.id not in self._slot_last_used_order]
            if unused:
                selected = random.choice(unused)
            else:
                oldest_order = min(
                    self._slot_last_used_order.get(slot.id, 0) for slot in least_loaded
                )
                oldest = [
                    slot
                    for slot in least_loaded
                    if self._slot_last_used_order.get(slot.id, 0) == oldest_order
                ]
                selected = random.choice(oldest)

        self._slot_use_counter += 1
        self._slot_last_used_order[selected.id] = self._slot_use_counter
        return selected

    def _resolve_request_provider(
        self, model: Any, messages: Union[str, List[Any]] | None = None
    ) -> DriverProvider:
        if not self._is_multi_provider_runtime():
            return self._get_default_provider()

        cfg = getattr(self.driver, "config_manager", None)
        selected_agent_idx = None

        if cfg:
            # 1. Model match
            normalized_model = str(model or "").strip().lower()
            if normalized_model:
                for idx in (1, 2, 3):
                    m_str = cfg.get_setting("experimental", f"agent{idx}_model")
                    if m_str and normalized_model == str(m_str).strip().lower():
                        selected_agent_idx = idx
                        break

            # 2. Character match
            if selected_agent_idx is None and messages and isinstance(messages, list):
                from drivers.shared_utils import _resolve_display_names
                try:
                    _, char_name = _resolve_display_names(cfg, messages)
                except Exception:
                    char_name = None
                if char_name and char_name != "Character":
                    normalized_char = char_name.strip().lower()
                    for idx in (1, 2, 3):
                        c_str = cfg.get_setting("experimental", f"agent{idx}_characters")
                        chars = [x.strip().lower() for x in str(c_str or "").split(",") if x.strip()]
                        if normalized_char in chars:
                            selected_agent_idx = idx
                            break

            # 3. Standard provider-prefix match
            if selected_agent_idx is None:
                model_provider = resolve_provider_from_model_id(model)
                if model_provider is not None:
                    for idx in (1, 2, 3):
                        p_str = cfg.get_setting("experimental", f"agent{idx}_provider")
                        if DriverProvider.from_setting(p_str) == model_provider:
                            selected_agent_idx = idx
                            break

            # 4. Fallback to Primary Agent
            if selected_agent_idx is None:
                primary_str = cfg.get_setting("experimental", "parallel_primary_agent") or "Agent 1"
                if "1" in primary_str:
                    selected_agent_idx = 1
                elif "2" in primary_str:
                    selected_agent_idx = 2
                elif "3" in primary_str:
                    selected_agent_idx = 3
                else:
                    selected_agent_idx = 1

        provider = None
        if cfg and selected_agent_idx is not None:
            p_str = cfg.get_setting("experimental", f"agent{selected_agent_idx}_provider")
            provider = DriverProvider.from_setting(p_str)

        if provider is None or provider not in self._drivers_by_provider:
            provider = self._get_default_provider()

        return provider

    def _resolve_request_slot(
        self, model: Any, messages: Union[str, List[Any]] | None = None
    ) -> RuntimeExecutionSlot:
        provider = self._resolve_request_provider(model, messages=messages)
        return self._select_execution_slot_for_provider(provider)

    def _resolve_and_rewrite_request_model(
        self, request_model: str, messages: Union[str, List[Any]] | None = None
    ) -> tuple[RuntimeExecutionSlot, str]:
        slot = self._resolve_request_slot(request_model, messages=messages)
        target_provider = slot.provider

        cfg = getattr(self.driver, "config_manager", None)
        new_model = None
        if cfg:
            # Find which Agent was mapped
            normalized_model = str(request_model or "").strip().lower()
            matched_agent_idx = None
            
            # 1. Model match
            for idx in (1, 2, 3):
                m_str = cfg.get_setting("experimental", f"agent{idx}_model")
                if m_str and normalized_model == str(m_str).strip().lower():
                    matched_agent_idx = idx
                    break

            # 2. Character match
            if matched_agent_idx is None and messages and isinstance(messages, list):
                from drivers.shared_utils import _resolve_display_names
                try:
                    _, char_name = _resolve_display_names(cfg, messages)
                except Exception:
                    char_name = None
                if char_name and char_name != "Character":
                    normalized_char = char_name.strip().lower()
                    for idx in (1, 2, 3):
                        c_str = cfg.get_setting("experimental", f"agent{idx}_characters")
                        chars = [x.strip().lower() for x in str(c_str or "").split(",") if x.strip()]
                        if normalized_char in chars:
                            matched_agent_idx = idx
                            break

            # 3. Standard provider-prefix match
            if matched_agent_idx is None:
                model_provider = resolve_provider_from_model_id(request_model)
                if model_provider is not None:
                    for idx in (1, 2, 3):
                        p_str = cfg.get_setting("experimental", f"agent{idx}_provider")
                        if DriverProvider.from_setting(p_str) == model_provider:
                            matched_agent_idx = idx
                            break

            # 4. Fallback to Primary Agent
            if matched_agent_idx is None:
                primary_str = cfg.get_setting("experimental", "parallel_primary_agent") or "Agent 1"
                if "1" in primary_str:
                    matched_agent_idx = 1
                elif "2" in primary_str:
                    matched_agent_idx = 2
                elif "3" in primary_str:
                    matched_agent_idx = 3
                else:
                    matched_agent_idx = 1

            if matched_agent_idx is not None:
                m_str = cfg.get_setting("experimental", f"agent{matched_agent_idx}_model")
                if m_str:
                    p_str = cfg.get_setting("experimental", f"agent{matched_agent_idx}_provider")
                    agent_prov = DriverProvider.from_setting(p_str)
                    if agent_prov == target_provider and is_supported_model_id(target_provider, m_str, cfg):
                        new_model = str(m_str).strip()

        # If no agent-specific model ID mapped or supported, map to first supported legacy ID
        if not new_model or not is_supported_model_id(target_provider, new_model, cfg):
            supported_ids = get_model_ids_for_provider(
                target_provider,
                cfg,
                force_legacy=self._is_multi_provider_runtime(),
            )
            if supported_ids:
                new_model = supported_ids[0]

        if not new_model:
            new_model = request_model

        return slot, new_model

    def _ensure_supported_model_id(self, model: Any, provider: DriverProvider) -> None:
        normalized = str(model or "").strip()
        cfg = getattr(self.driver, "config_manager", None)
        if is_supported_model_id(provider, normalized, cfg):
            return

        supported_ids = get_model_ids_for_provider(
            provider,
            cfg,
            force_legacy=self._is_multi_provider_runtime(),
        )
        detail = (
            f"Unsupported model `{normalized or '<empty>'}` for provider `{provider.value}`. "
            f"Supported IDs: {', '.join(f'`{model_id}`' for model_id in supported_ids)}."
        )
        if (not self._is_multi_provider_runtime()) and is_umm_enabled(cfg):
            detail += " Provider-prefixed IDs are also still accepted."
        if provider == DriverProvider.AI_STUDIO:
            detail += (
                " Google AI Studio also accepts legacy IDs with Thinking Level suffixes like "
                "`aistudio-auto-high` or `aistudio-auto-r4`."
            )

        raise HTTPException(status_code=400, detail=detail)

    def _find_processing_slot_id_for_abort_event(
        self, abort_event: asyncio.Event | None
    ) -> str | None:
        if abort_event is None:
            return None

        for slot_id, current_abort_event in self.current_abort_events_by_slot_id.items():
            if current_abort_event is abort_event:
                return slot_id

        return None

    def _find_processing_provider_for_abort_event(
        self, abort_event: asyncio.Event | None
    ) -> DriverProvider | None:
        slot_id = self._find_processing_slot_id_for_abort_event(abort_event)
        if slot_id is None:
            return None

        try:
            return self._get_execution_slot(slot_id).provider
        except Exception:
            return None

    def _request_abort_for_abort_event(self, abort_event: asyncio.Event | None) -> None:
        slot_id = self._find_processing_slot_id_for_abort_event(abort_event)
        if slot_id is None:
            return

        try:
            self._get_execution_slot(slot_id).driver.request_abort()
        except Exception:
            pass

    async def _remove_queued_request_by_abort_event(self, abort_event: asyncio.Event) -> bool:
        for queue in self._request_queues_by_slot_id.values():
            try:
                removed = await queue.remove_by_abort_event(abort_event)
            except Exception:
                removed = False
            if removed:
                return True

        return False

    async def snapshot_requests(self) -> list[tuple[str, QueueEntry]]:
        entries: list[tuple[str, QueueEntry]] = []

        for slot in self._execution_slots:
            current = self.current_entries_by_slot_id.get(slot.id)
            if current is not None:
                current_status = "cancelled" if current.abort_event.is_set() else "processing"
                entries.append((current_status, current))

        for slot in self._execution_slots:
            queue = self._get_request_queue_for_slot(slot.id)
            queued = await queue.snapshot()
            for entry in queued:
                status = "cancelled" if entry.abort_event.is_set() else "pending"
                entries.append((status, entry))

        def _sort_key(item: tuple[str, QueueEntry]) -> tuple[int, float, str]:
            status, entry = item
            status_order = 0 if status in {"processing", "cancelled"} else 1
            queued_at = float(getattr(entry, "queued_at", 0.0) or 0.0)
            entry_id = str(getattr(entry, "id", "") or "")
            return (status_order, queued_at, entry_id)

        return sorted(entries, key=_sort_key)

    def add_queue_state_listener(self, listener: QueueStateListener) -> None:
        if listener not in self._queue_state_listeners:
            self._queue_state_listeners.append(listener)

    def remove_queue_state_listener(self, listener: QueueStateListener) -> None:
        try:
            self._queue_state_listeners.remove(listener)
        except ValueError:
            pass

    def _notify_queue_state_changed(self) -> None:
        for listener in list(self._queue_state_listeners):
            try:
                listener()
            except Exception as exc:
                Logger.debug(f"Queue state listener failed: {exc}")

    async def _close_entry_with_message(self, entry: QueueEntry, message: str) -> None:
        abort_event = getattr(entry, "abort_event", None)
        if abort_event is not None:
            try:
                abort_event.set()
            except Exception:
                pass

        try:
            await entry.response_queue.put(_make_openai_error_sse_chunk(message))
        except Exception:
            pass

        try:
            await entry.response_queue.put(None)
        except Exception:
            pass

    async def abort_current_request(self, reason: str | None = None) -> bool:
        current_slot_ids = list(self.current_entries_by_slot_id.keys())
        if not current_slot_ids:
            return False

        message = (reason or "Request aborted.").strip() or "Request aborted."
        aborted_any = False

        for slot_id in current_slot_ids:
            aborted = await self.abort_current_request_for_slot(slot_id, reason=message)
            aborted_any = aborted_any or aborted

        return aborted_any

    async def abort_current_request_for_provider(
        self,
        provider: DriverProvider,
        reason: str | None = None,
    ) -> bool:
        message = (reason or "Request aborted.").strip() or "Request aborted."
        aborted_any = False

        for slot in self._get_execution_slots_for_provider(provider):
            aborted = await self.abort_current_request_for_slot(slot.id, reason=message)
            aborted_any = aborted_any or aborted

        return aborted_any

    async def abort_current_request_for_slot(
        self,
        slot_id: str,
        reason: str | None = None,
    ) -> bool:
        entry = self.current_entries_by_slot_id.get(slot_id)
        if entry is None:
            return False

        message = (reason or "Request aborted.").strip() or "Request aborted."
        abort_event = getattr(entry, "abort_event", None)
        if abort_event is not None:
            try:
                abort_event.set()
            except Exception:
                pass

        try:
            self._get_execution_slot(slot_id).driver.request_abort()
        except Exception:
            pass

        await self._close_entry_with_message(entry, message)
        self._notify_queue_state_changed()
        return True

    async def cancel_request(self, request_id: str, reason: str | None = None) -> bool:
        normalized_id = str(request_id or "").strip()
        if not normalized_id:
            return False

        message = (reason or "Request cancelled.").strip() or "Request cancelled."

        for slot_id, entry in list(self.current_entries_by_slot_id.items()):
            if str(getattr(entry, "id", "") or "") != normalized_id:
                continue
            return await self.abort_current_request_for_slot(slot_id, reason=message)

        for queue in self._request_queues_by_slot_id.values():
            try:
                removed_entry = await queue.remove_by_id(normalized_id)
            except Exception:
                removed_entry = None
            if removed_entry is None:
                continue

            await self._close_entry_with_message(removed_entry, message)
            self._notify_queue_state_changed()
            return True

        return False

    async def cancel_queued_requests(self, reason: str | None = None) -> int:
        message = (reason or "Request cancelled.").strip() or "Request cancelled."

        cancelled = 0
        for queue in self._request_queues_by_slot_id.values():
            try:
                entries = await queue.drain()
            except Exception:
                entries = []

            for entry in entries:
                await self._close_entry_with_message(entry, message)
                cancelled += 1

        return cancelled

    def is_provider_processing(self, provider: DriverProvider) -> bool:
        for slot in self._get_execution_slots_for_provider(provider):
            if slot.id in self.current_entries_by_slot_id:
                return True
        return False

    async def cancel_queued_requests_for_provider(
        self,
        provider: DriverProvider,
        reason: str | None = None,
    ) -> int:
        message = (reason or "Request cancelled.").strip() or "Request cancelled."
        cancelled = 0

        for slot in self._get_execution_slots_for_provider(provider):
            queue = self._get_request_queue_for_slot(slot.id)
            try:
                entries = await queue.drain()
            except Exception:
                entries = []

            for entry in entries:
                await self._close_entry_with_message(entry, message)
                cancelled += 1

        if cancelled:
            self._notify_queue_state_changed()
        return cancelled

    def _authenticate_request(self, raw_request: Request) -> Optional[str]:
        cfg = getattr(self.driver, "config_manager", None)
        if not cfg or not cfg.get_setting("network_settings", "use_api_keys"):
            return None

        auth_header = raw_request.headers.get("Authorization") or ""
        if not auth_header.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="Missing API key")

        token = auth_header.split(" ", 1)[1].strip()
        pairs = cfg.get_setting("network_settings", "api_keys") or []

        matched_name = None
        for p in pairs:
            name = ""
            key_val = ""
            if isinstance(p, dict):
                name = str(p.get("name", ""))
                key_val = str(p.get("key", ""))
            elif isinstance(p, (list, tuple)) and len(p) >= 2:
                name = str(p[0])
                key_val = str(p[1])

            if key_val and token == key_val:
                matched_name = name or "Unnamed"
                break

        if not matched_name:
            raise HTTPException(status_code=401, detail="Invalid API key")

        Logger.info(f"Authenticated request using API key: {matched_name}")
        return matched_name

    def _enforce_ip_whitelist(self, raw_request: Request) -> Optional[str]:
        cfg = getattr(self.driver, "config_manager", None)
        if not cfg or not cfg.get_setting("network_settings", "use_ip_whitelist"):
            return None

        client = getattr(raw_request, "client", None)
        client_host = str(getattr(client, "host", "") or "").strip()
        if not client_host:
            Logger.warning("Blocked request: could not determine client IP while IP whitelist is enabled.")
            raise HTTPException(status_code=403, detail="Client IP not allowed")

        allowed_ips = cfg.get_setting("network_settings", "ip_whitelist") or []
        if not is_ip_address_allowed(client_host, allowed_ips):
            Logger.warning(f"Blocked request from IP {client_host}: not in whitelist.")
            raise HTTPException(status_code=403, detail="Client IP not allowed")

        return client_host

    def _authorize_request(self, raw_request: Request) -> Optional[str]:
        self._enforce_ip_whitelist(raw_request)
        return self._authenticate_request(raw_request)

    def setup_routes(self):
        @self.app.get("/deeplore/graph/data")
        async def deeplore_graph_data():
            from utils.deeplore_pipeline import DeepLorePipeline
            cfg = getattr(self.driver, "config_manager", None)
            if cfg:
                await DeepLorePipeline.refresh_index(cfg)
                
            vault_index = DeepLorePipeline._vault_index
            if not vault_index:
                return {"nodes": [], "edges": []}
                
            nodes = []
            title_to_idx = {}
            for idx, entry in enumerate(vault_index):
                title_to_idx[entry["title"].lower()] = idx
                nodes.append({
                    "id": idx,
                    "title": entry["title"],
                    "type": "constant" if entry["constant"] else "seed" if entry["seed"] else "bootstrap" if entry["bootstrap"] else "regular",
                    "priority": entry["priority"],
                    "tokenEstimate": entry["tokenEstimate"],
                    "keys": entry["keys"],
                    "content": entry["content"]
                })
                
            edges = []
            edge_set = set()
            def add_edge(from_idx, to_idx, edge_type):
                edge_key = f"{min(from_idx, to_idx)},{max(from_idx, to_idx)},{edge_type}"
                if edge_key not in edge_set:
                    edge_set.add(edge_key)
                    edges.append({
                        "from": from_idx,
                        "to": to_idx,
                        "type": edge_type
                    })
                    
            for idx, entry in enumerate(vault_index):
                for link in entry.get("links", []):
                    target_idx = title_to_idx.get(link.lower())
                    if target_idx is not None and target_idx != idx:
                        add_edge(idx, target_idx, "link")
                for req in entry.get("requires", []):
                    target_idx = title_to_idx.get(req.lower())
                    if target_idx is not None and target_idx != idx:
                        add_edge(idx, target_idx, "requires")
                for excl in entry.get("excludes", []):
                    target_idx = title_to_idx.get(excl.lower())
                    if target_idx is not None and target_idx != idx:
                        add_edge(idx, target_idx, "excludes")
                for cascade in entry.get("cascadeLinks", []):
                    target_idx = title_to_idx.get(cascade.lower())
                    if target_idx is not None and target_idx != idx:
                        add_edge(idx, target_idx, "cascade")
                        
            return {"nodes": nodes, "edges": edges}

        @self.app.get("/deeplore/graph/ui")
        async def deeplore_graph_ui():
            html_path = "/Users/shubhampund/intense-rp-next v2/ui/assets/deeplore/graph.html"
            try:
                with open(html_path, "r", encoding="utf-8") as f:
                    content = f.read()
                return Response(content=content, media_type="text/html")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to read graph HTML: {e}")

        @self.app.get("/deeplore/diagnostics/export")
        async def export_deeplore_diagnostics():
            from utils.deeplore_diagnostics import DeepLoreDiagnostics
            cfg = getattr(self.driver, "config_manager", None)
            logs = DeepLoreDiagnostics.get_scrubbed_logs(cfg)
            return {"logs": logs}

        @self.app.get("/deeplore/cartographer/ui")
        async def deeplore_cartographer_ui():
            html_path = "/Users/shubhampund/intense-rp-next v2/ui/assets/deeplore/cartographer.html"
            try:
                with open(html_path, "r", encoding="utf-8") as f:
                    content = f.read()
                return Response(content=content, media_type="text/html")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to read cartographer HTML: {e}")

        @self.app.get("/deeplore/setup-wizard/ui")
        async def deeplore_setup_wizard_ui():
            html_path = "/Users/shubhampund/intense-rp-next v2/ui/assets/deeplore/setup_wizard.html"
            try:
                with open(html_path, "r", encoding="utf-8") as f:
                    content = f.read()
                return Response(content=content, media_type="text/html")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to read setup wizard HTML: {e}")

        @self.app.get("/deeplore/cartographer/data")
        async def deeplore_cartographer_data():
            from utils.deeplore_pipeline import DeepLorePipeline
            from utils.deeplore_notebook import DeepLoreNotebook
            from utils.obsidian_client import ObsidianClient
            
            cfg = getattr(self.driver, "config_manager", None)
            connected = False
            error_msg = ""
            
            if cfg:
                host = str(cfg.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
                port = int(cfg.get_setting("deeplore", "obsidian_port") or 27123)
                api_key = str(cfg.get_setting("deeplore", "obsidian_api_key") or "")
                use_https = bool(cfg.get_setting("deeplore", "obsidian_https"))
                
                try:
                    # Quick 1s timeout ping to prevent hanging
                    res = await asyncio.wait_for(
                        ObsidianClient.test_connection(host, port, api_key, use_https),
                        timeout=1.5
                    )
                    connected = res.get("ok", False)
                    if not connected:
                        error_msg = res.get("error", "Obsidian Local REST API is unreachable.")
                except Exception as e:
                    error_msg = str(e)
                    
            vault_index = DeepLorePipeline._vault_index or []
            avg_tokens = sum(e.get("tokenEstimate", 0) for e in vault_index) / len(vault_index) if vault_index else 0
            
            timers_list = []
            librarian_gaps = []
            ai_notebook = ""
            author_notebook = ""
            scribe_history = []
            
            if cfg:
                author_notebook = cfg.get_setting("deeplore", "author_notebook") or ""
                try:
                    db_state = DeepLoreNotebook.load_notes(cfg)
                    # Gaps
                    librarian_gaps = db_state.get("librarian_gaps", [])
                    # Scribe history
                    scribe_history = db_state.get("scribe_history", [])
                    # Timers and active AI notes
                    trackers = db_state.get("session_trackers", {})
                    if trackers:
                        latest_session_key = max(trackers.keys(), key=lambda k: trackers[k].get("generation_count", 0))
                        session_data = trackers[latest_session_key]
                        
                        cooldown_tracker = session_data.get("cooldown_tracker", {})
                        for tk, rem in cooldown_tracker.items():
                            timers_list.append({
                                "title": tk.split(":")[-1],
                                "type": "cooldown",
                                "remaining": rem
                            })
                            
                        # Active AI Notepad notes
                        last_messages = getattr(self, "_last_chat_messages", [])
                        if last_messages:
                            ai_notebook = DeepLoreNotebook.get_active_notes(cfg, last_messages)
                except Exception as db_err:
                    Logger.warning(f"[DeepLore API] Error reading database state: {db_err}")
                    
            trace = DeepLorePipeline._last_trace or {}
            
            # Extract DeepLore settings configuration state
            settings_dict = {}
            if cfg:
                for f_key in [
                    "enabled", "obsidian_host", "obsidian_port", "obsidian_api_key", "obsidian_https",
                    "lorebook_tag", "scan_depth", "max_budget_tokens", "cooldown_limit", "search_mode",
                    "similarity_threshold", "global_cooldown", "injection_template", "injection_role",
                    "injection_depth", "emma_enabled", "scribe_enabled", "scribe_interval",
                    "scribe_note_path", "notebook_enabled", "notebook_mode", "author_notebook",
                    "auto_suggest_enabled", "auto_suggest_interval", "reinjection_cooldown",
                    "decay_enabled", "decay_boost_threshold", "strip_lookback_depth",
                    "multi_vault_conflict_resolution", "new_chat_threshold", "recursive_scan",
                    "max_recursion_steps", "character_context_scan", "fuzzy_search_enabled",
                    "fuzzy_search_min_score", "keyword_occurrence_weighting", "field_definitions_path"
                ]:
                    settings_dict[f_key] = cfg.get_setting("deeplore", f_key)

            return {
                "status": {
                    "connected": connected,
                    "error": error_msg,
                    "index_size": len(vault_index),
                    "search_mode": str(cfg.get_setting("deeplore", "search_mode") or "hybrid") if cfg else "hybrid",
                    "budget_tokens_used": trace.get("totalTokens", 0),
                    "budget_tokens_max": int(cfg.get_setting("deeplore", "max_budget_tokens") or 2048) if cfg else 2048,
                    "entries_injected": len(trace.get("injected", [])),
                    "entries_max": int(cfg.get_setting("deeplore", "scan_depth") or 4) if cfg else 4,
                    "average_tokens": int(avg_tokens),
                    "embeddings_loaded": len(DeepLorePipeline._note_embeddings) > 0 if DeepLorePipeline._note_embeddings else False,
                    "bm25_loaded": DeepLorePipeline._bm25_index is not None
                },
                "session_stats": {
                    "calls": DeepLorePipeline._session_calls,
                    "cache_hits": DeepLorePipeline._session_cache_hits,
                    "tokens": DeepLorePipeline._session_tokens
                },
                "injected_sources": trace.get("injected", []),
                "last_trace": trace,
                "vault_index": vault_index,
                "gating": {
                    "folders": DeepLorePipeline._active_folders,
                    "fields": DeepLorePipeline._active_fields,
                    "definitions": DeepLorePipeline._field_definitions
                },
                "timers": timers_list,
                "notebooks": {
                    "author": author_notebook,
                    "ai": ai_notebook
                },
                "scribe_history": scribe_history,
                "librarian_gaps": librarian_gaps,
                "settings": settings_dict
            }

        @self.app.post("/deeplore/cartographer/action")
        async def deeplore_cartographer_action(request: Request):
            from utils.deeplore_pipeline import DeepLorePipeline
            from utils.deeplore_notebook import DeepLoreNotebook
            
            cfg = getattr(self.driver, "config_manager", None)
            if not cfg:
                raise HTTPException(status_code=500, detail="Config manager unavailable")
                
            body = await request.json()
            action = body.get("action")
            
            if action == "refresh":
                await DeepLorePipeline.refresh_index(cfg, force=True)
                return {"ok": True, "message": f"Successfully re-scanned {len(DeepLorePipeline._vault_index)} entries."}
                
            elif action == "reroll":
                # Clear all cooldown and injection history trackers
                try:
                    db_state = DeepLoreNotebook.load_notes(cfg)
                    trackers = db_state.get("session_trackers", {})
                    for sk in list(trackers.keys()):
                        trackers[sk]["cooldown_tracker"] = {}
                        trackers[sk]["injection_history"] = {}
                        trackers[sk]["consecutive_injections"] = {}
                        trackers[sk]["decay_tracker"] = {}
                        trackers[sk]["injection_log"] = []
                    DeepLoreNotebook.save_notes(cfg, db_state)
                    DeepLorePipeline._cooldown_history = {}
                    DeepLorePipeline._last_trace = {}
                except Exception as e:
                    raise HTTPException(status_code=500, detail=f"Failed to clear trackers: {e}")
                return {"ok": True, "message": "Lore history and cooldowns cleared successfully."}
                
            elif action == "scribe":
                from agents.deeplore_scribe import DeepLoreScribeAgent
                last_messages = getattr(self, "_last_chat_messages", [])
                if not last_messages:
                    raise HTTPException(status_code=400, detail="No active chat history to scribe.")
                
                # Format assistant text
                assistant_text = ""
                for msg in reversed(last_messages):
                    role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
                    if str(role).lower() == "assistant":
                        assistant_text = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
                        break
                        
                asyncio.create_task(DeepLoreScribeAgent.run_scribe_summary(
                    self.driver,
                    last_messages[:-1],
                    assistant_text,
                    cfg,
                    force=True
                ))
                return {"ok": True, "message": "Background Session Scribe triggered successfully."}
                
            elif action == "skip_librarian":
                # Skip Emma Librarian for the next turn
                # Store this in a transient variable in API or config
                self._skip_librarian_next_turn = True
                return {"ok": True, "message": "Emma Librarian tools will be skipped for the next generation."}
                
            elif action == "save_config":
                settings = body.get("settings", {})
                for k, v in settings.items():
                    if v == "true" or v is True:
                        v = True
                    elif v == "false" or v is False:
                        v = False
                    elif isinstance(v, str) and v.isdigit():
                        v = int(v)
                    cfg.set_setting("deeplore", k, v)
                cfg.save_settings()
                return {"ok": True, "message": "DeepLore configurations saved successfully."}
                
            elif action == "create_helpers":
                from utils.obsidian_client import ObsidianClient
                host = str(cfg.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
                port = int(cfg.get_setting("deeplore", "obsidian_port") or 27123)
                api_key = str(cfg.get_setting("deeplore", "obsidian_api_key") or "")
                use_https = bool(cfg.get_setting("deeplore", "obsidian_https"))
                
                fields_path = body.get("fields_path", "DeepLore/field-definitions.yaml")
                fields_yaml = body.get("fields_yaml", "")
                sessions_path = body.get("sessions_path", "Sessions")
                create_fields = body.get("create_fields", False)
                create_sessions = body.get("create_sessions", False)
                
                results = []
                if create_fields and fields_yaml:
                    res = await ObsidianClient.write_note(host, port, api_key, fields_path, fields_yaml, use_https)
                    if res.get("ok"):
                        results.append("Field definitions file created.")
                    else:
                        results.append("Failed to create field definitions: " + res.get("error", "Unknown error"))
                        
                if create_sessions:
                    res = await ObsidianClient.write_note(host, port, api_key, f"{sessions_path}/.placeholder.md", "# Placeholder", use_https)
                    if res.get("ok"):
                        results.append("Sessions folder created.")
                    else:
                        results.append("Failed to create sessions folder: " + res.get("error", "Unknown error"))
                        
                return {"ok": True, "message": "\n".join(results)}
                
            else:
                raise HTTPException(status_code=400, detail=f"Unknown action: {action}")

        @self.app.post("/deeplore/cartographer/gating")
        async def deeplore_cartographer_gating(request: Request):
            from utils.deeplore_pipeline import DeepLorePipeline
            body = await request.json()
            DeepLorePipeline._active_folders = body.get("folders", [])
            DeepLorePipeline._active_fields = body.get("fields", {})
            return {"ok": True, "message": "Gating states updated successfully."}

        @self.app.post("/deeplore/import-wi")
        async def deeplore_import_wi(request: Request):
            from utils.obsidian_client import ObsidianClient
            
            cfg = getattr(self.driver, "config_manager", None)
            if not cfg:
                raise HTTPException(status_code=500, detail="Config manager unavailable")
                
            body = await request.json()
            json_content = body.get("json_content")
            target_folder = body.get("folder", "").strip()
            
            if not json_content:
                raise HTTPException(status_code=400, detail="json_content is required")
                
            try:
                wi_data = json.loads(json_content)
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}")
                
            # SillyTavern exports can be a character V2 card, or a simple World Info book.
            # V2 Character card has: {"data": {"character_book": {"entries": [...]}}}
            # WI export has: {"entries": {...}} or is directly a dictionary of entries.
            entries = []
            if isinstance(wi_data, dict):
                if "data" in wi_data and isinstance(wi_data["data"], dict) and "character_book" in wi_data["data"]:
                    entries = wi_data["data"]["character_book"].get("entries", [])
                elif "entries" in wi_data:
                    entries_val = wi_data["entries"]
                    if isinstance(entries_val, list):
                        entries = entries_val
                    elif isinstance(entries_val, dict):
                        entries = list(entries_val.values())
                else:
                    # Check if it is a list of entries or a direct dictionary of uid -> entry
                    if "uid" in wi_data:
                        entries = [wi_data]
                    else:
                        entries = list(wi_data.values())
            elif isinstance(wi_data, list):
                entries = wi_data
                
            if not entries:
                raise HTTPException(status_code=400, detail="No World Info entries found in JSON structure.")
                
            # Connection configuration
            host = str(cfg.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
            port = int(cfg.get_setting("deeplore", "obsidian_port") or 27123)
            api_key = str(cfg.get_setting("deeplore", "obsidian_api_key") or "")
            use_https = bool(cfg.get_setting("deeplore", "obsidian_https"))
            lorebook_tag = str(cfg.get_setting("deeplore", "lorebook_tag") or "lorebook")
            
            import re
            import yaml
            import time
            
            def convert_wi_entry(wi_entry: dict, tag: str) -> tuple[str, str]:
                keys = wi_entry.get("key") or []
                if isinstance(keys, str):
                    keys = [k.strip() for k in keys.split(",") if k.strip()]
                
                title = wi_entry.get("comment") or (", ".join(keys[:3]) if keys else None) or f"Entry_{wi_entry.get('uid', int(time.time()))}"
                title = title.replace("\r", " ").replace("\n", " ").strip()
                safe_title = re.sub(r'[<>:"/\\|?*]', '_', title)
                safe_title = re.sub(r'\s+', ' ', safe_title).strip()
                if not safe_title:
                    safe_title = "Untitled"
                    
                position_map = {0: "after", 1: "before", 2: "before", 3: "after", 4: "in_chat"}
                st_pos = wi_entry.get("position", 4)
                try:
                    st_pos_int = int(st_pos)
                except (ValueError, TypeError):
                    st_pos_int = 4
                position = position_map.get(st_pos_int, "in_chat")
                
                fm = {
                    "type": "lore",
                    "status": "active",
                    "priority": max(0, min(100, int(wi_entry.get("order", 50)))),
                    "tags": [tag]
                }
                if wi_entry.get("constant"):
                    fm["tags"].append("lorebook-always")
                if keys:
                    fm["keys"] = keys
                    
                sec_keys = wi_entry.get("keysecondary") or []
                if isinstance(sec_keys, str):
                    sec_keys = [k.strip() for k in sec_keys.split(",") if k.strip()]
                if sec_keys:
                    fm["refine_keys"] = sec_keys
                    
                fm["position"] = position
                if wi_entry.get("depth") is not None:
                    fm["depth"] = int(wi_entry["depth"])
                if wi_entry.get("probability") is not None and int(wi_entry["probability"]) < 100:
                    fm["probability"] = float(wi_entry["probability"]) / 100.0
                if wi_entry.get("scanDepth") is not None:
                    fm["scanDepth"] = int(wi_entry["scanDepth"])
                    
                yaml_str = yaml.dump(fm, default_flow_style=False).strip()
                from utils.vault_scanner import VaultScanner
                content = wi_entry.get("content", "")
                content = content.replace("---", "- - -")
                content = re.sub(r"%%deeplore-exclude%%[\s\S]*?%%/deeplore-exclude%%", "", content)
                content = VaultScanner.strip_obsidian_syntax(content)
                
                full_content = f"---\n{yaml_str}\n---\n\n# {title}\n\n{content}"
                return f"{safe_title}.md", full_content
                
            success_count = 0
            failures = []
            
            for wi_entry in entries:
                if not isinstance(wi_entry, dict):
                    continue
                try:
                    filename, file_content = convert_wi_entry(wi_entry, lorebook_tag)
                    if target_folder:
                        path = f"{target_folder}/{filename}"
                    else:
                        path = filename
                        
                    res = await ObsidianClient.write_note(
                        host=host,
                        port=port,
                        api_key=api_key,
                        filename=path,
                        content=file_content,
                        use_https=use_https
                    )
                    if res.get("ok"):
                        success_count += 1
                    else:
                        failures.append(f"'{filename}': {res.get('error')}")
                except Exception as e:
                    failures.append(f"Entry conversion failed: {e}")
                    
            return {
                "ok": len(failures) == 0,
                "imported": success_count,
                "failed": len(failures),
                "errors": failures
            }

        @self.app.post("/deeplore/obsidian/open")
        async def deeplore_obsidian_open(request: Request):
            cfg = getattr(self.driver, "config_manager", None)
            if not cfg:
                raise HTTPException(status_code=500, detail="Config manager not initialized.")
                
            body = await request.json()
            filename = body.get("filename")
            if not filename:
                raise HTTPException(status_code=400, detail="Missing filename parameter.")
                
            host = str(cfg.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
            port = int(cfg.get_setting("deeplore", "obsidian_port") or 27123)
            api_key = str(cfg.get_setting("deeplore", "obsidian_api_key") or "")
            use_https = bool(cfg.get_setting("deeplore", "obsidian_https"))
            
            from utils.obsidian_client import ObsidianClient
            try:
                encoded_path = ObsidianClient.encode_vault_path(filename)
                status, text = await ObsidianClient.obsidian_fetch(
                    host=host,
                    port=port,
                    api_key=api_key,
                    path=f"/open/{encoded_path}",
                    use_https=use_https,
                    method="POST"
                )
                if status == 200:
                    return {"ok": True}
                else:
                    return {"ok": False, "error": f"Obsidian API returned HTTP {status}: {text}"}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        @self.app.post("/deeplore/librarian/edit")
        async def deeplore_librarian_edit(request: Request):
            body = await request.json()
            gap_data = {
                "id": body.get("id", ""),
                "title": body.get("title", ""),
                "keys": body.get("keys", []),
                "content": body.get("content", ""),
                "summary": body.get("summary", "")
            }
            callback = getattr(self, "librarian_edit_callback", None)
            if callback:
                # Trigger dialog in Qt thread asynchronously
                callback(gap_data)
                return {"ok": True, "message": "Emma dialog launched successfully."}
            else:
                raise HTTPException(status_code=501, detail="Librarian edit callback is not registered by desktop UI.")

        @self.app.post("/deeplore/librarian/action")
        async def deeplore_librarian_action(request: Request):
            from utils.deeplore_notebook import DeepLoreNotebook
            cfg = getattr(self.driver, "config_manager", None)
            if not cfg:
                raise HTTPException(status_code=500, detail="Config manager unavailable")
                
            body = await request.json()
            action = body.get("action")
            gap_ids = body.get("ids", [])
            
            if not gap_ids:
                raise HTTPException(status_code=400, detail="No gap IDs provided")
                
            try:
                db_state = DeepLoreNotebook.load_notes(cfg)
                gaps = db_state.setdefault("librarian_gaps", [])
                
                if action == "done":
                    # Mark status as written
                    for g in gaps:
                        if g.get("id") in gap_ids:
                            g["status"] = "written"
                elif action == "remove":
                    # Delete from list completely
                    db_state["librarian_gaps"] = [g for g in gaps if g.get("id") not in gap_ids]
                else:
                    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")
                    
                DeepLoreNotebook.save_notes(cfg, db_state)
                return {"ok": True, "message": f"Action {action} processed successfully for {len(gap_ids)} gaps."}
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to apply action: {e}")

        @self.app.get("/v1/models")
        async def list_models(raw_request: Request):
            self._authorize_request(raw_request)

            cfg = getattr(self.driver, "config_manager", None)
            runtime_providers = list(self._drivers_by_provider.keys()) or [DriverProvider.DEEPSEEK]

            if self._is_multi_provider_runtime():
                model_data = []
                for provider, model_id in get_model_ids_for_providers(
                    runtime_providers,
                    cfg,
                    force_legacy=True,
                ):
                    model_data.extend(
                        build_openai_model_list(
                            [model_id],
                            owned_by=get_owned_by_for_provider(provider),
                        )
                    )
                return {
                    "object": "list",
                    "data": model_data,
                }

            effective_provider = runtime_providers[0]
            model_ids = get_model_ids_for_provider(effective_provider, cfg)

            return {
                "object": "list",
                "data": build_openai_model_list(
                    model_ids,
                    owned_by=get_owned_by_for_provider(effective_provider),
                ),
            }

        @self.app.post("/v1/embeddings")
        async def create_embeddings(request: EmbeddingRequest, raw_request: Request):
            self._authorize_request(raw_request)
            
            from utils.embeddings_engine import EmbeddingsEngine
            try:
                # Support single string or list of strings
                vectors = EmbeddingsEngine.get_embeddings(request.input)
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Local embedding generation failed: {e}")
            
            data = []
            for idx, vec in enumerate(vectors):
                data.append({
                    "object": "embedding",
                    "index": idx,
                    "embedding": vec
                })
            
            return {
                "object": "list",
                "data": data,
                "model": request.model,
                "usage": {
                    "prompt_tokens": 0,
                    "total_tokens": 0
                }
            }

        @self.app.post("/v1/chat/completions")
        async def chat_completions(request: ChatCompletionRequest, raw_request: Request):
            # Optional API key authentication (Bearer token)
            api_key_name = self._authorize_request(raw_request)

            if not self.driver.is_running:
                raise HTTPException(status_code=503, detail="Driver is not running")



            # --- AUTONOMOUS MAS INJECTION ---
            cfg = getattr(self.driver, "config_manager", None)
            mas_enabled = cfg.get_setting("experimental", "autonomous_director_mode") if cfg else False
            if mas_enabled:
                mas_string = cfg.get_setting("experimental", "director_agents")
                from mas_orchestrator import parse_agents_from_string, stateful_mas_generator
                agents_data = parse_agents_from_string(mas_string)
                if agents_data:
                    Logger.info(f"[MAS] Starting Autonomous Loop with Agents: {agents_data}")
                    return StreamingResponse(
                        stateful_mas_generator(
                            [msg.model_dump() for msg in request.messages],
                            agents_data,
                            api_server=self
                        ),
                        media_type="text/event-stream"
                    )
            # --------------------------------

            # --- DEEPLORE CONTEXT INJECTION ---
            self._last_chat_messages = request.messages
            if cfg and cfg.get_setting("deeplore", "enabled"):
                try:
                    from utils.deeplore_pipeline import DeepLorePipeline
                    chat_messages_dicts = [
                        {"role": m.role, "content": m.content}
                        for m in request.messages
                    ]
                    active_driver = None
                    try:
                        target_slot = self._resolve_request_slot(request.model, messages=request.messages)
                        target_provider = target_slot.provider
                        active_driver = self._get_driver_for_provider(target_provider)
                    except Exception as drv_err:
                        Logger.warning(f"[DeepLore] Could not resolve active driver for lore selection: {drv_err}")

                    chat_metadata = {}
                    if hasattr(request, "chat_metadata"):
                        chat_metadata = getattr(request, "chat_metadata") or {}
                    elif request.model_extra and "chat_metadata" in request.model_extra:
                        chat_metadata = request.model_extra["chat_metadata"] or {}

                    lore_context, outlet_blocks = await DeepLorePipeline.select_lore(
                        chat_messages_dicts,
                        cfg,
                        driver=active_driver,
                        chat_metadata=chat_metadata
                    )
                    
                    unreplaced_outlets = []
                    modified_messages = list(request.messages)
                    
                    if outlet_blocks:
                        for name, val in outlet_blocks.items():
                            tag = f"{{{{outlet::{name}}}}}"
                            tag_replaced = False
                            for i, msg in enumerate(modified_messages):
                                if msg.content and tag in msg.content:
                                    modified_messages[i] = Message(
                                        role=msg.role,
                                        content=msg.content.replace(tag, val),
                                        name=msg.name
                                    )
                                    tag_replaced = True
                            if not tag_replaced:
                                unreplaced_outlets.append(val)
                    
                    from utils.deeplore_notebook import DeepLoreNotebook
                    notebook_context = DeepLoreNotebook.get_injected_notebook_context(cfg, request.messages)
                    
                    combined_context = []
                    if lore_context:
                        combined_context.append(lore_context)
                    if unreplaced_outlets:
                        combined_context.extend(unreplaced_outlets)
                    if notebook_context:
                        combined_context.append(notebook_context)
                        
                    if combined_context:
                        combined_str = "\n\n".join(combined_context)
                        Logger.info(f"[DeepLore] Injecting lore/notebook context into prompt...")
                        
                        inj_role = str(cfg.get_setting("deeplore", "injection_role") or "system").lower()
                        if inj_role not in ["system", "user", "assistant"]:
                            inj_role = "system"
                        inj_depth = int(cfg.get_setting("deeplore", "injection_depth") or 4)
                        
                        if inj_role == "system" and inj_depth == 0:
                            system_msg_idx = next((i for i, m in enumerate(modified_messages) if m.role == "system"), -1)
                            if system_msg_idx != -1:
                                orig_content = modified_messages[system_msg_idx].content or ""
                                new_content = f"{orig_content}\n\n{combined_str}".strip()
                                modified_messages[system_msg_idx] = Message(
                                    role="system",
                                    content=new_content,
                                    name=modified_messages[system_msg_idx].name
                                )
                            else:
                                modified_messages.insert(0, Message(role="system", content=combined_str))
                        else:
                            pos = max(0, len(modified_messages) - inj_depth)
                            new_msg = Message(role=inj_role, content=combined_str)
                            modified_messages.insert(pos, new_msg)
                            
                        request = request.model_copy(update={"messages": modified_messages})
                except Exception as e:
                    Logger.error(f"[DeepLore] Error during context injection: {e}")
            # ----------------------------------

            # --- PROMPT TRANSFORMATION FOR TOOLS & FORMATS ---
            from utils.api_orchestrator import PromptCompiler
            transformed_messages = PromptCompiler.compile_messages(
                request.messages,
                tools=request.tools,
                response_format=request.response_format
            )
            transformed_message_models = [
                Message(role=m["role"], content=m["content"], name=m.get("name"))
                for m in transformed_messages
            ]
            request = request.model_copy(update={"messages": transformed_message_models})
            # -------------------------------------------------

            target_slot, rewritten_model = self._resolve_and_rewrite_request_model(request.model, request.messages)
            target_provider = target_slot.provider
            if request.model != rewritten_model:
                Logger.info(f"Rewriting request model '{request.model}' to '{rewritten_model}' for {target_provider.value}.")
                request = request.model_copy(update={"model": rewritten_model})
            self._ensure_supported_model_id(request.model, target_provider)

            # Log incoming request
            msg_count = len(request.messages)
            stream_mode = "streaming" if request.stream else "non-streaming"
            loadout_name = self._get_active_loadout_name_for_provider(target_provider)
            try:
                normalized_messages, vision_attachments = normalize_vision_messages(request.messages)
            except VisionInputError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            if callable(self.vision_attachment_provider):
                try:
                    provider_result = self.vision_attachment_provider()
                    if asyncio.iscoroutine(provider_result):
                        app_vision_payload = await provider_result
                    else:
                        app_vision_payload = provider_result
                    app_vision_payload = app_vision_payload or []
                except Exception as exc:
                    Logger.warning(f"Failed to read app Vision attachments: {exc}")
                    app_vision_payload = []

                app_vision_context = ""
                if isinstance(app_vision_payload, dict):
                    app_vision_attachments = app_vision_payload.get("attachments") or []
                    app_vision_context = str(app_vision_payload.get("context") or "").strip()
                else:
                    app_vision_attachments = app_vision_payload

                if app_vision_attachments:
                    vision_attachments.extend(app_vision_attachments)
                if app_vision_context:
                    normalized_messages = _append_context_to_last_user_message(
                        normalized_messages,
                        app_vision_context,
                    )

            normalized_request = request
            if normalized_messages is not request.messages:
                normalized_request = request.model_copy(update={"messages": normalized_messages})

            Logger.info(
                f"Received chat completion request for {target_provider.value} "
                f"({msg_count} messages, {stream_mode})"
                + (f", {len(vision_attachments)} vision image(s)" if vision_attachments else "")
                + (f" using loadout '{loadout_name}'" if loadout_name else "")
            )

            # Create a queue for the response chunks
            response_queue = asyncio.Queue()
            
            # Create an abort event for this request
            abort_event = asyncio.Event()
            
            # Put the request, response queue, and abort event into the main request queue
            entry = QueueEntry(
                id=secrets.token_hex(4),
                queued_at=time.time(),
                request=normalized_request,
                request_type="chat",
                target_provider=target_provider,
                response_queue=response_queue,
                abort_event=abort_event,
                target_slot_id=target_slot.id,
                target_slot_label=target_slot.label,
                api_key_name=api_key_name,
                vision_attachments=vision_attachments or None,
            )
            try:
                await self._get_request_queue_for_slot(target_slot.id).put(entry)
            except RequestQueueFullError as exc:
                Logger.warning(
                    "Rejecting chat completion request because the request queue is full "
                    f"({exc.current_size}/{exc.max_size} pending requests)."
                )
                raise HTTPException(
                    status_code=429,
                    detail="Request queue is full. Please retry shortly.",
                    headers={"Retry-After": "1"},
                ) from exc
            
            if request.stream:
                from utils.api_orchestrator import StreamingOutputStateMachine
                has_tools = bool(request.tools)
                is_strict_json = request.response_format and request.response_format.get("type") in ("json_object", "json_schema")
                state_machine = StreamingOutputStateMachine(has_tools=has_tools, is_strict_json=is_strict_json)

                accumulated_assistant_content = []

                def chat_chunk_transform(parsed_chunk: dict) -> str | None:
                    if "error" in parsed_chunk:
                        return f"data: {json.dumps(parsed_chunk)}\n\n"
                    
                    choices = parsed_chunk.get("choices")
                    if not choices or not isinstance(choices, list):
                        return f"data: {json.dumps(parsed_chunk)}\n\n"
                    
                    choice0 = choices[0]
                    delta = choice0.get("delta") if isinstance(choice0, dict) else {}
                    content = delta.get("content") if isinstance(delta, dict) else None
                    
                    if content is None:
                        return f"data: {json.dumps(parsed_chunk)}\n\n"
                    
                    accumulated_assistant_content.append(content)
                    
                    transformed_deltas = list(state_machine.process_chunk(content))
                    if not transformed_deltas:
                        return None
                    
                    sse_chunks = []
                    for d in transformed_deltas:
                        d_copy = dict(d)
                        d_copy["id"] = parsed_chunk.get("id", "chatcmpl-custom")
                        d_copy["object"] = "chat.completion.chunk"
                        d_copy["created"] = parsed_chunk.get("created", int(time.time()))
                        d_copy["model"] = parsed_chunk.get("model", request.model)
                        sse_chunks.append(f"data: {json.dumps(d_copy)}\n\n")
                    
                    return "".join(sse_chunks)

                async def stream_wrapper(gen):
                    try:
                        async for chunk in gen:
                            yield chunk
                    finally:
                        if not abort_event.is_set():
                            full_text = "".join(accumulated_assistant_content)
                            if cfg and cfg.get_setting("deeplore", "emma_enabled") and full_text.strip():
                                try:
                                    from agents.deeplore_emma import EmmaLibrarianAgent
                                    asyncio.create_task(EmmaLibrarianAgent.run_gap_analysis(
                                        driver=self._get_driver_for_provider(target_provider),
                                        chat_history=[{"role": m.role, "content": m.content} for m in request.messages],
                                        assistant_response=full_text,
                                        config_manager=cfg
                                    ))
                                except Exception as emma_err:
                                    Logger.error(f"[DeepLore] Failed to launch Emma background analysis: {emma_err}")

                            if cfg and cfg.get_setting("deeplore", "scribe_enabled") and full_text.strip():
                                try:
                                    from agents.deeplore_scribe import DeepLoreScribeAgent
                                    asyncio.create_task(DeepLoreScribeAgent.run_scribe_summary(
                                        driver=self._get_driver_for_provider(target_provider),
                                        chat_history=[{"role": m.role, "content": m.content} for m in request.messages],
                                        assistant_response=full_text,
                                        config_manager=cfg
                                    ))
                                except Exception as scribe_err:
                                    Logger.error(f"[DeepLore] Failed to launch Campaign Scribe background task: {scribe_err}")

                            if cfg and cfg.get_setting("deeplore", "notebook_enabled") and full_text.strip():
                                try:
                                    from utils.deeplore_notebook import DeepLoreNotebook
                                    nb_mode = cfg.get_setting("deeplore", "notebook_mode") or "tag"
                                    if nb_mode == "tag":
                                        cleaned, notes = DeepLoreNotebook.extract_tag_notes(full_text)
                                        if notes:
                                            DeepLoreNotebook.save_message_notes(cfg, cleaned, notes)
                                    else:
                                        asyncio.create_task(DeepLoreNotebook.run_extract_notes(
                                            driver=self._get_driver_for_provider(target_provider),
                                            chat_history=[{"role": m.role, "content": m.content} for m in request.messages],
                                            assistant_response=full_text,
                                            config_manager=cfg
                                        ))
                                except Exception as nb_err:
                                    Logger.error(f"[DeepLore] Failed to process AI Notebook: {nb_err}")

                            if cfg and cfg.get_setting("deeplore", "auto_suggest_enabled") and full_text.strip():
                                try:
                                    from agents.deeplore_autosuggest import DeepLoreAutoSuggestAgent
                                    asyncio.create_task(DeepLoreAutoSuggestAgent.run_auto_suggest_check(
                                        driver=self._get_driver_for_provider(target_provider),
                                        chat_history=[{"role": m.role, "content": m.content} for m in request.messages],
                                        assistant_response=full_text,
                                        config_manager=cfg
                                    ))
                                except Exception as as_err:
                                    Logger.error(f"[DeepLore] Failed to launch Auto-Suggest background task: {as_err}")

                return StreamingResponse(
                    stream_wrapper(self.stream_generator(
                        response_queue,
                        abort_event,
                        raw_request,
                        chunk_transform=chat_chunk_transform
                    )),
                    media_type="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache",
                        "Connection": "keep-alive",
                        "X-Accel-Buffering": "no",
                    },
                )
            else:
                # Accumulate response for non-streaming
                content_parts: list[str] = []
                finish_reason = None
                error_message: str | None = None
                usage: dict | None = None
                
                while True:
                    chunk_str = await response_queue.get()
                    if chunk_str is None:
                        break

                    parsed = _parse_sse_json(chunk_str)
                    if not parsed:
                        continue

                    if "error" in parsed:
                        error_message = (_extract_error_message(parsed) or "request failed").strip()
                        if not error_message:
                            error_message = "request failed"
                        break

                    if isinstance(parsed.get("usage"), dict):
                        usage = parsed.get("usage")

                    choices = parsed.get("choices")
                    if isinstance(choices, list) and choices:
                        choice0 = choices[0] if isinstance(choices[0], dict) else {}
                        delta = choice0.get("delta") if isinstance(choice0, dict) else {}
                        if isinstance(delta, dict):
                            content = delta.get("content")
                            if isinstance(content, str) and content:
                                content_parts.append(content)
                        if isinstance(choice0, dict):
                            finish_reason = choice0.get("finish_reason")

                full_content = "".join(content_parts)
                
                if error_message:
                    abort_event.set()
                    self._request_abort_for_abort_event(abort_event)

                    # Prefer returning partial content for non-streaming clients if we already have
                    # meaningful output (i.e., avoid losing all progress)
                    if content_parts:
                        Logger.warning(
                            "Non-streaming request returned partial content due to error: "
                            + str(error_message)
                        )
                    else:
                        raise HTTPException(status_code=500, detail=error_message)

                from utils.api_orchestrator import StreamingOutputStateMachine
                has_tools = bool(request.tools)
                is_strict_json = request.response_format and request.response_format.get("type") in ("json_object", "json_schema")
                state_machine = StreamingOutputStateMachine(has_tools=has_tools, is_strict_json=is_strict_json)
                
                tool_calls_payload = None
                final_content = ""
                
                deltas = state_machine.process_chunk(full_content)
                deltas.extend(state_machine.flush())
                
                for d in deltas:
                    choice = d.get("choices", [{}])[0]
                    delta = choice.get("delta", {})
                    if "content" in delta:
                        final_content += delta["content"]
                    if "tool_calls" in delta:
                        if not tool_calls_payload:
                            tool_calls_payload = []
                        tc = delta["tool_calls"][0]
                        if "id" in tc:
                            tool_calls_payload.append({
                                "id": tc["id"],
                                "type": "function",
                                "function": {
                                    "name": tc["function"]["name"],
                                    "arguments": tc["function"]["arguments"]
                                }
                            })
                        elif "function" in tc and "arguments" in tc["function"] and tool_calls_payload:
                            tool_calls_payload[-1]["function"]["arguments"] += tc["function"]["arguments"]
                
                if tool_calls_payload:
                    final_content = None
                    finish_reason = "tool_calls"
                else:
                    finish_reason = finish_reason or "stop"

                message_payload = {
                    "role": "assistant",
                    "content": final_content
                }
                if tool_calls_payload is not None:
                    message_payload["tool_calls"] = tool_calls_payload

                if final_content and cfg and cfg.get_setting("deeplore", "emma_enabled"):
                    try:
                        from agents.deeplore_emma import EmmaLibrarianAgent
                        asyncio.create_task(EmmaLibrarianAgent.run_gap_analysis(
                            driver=self._get_driver_for_provider(target_provider),
                            chat_history=[{"role": m.role, "content": m.content} for m in request.messages],
                            assistant_response=final_content,
                            config_manager=cfg
                        ))
                    except Exception as emma_err:
                        Logger.error(f"[DeepLore] Failed to launch Emma background analysis: {emma_err}")

                if final_content and cfg and cfg.get_setting("deeplore", "scribe_enabled"):
                    try:
                        from agents.deeplore_scribe import DeepLoreScribeAgent
                        asyncio.create_task(DeepLoreScribeAgent.run_scribe_summary(
                            driver=self._get_driver_for_provider(target_provider),
                            chat_history=[{"role": m.role, "content": m.content} for m in request.messages],
                            assistant_response=final_content,
                            config_manager=cfg
                        ))
                    except Exception as scribe_err:
                        Logger.error(f"[DeepLore] Failed to launch Campaign Scribe background task: {scribe_err}")

                if final_content and cfg and cfg.get_setting("deeplore", "notebook_enabled"):
                    try:
                        from utils.deeplore_notebook import DeepLoreNotebook
                        nb_mode = cfg.get_setting("deeplore", "notebook_mode") or "tag"
                        if nb_mode == "tag":
                            cleaned, notes = DeepLoreNotebook.extract_tag_notes(final_content)
                            if notes:
                                DeepLoreNotebook.save_message_notes(cfg, cleaned, notes)
                            final_content = cleaned
                            message_payload["content"] = final_content
                        else:
                            asyncio.create_task(DeepLoreNotebook.run_extract_notes(
                                driver=self._get_driver_for_provider(target_provider),
                                chat_history=[{"role": m.role, "content": m.content} for m in request.messages],
                                assistant_response=final_content,
                                config_manager=cfg
                            ))
                    except Exception as nb_err:
                        Logger.error(f"[DeepLore] Failed to process AI Notebook: {nb_err}")

                if final_content and cfg and cfg.get_setting("deeplore", "auto_suggest_enabled"):
                    try:
                        from agents.deeplore_autosuggest import DeepLoreAutoSuggestAgent
                        asyncio.create_task(DeepLoreAutoSuggestAgent.run_auto_suggest_check(
                            driver=self._get_driver_for_provider(target_provider),
                            chat_history=[{"role": m.role, "content": m.content} for m in request.messages],
                            assistant_response=final_content,
                            config_manager=cfg
                        ))
                    except Exception as as_err:
                        Logger.error(f"[DeepLore] Failed to launch Auto-Suggest background task: {as_err}")

                return {
                    "id": "chatcmpl-custom",
                    "object": "chat.completion",
                    "created": int(time.time()),
                    "model": request.model,
                    "choices": [
                        {
                            "index": 0,
                            "message": message_payload,
                            "finish_reason": finish_reason or "stop"
                        }
                    ],
                    "usage": _normalize_usage_object(usage),
                }


        @self.app.post("/v1/completions")
        async def text_completions(request: TextCompletionRequest, raw_request: Request):
            api_key_name = self._authorize_request(raw_request)

            if not self.driver.is_running:
                raise HTTPException(status_code=503, detail="Driver is not running")

            target_slot, rewritten_model = self._resolve_and_rewrite_request_model(request.model, request.prompt)
            target_provider = target_slot.provider
            if request.model != rewritten_model:
                Logger.info(f"Rewriting request model '{request.model}' to '{rewritten_model}' for {target_provider.value}.")
                request = request.model_copy(update={"model": rewritten_model})
            self._ensure_supported_model_id(request.model, target_provider)

            normalized_prompt = _normalize_text_completion_prompt(request.prompt)
            normalized_request = request.model_copy(update={"prompt": normalized_prompt})

            prompt_length = len(normalized_prompt)
            stream_mode = "streaming" if normalized_request.stream else "non-streaming"
            loadout_name = self._get_active_loadout_name_for_provider(target_provider)
            Logger.info(
                f"Received text completion request for {target_provider.value} "
                f"({prompt_length} chars, {stream_mode})"
                + (f" using loadout '{loadout_name}'" if loadout_name else "")
            )

            response_queue = asyncio.Queue()
            abort_event = asyncio.Event()

            entry = QueueEntry(
                id=secrets.token_hex(4),
                queued_at=time.time(),
                request=normalized_request,
                request_type="text",
                target_provider=target_provider,
                response_queue=response_queue,
                abort_event=abort_event,
                target_slot_id=target_slot.id,
                target_slot_label=target_slot.label,
                api_key_name=api_key_name,
            )
            try:
                await self._get_request_queue_for_slot(target_slot.id).put(entry)
            except RequestQueueFullError as exc:
                Logger.warning(
                    "Rejecting text completion request because the request queue is full "
                    f"({exc.current_size}/{exc.max_size} pending requests)."
                )
                raise HTTPException(
                    status_code=429,
                    detail="Request queue is full. Please retry shortly.",
                    headers={"Retry-After": "1"},
                ) from exc

            if normalized_request.stream:
                return StreamingResponse(
                    self.stream_generator(
                        response_queue,
                        abort_event,
                        raw_request,
                        chunk_transform=lambda chunk: _make_text_completion_sse_chunk(
                            chunk,
                            default_model=normalized_request.model,
                        ),
                    ),
                    media_type="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache",
                        "Connection": "keep-alive",
                        "X-Accel-Buffering": "no",
                    },
                )

            content_parts: list[str] = []
            finish_reason = None
            error_message: str | None = None
            usage: dict | None = None

            while True:
                chunk_str = await response_queue.get()
                if chunk_str is None:
                    break

                parsed = _parse_sse_json(chunk_str)
                if not parsed:
                    continue

                if "error" in parsed:
                    error_message = (_extract_error_message(parsed) or "request failed").strip()
                    if not error_message:
                        error_message = "request failed"
                    break

                if isinstance(parsed.get("usage"), dict):
                    usage = parsed.get("usage")

                choices = parsed.get("choices")
                if isinstance(choices, list) and choices:
                    choice0 = choices[0] if isinstance(choices[0], dict) else {}
                    delta = choice0.get("delta") if isinstance(choice0, dict) else {}
                    if isinstance(delta, dict):
                        content = delta.get("content")
                        if isinstance(content, str) and content:
                            content_parts.append(content)
                    if isinstance(choice0, dict):
                        finish_reason = choice0.get("finish_reason")

            full_content = "".join(content_parts)

            if error_message:
                abort_event.set()
                self._request_abort_for_abort_event(abort_event)

                if content_parts:
                    Logger.warning(
                        "Non-streaming text completion returned partial content due to error: "
                        + str(error_message)
                    )
                else:
                    raise HTTPException(status_code=500, detail=error_message)

            return {
                "id": "cmpl-custom",
                "object": "text_completion",
                "created": 0,
                "model": normalized_request.model,
                "choices": [
                    {
                        "text": full_content,
                        "index": 0,
                        "logprobs": None,
                        "finish_reason": finish_reason or "stop",
                    }
                ],
                "usage": _normalize_usage_object(usage),
            }

    async def stream_generator(
        self,
        response_queue: asyncio.Queue,
        abort_event: asyncio.Event,
        raw_request: Request,
        chunk_transform: Callable[[dict], str | None] | None = None,
    ):
        monitor_task = None
        cleanup_task = None

        async def disconnect_monitor():
            """Runs in the background, waking up to check if the client bailed."""
            while not abort_event.is_set():
                if await raw_request.is_disconnected():
                    Logger.warning("Client disconnected, aborting request...")
                    abort_event.set()
                    self._notify_queue_state_changed()
                    removed = await self._remove_queued_request_by_abort_event(abort_event)
                    if not removed:
                        self._request_abort_for_abort_event(abort_event)
                    # Push dummy to unblock main generator
                    await response_queue.put(None)
                    break
                await asyncio.sleep(0.5)

        try:
            # Yield immediately to flush headers
            yield ": keepalive\n\n"

            # Spin up monitor task
            monitor_task = asyncio.create_task(disconnect_monitor())

            while True:
                # Pure throughput. No timeout exceptions on the hot path.
                chunk = await response_queue.get()

                if chunk is None or abort_event.is_set():
                    yield "data: [DONE]\n\n"
                    break

                if chunk_transform is not None:
                    parsed = _parse_sse_json(chunk)
                    if parsed is None:
                        continue
                    chunk = chunk_transform(parsed)
                    if chunk is None:
                        continue

                yield chunk

        except asyncio.CancelledError:
            Logger.warning("Stream generator cancelled, aborting...")
            abort_event.set()
            self._notify_queue_state_changed()
            cleanup_task = asyncio.create_task(self._remove_queued_request_by_abort_event(abort_event))
            self._request_abort_for_abort_event(abort_event)
        except GeneratorExit:
            Logger.warning("Generator exit, aborting...")
            abort_event.set()
            self._notify_queue_state_changed()
            cleanup_task = asyncio.create_task(self._remove_queued_request_by_abort_event(abort_event))
            self._request_abort_for_abort_event(abort_event)
        finally:
            if monitor_task and not monitor_task.done():
                monitor_task.cancel()
            
            if cleanup_task:
                self._cleanup_tasks.add(cleanup_task)
                cleanup_task.add_done_callback(self._cleanup_tasks.discard)

    def start_worker(self):
        self.worker_tasks = {
            slot.id: asyncio.create_task(self.worker(slot.id))
            for slot in self._execution_slots
        }

    def _sync_current_entry_aliases(self) -> None:
        active_entries = list(self.current_entries_by_slot_id.values())
        active_abort_events = list(self.current_abort_events_by_slot_id.values())
        self.current_entry = active_entries[0] if len(active_entries) == 1 else None
        self.current_abort_event = active_abort_events[0] if len(active_abort_events) == 1 else None

    async def stop(self):
        Logger.info("Stopping API worker...")
        for queue in self._request_queues_by_slot_id.values():
            try:
                queue.remove_listener(self._request_queue_listener)
            except Exception:
                pass

        remote_control = getattr(self, "remote_control", None)
        if remote_control is not None:
            try:
                remote_control.stop()
            except Exception as exc:
                Logger.warning(f"Failed to stop Remote Control worker cleanly: {exc}")
            finally:
                self.remote_control = None

        worker_tasks = dict(getattr(self, "worker_tasks", {}) or {})
        for task in worker_tasks.values():
            task.cancel()

        for slot_id, task in worker_tasks.items():
            try:
                await task
            except asyncio.CancelledError:
                try:
                    slot_label = self._get_execution_slot(slot_id).label
                except Exception:
                    slot_label = slot_id
                Logger.debug(f"API Worker cancelled for {slot_label}")

        self.worker_tasks = {}
        Logger.info("API worker stopped.")

    async def _process_worker_entry(self, slot: RuntimeExecutionSlot, entry: QueueEntry) -> None:
        slot_id = slot.id
        driver = slot.driver
        provider = slot.provider
        request = entry.request
        request_type = getattr(entry, "request_type", "chat")
        response_queue = entry.response_queue
        abort_event = entry.abort_event
        loadout_name = self._get_active_loadout_name_for_provider(provider)
        Logger.info(
            f"Processing queued {request_type} request for {slot.label}..."
            + (f" (loadout: {loadout_name})" if loadout_name else "")
        )
        try:
            wait_attempts = 0
            while not bool(getattr(driver, "is_running", False)) and wait_attempts < 120:
                if abort_event.is_set():
                    Logger.info("Queued request was aborted while waiting for driver to start. Skipping.")
                    return
                await asyncio.sleep(0.5)
                wait_attempts += 1

            if not bool(getattr(driver, "is_running", False)):
                await response_queue.put(
                    _make_openai_error_sse_chunk(
                        f"{slot.label} is not running. Restart services to relaunch this instance."
                    )
                )
                return

            if abort_event.is_set():
                Logger.info("Queued request was already aborted. Skipping.")
                return

            self.current_entries_by_slot_id[slot_id] = entry
            self.current_abort_events_by_slot_id[slot_id] = abort_event
            self._sync_current_entry_aliases()
            self._notify_queue_state_changed()

            try:
                ece_reauth_enabled = bool(driver.ece_reauth_enabled())
            except Exception:
                ece_reauth_enabled = False

            max_attempts = 2 if ece_reauth_enabled else 1
            attempt = 0
            forwarded_any = False

            while attempt < max_attempts and (not abort_event.is_set()):
                attempt += 1

                # Track usage for Select Least Used
                try:
                    pair_getter = getattr(driver, "ece_active_pair", None)
                    mark_used = getattr(driver, "ece_mark_used", None)
                    if callable(pair_getter) and callable(mark_used):
                        pair = pair_getter()
                        email = getattr(pair, "email", None) if pair else None
                        if isinstance(email, str) and email.strip():
                            mark_used(email)
                except Exception:
                    pass

                # Optional provider hook: apply configured *real* model selection (UI model picker),
                # if the active provider supports it
                try:
                    should_apply_model = True
                    should_apply_model_before_request = getattr(
                        driver,
                        "should_apply_configured_model_before_request",
                        None,
                    )
                    if callable(should_apply_model_before_request):
                        should_apply_model = bool(should_apply_model_before_request())
                    if should_apply_model:
                        await driver.apply_configured_model()
                except Exception as e:
                    provider_label = getattr(driver, "provider_label", None) or provider.value
                    Logger.warning(f"{provider_label}: Failed to apply configured model selection: {e}")

                meaningful_seen = False
                buffered: list[str] = []
                early_error_message: str | None = None

                try:
                    driver.generation_active = True
                    driver_message = (
                        request.messages
                        if request_type == "chat"
                        else _normalize_text_completion_prompt(request.prompt)
                    )
                    async for chunk in driver.generate_response(
                        message=driver_message,
                        model=request.model,
                        stream=True,  # Always stream internally so the browser yields tokens immediately.
                        # Non-streaming clients still get a full response — the API layer
                        # accumulates the chunks server-side — but the driver no longer
                        # blocks waiting for the complete browser response before returning.
                        temperature=request.temperature,
                        top_p=request.top_p,
                        max_tokens=request.max_tokens,
                        abort_event=abort_event,
                        vision_attachments=entry.vision_attachments,
                    ):
                        if abort_event.is_set():
                            Logger.debug("Request aborted, stopping chunk forwarding...")
                            break

                        if not meaningful_seen:
                            parsed = _parse_sse_json(chunk)
                            if parsed and ("error" in parsed):
                                early_error_message = _extract_error_message(parsed)
                                # Don't forward the error yet; we may retry after rotating
                                break

                            if parsed and _payload_has_meaningful_content(parsed):
                                meaningful_seen = True
                                for buffered_chunk in buffered:
                                    await response_queue.put(buffered_chunk)
                                    forwarded_any = True
                                buffered.clear()

                        if meaningful_seen:
                            await response_queue.put(chunk)
                            forwarded_any = True
                        else:
                            buffered.append(chunk)
                except Exception as e:
                    early_error_message = str(e)
                finally:
                    driver.generation_active = False

                # Smart Fallback Router
                if (not meaningful_seen) and (early_error_message or not forwarded_any) and (not abort_event.is_set()):
                    fallback_driver = None
                    fallback_provider = None
                    fallback_priority = [
                        DriverProvider.DEEPSEEK,
                        DriverProvider.GLM_CHAT,
                        DriverProvider.QWEN_LM,
                        DriverProvider.AI_STUDIO,
                        DriverProvider.MOONSHOT,
                        DriverProvider.PERPLEXITY,
                        DriverProvider.GROK
                    ]
                    
                    for prov in fallback_priority:
                        if prov == provider:
                            continue
                        cand_driver = self._drivers_by_provider.get(prov)
                        if cand_driver and getattr(cand_driver, "is_running", False):
                            fallback_driver = cand_driver
                            fallback_provider = prov
                            break
                            
                    if fallback_driver:
                        Logger.warning(
                            f"Smart Failover Triggered: Primary driver {provider_label} failed with: "
                            f"'{early_error_message or 'no output'}'. Seamlessly routing prompt to "
                            f"fallback driver: {fallback_driver.provider_label}..."
                        )
                        
                        early_error_message = None
                        buffered.clear()
                        forwarded_any = False
                        
                        try:
                            fallback_driver.generation_active = True
                            async for chunk in fallback_driver.generate_response(
                                message=driver_message,
                                model="auto",
                                stream=True,
                                temperature=request.temperature,
                                top_p=request.top_p,
                                max_tokens=request.max_tokens,
                                abort_event=abort_event,
                                vision_attachments=entry.vision_attachments,
                            ):
                                if abort_event.is_set():
                                    Logger.debug("Fallback request aborted, stopping chunk forwarding...")
                                    break

                                if not meaningful_seen:
                                    parsed = _parse_sse_json(chunk)
                                    if parsed and ("error" in parsed):
                                        early_error_message = _extract_error_message(parsed)
                                        break

                                    if parsed and _payload_has_meaningful_content(parsed):
                                        meaningful_seen = True
                                        for buffered_chunk in buffered:
                                            await response_queue.put(buffered_chunk)
                                            forwarded_any = True
                                        buffered.clear()

                                if meaningful_seen:
                                    await response_queue.put(chunk)
                                    forwarded_any = True
                                else:
                                    buffered.append(chunk)
                                    
                            if meaningful_seen:
                                Logger.success(f"Smart Failover successful: prompt completed via {fallback_driver.provider_label}.")
                                
                        except Exception as fallback_exc:
                            early_error_message = f"Fallback driver also failed: {fallback_exc}"
                            Logger.error(f"Smart Failover failed: {fallback_exc}")
                        finally:
                            fallback_driver.generation_active = False

                if abort_event.is_set():
                    break

                if early_error_message and meaningful_seen:
                    await response_queue.put(_make_openai_error_sse_chunk(early_error_message))
                    forwarded_any = True
                    break

                # If we saw meaningful content, keep the existing behavior
                if meaningful_seen:
                    break

                # No meaningful chunks were produced
                is_final_attempt = attempt >= max_attempts
                if (
                    (not is_final_attempt)
                    and (not forwarded_any)
                    and (not _is_non_retryable_provider_error(early_error_message))
                ):
                    reason = early_error_message or "no meaningful output"
                    if early_error_message and _is_rate_limit_like_error(early_error_message):
                        reason = f"rate-limit-like failure: {early_error_message}"

                    restarted = False
                    if not abort_event.is_set():
                        restart = getattr(driver, "ece_restart_with_rotation", None)
                        if callable(restart):
                            try:
                                restarted = bool(
                                    await restart(
                                        reason,
                                        status_callback=None,
                                        die_on_no_rotation=bool(
                                            getattr(driver, "_ece_die_on_failed_rotation", False)
                                        ),
                                    )
                                )
                            except Exception:
                                restarted = False
                    if restarted:
                        continue

                # Can't / won't retry. Prefer surfacing the early error (if any)
                if early_error_message:
                    await response_queue.put(_make_openai_error_sse_chunk(early_error_message))
                    forwarded_any = True
                else:
                    for buffered_chunk in buffered:
                        await response_queue.put(buffered_chunk)
                        forwarded_any = True

                break

        except Exception as e:
            Logger.error(f"Error in {slot.label} worker: {e}")
            await response_queue.put(_make_openai_error_sse_chunk(str(e)))
        finally:
            self.current_entries_by_slot_id.pop(slot_id, None)
            self.current_abort_events_by_slot_id.pop(slot_id, None)
            self._sync_current_entry_aliases()
            self._notify_queue_state_changed()
            await response_queue.put(None)
            Logger.success(f"Request completed for {slot.label}.")

    async def worker(self, slot_id: str):
        slot = self._get_execution_slot(slot_id)
        request_queue = self._get_request_queue_for_slot(slot_id)
        Logger.info(f"API Worker started for {slot.label}")
        try:
            while True:
                entry = None
                try:
                    if self._parallel_request_queue_enabled:
                        entry = await request_queue.get()
                        Logger.debug(f"Worker {slot.label}: picked up request {getattr(entry, 'id', '?')}")
                        await self._process_worker_entry(slot, entry)
                        Logger.debug(f"Worker {slot.label}: finished request {getattr(entry, 'id', '?')}")
                        continue

                    await request_queue.wait_for_item()
                    async with self._slot_locks[slot_id]:
                        entry = await request_queue.get_nowait()
                        if entry is None:
                            # Item was consumed by disconnect cleanup between
                            # wait_for_item() and get_nowait(). Just loop back.
                            continue
                        Logger.debug(f"Worker {slot.label}: picked up request {getattr(entry, 'id', '?')}")
                        await self._process_worker_entry(slot, entry)
                        Logger.debug(f"Worker {slot.label}: finished request {getattr(entry, 'id', '?')}")
                except asyncio.CancelledError:
                    raise
                except Exception as _worker_loop_exc:
                    # CRITICAL: Never let the worker task die. A dead worker means
                    # no requests will ever be processed again for this slot.
                    Logger.error(
                        f"Unexpected error in {slot.label} worker loop "
                        f"(recovering): {_worker_loop_exc}"
                    )
                    # Guarantee the client's SSE stream is terminated so it doesn't
                    # hang forever waiting for chunks.
                    if entry is not None:
                        try:
                            await entry.response_queue.put(None)
                        except Exception:
                            pass
                    await asyncio.sleep(0.5)
        except asyncio.CancelledError:
            Logger.info(f"API Worker cancelled for {slot.label}")
            raise

