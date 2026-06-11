import json
import secrets
import re
from typing import List, Dict, Any, Optional

class PromptCompiler:
    @staticmethod
    def compile_messages(
        messages: List[Any],
        tools: Optional[List[Dict[str, Any]]] = None,
        response_format: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Compiles the messages by deeply injecting schema instructions, forcing the model
        to behave exactly like an official API for tools and JSON objects.
        """
        transformed = []
        for m in messages:
            transformed.append({
                "role": getattr(m, "role", m.get("role") if isinstance(m, dict) else "user"),
                "content": getattr(m, "content", m.get("content") if isinstance(m, dict) else ""),
                "name": getattr(m, "name", m.get("name") if isinstance(m, dict) else None)
            })
            
        system_idx = next((i for i, m in enumerate(transformed) if m.get("role") == "system"), -1)
        injections = []

        if tools:
            tools_spec = json.dumps(tools, indent=2)
            tool_instruction = (
                "\n\n[SYSTEM INSTRUCTION: TOOL CALLING]\n"
                "You have access to tools. If you need to call a tool, you MUST output a markdown JSON block "
                "with the exact structure:\n"
                "```json\n"
                "{\n"
                "  \"tool_name\": \"<name_of_tool>\",\n"
                "  \"parameters\": {\n"
                "    \"<param_name>\": \"<value>\"\n"
                "  }\n"
                "}\n"
                "```\n"
                "You may explain your thoughts before the JSON block, but the JSON block MUST be the final output.\n"
                "Available Tools:\n"
                f"{tools_spec}\n\n"
            )
            injections.append(tool_instruction)

        if response_format:
            fmt_type = response_format.get("type")
            if fmt_type == "json_object" or fmt_type == "json_schema":
                schema = response_format.get("json_schema", {}).get("schema")
                schema_str = f" matching this exact schema: {json.dumps(schema)}" if schema else ""
                json_instruction = (
                    "\n\n[SYSTEM INSTRUCTION: STRICT JSON OUTPUT]\n"
                    "Your entire response MUST be a valid JSON object"
                    f"{schema_str}.\n"
                    "Output the JSON object inside a ```json markdown block.\n"
                )
                injections.append(json_instruction)

        if injections:
            combined = "".join(injections)
            if system_idx != -1:
                transformed[system_idx]["content"] = f"{transformed[system_idx].get('content', '')}\n{combined}".strip()
            else:
                transformed.insert(0, {"role": "system", "content": combined.strip()})

        return transformed


class StreamingOutputStateMachine:
    """
    A byte-by-byte streaming state machine that separates conversational text from JSON tool payloads.
    Yields official OpenAI-compatible SSE chunk dictionaries.
    """
    def __init__(self, has_tools: bool = False, is_strict_json: bool = False):
        self.text_buffer = ""
        self.json_buffer = ""
        self.state = "TEXT"  # TEXT or JSON_BLOCK
        self.has_tools = has_tools
        self.is_strict_json = is_strict_json
        
        self.tool_call_id = None
        self.tool_name = None
        self.args_yielded_idx = 0
        self.parameters_started = False

    def process_chunk(self, chunk: str) -> List[Dict[str, Any]]:
        yields = []
        if not chunk:
            return yields
            
        self.text_buffer += chunk

        if self.state == "TEXT":
            marker = "```json"
            idx = self.text_buffer.find(marker)
            
            if idx != -1:
                before_text = self.text_buffer[:idx]
                if before_text:
                    yields.append(self._make_text_delta(before_text))
                
                self.state = "JSON_BLOCK"
                self.json_buffer = self.text_buffer[idx + len(marker):]
                self.text_buffer = ""
                
                if self.has_tools:
                    self.tool_call_id = f"call_{secrets.token_hex(4)}"
                    yields.extend(self._process_json_buffer())
            else:
                hold_len = 0
                for i in range(1, len(marker)):
                    if self.text_buffer.endswith(marker[:i]):
                        hold_len = i
                        break
                
                if hold_len > 0:
                    yield_text = self.text_buffer[:-hold_len]
                    self.text_buffer = self.text_buffer[-hold_len:]
                else:
                    yield_text = self.text_buffer
                    self.text_buffer = ""
                
                if yield_text and not self.is_strict_json:
                    yields.append(self._make_text_delta(yield_text))

        elif self.state == "JSON_BLOCK":
            self.json_buffer += chunk
            yields.extend(self._process_json_buffer())

        return yields

    def _process_json_buffer(self) -> List[Dict[str, Any]]:
        yields = []
        end_marker = "```"
        end_idx = self.json_buffer.find(end_marker)
        
        active_buffer = self.json_buffer
        if end_idx != -1:
            active_buffer = self.json_buffer[:end_idx]

        if self.has_tools:
            if not self.tool_name:
                name_match = re.search(r'"tool_name"\s*:\s*"([^"]+)"', active_buffer)
                if name_match:
                    self.tool_name = name_match.group(1)
                    yields.append(self._make_tool_call_start(self.tool_call_id, self.tool_name))
            
            if self.tool_name:
                if not self.parameters_started:
                    args_match = re.search(r'"parameters"\s*:\s*(\{)', active_buffer)
                    if args_match:
                        self.parameters_started = True
                        start_idx = args_match.start(1)
                        self.args_yielded_idx = start_idx
                
                if self.parameters_started:
                    new_content = active_buffer[self.args_yielded_idx:]
                    if new_content:
                        if end_idx != -1:
                            # Clean up trailing braces and whitespace from the JSON format wrapper
                            cleaned = new_content.rstrip()
                            if cleaned.endswith("}"):
                                cleaned = cleaned[:-1].rstrip()
                            if cleaned.endswith("}"):
                                cleaned = cleaned[:-1]
                            new_content = cleaned
                        
                        if new_content:
                            yields.append(self._make_tool_call_args_delta(self.tool_call_id, new_content))
                            self.args_yielded_idx += len(active_buffer[self.args_yielded_idx:])

        elif self.is_strict_json:
            new_content = active_buffer[self.args_yielded_idx:]
            if new_content:
                yields.append(self._make_text_delta(new_content))
                self.args_yielded_idx += len(new_content)

        if end_idx != -1:
            if self.has_tools:
                yields.append(self._make_tool_call_end(self.tool_call_id))
            
            after_text = self.json_buffer[end_idx + len(end_marker):]
            self.state = "TEXT"
            self.tool_call_id = None
            self.tool_name = None
            self.args_yielded_idx = 0
            self.parameters_started = False
            self.json_buffer = ""
            
            if after_text.strip() and not self.is_strict_json:
                yields.extend(self.process_chunk(after_text))

        return yields

    def flush(self) -> List[Dict[str, Any]]:
        yields = []
        if self.state == "TEXT" and self.text_buffer and not self.is_strict_json:
            yields.append(self._make_text_delta(self.text_buffer))
            self.text_buffer = ""
        elif self.state == "JSON_BLOCK":
            if self.has_tools and self.tool_call_id:
                yields.append(self._make_tool_call_end(self.tool_call_id))
        return yields

    def _make_text_delta(self, text: str) -> Dict[str, Any]:
        return {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]}

    def _make_tool_call_start(self, call_id: str, name: str) -> Dict[str, Any]:
        return {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": call_id, "type": "function", "function": {"name": name, "arguments": ""}}]}, "finish_reason": None}]}

    def _make_tool_call_args_delta(self, call_id: str, args_delta: str) -> Dict[str, Any]:
        return {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": call_id, "function": {"arguments": args_delta}}]}, "finish_reason": None}]}

    def _make_tool_call_end(self, call_id: str) -> Dict[str, Any]:
        return {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}
