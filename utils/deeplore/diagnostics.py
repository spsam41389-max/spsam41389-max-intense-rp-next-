import re
import time
from collections import deque

class PIIScrubber:
    @classmethod
    def scrub_text(cls, text: str, api_key: str = "", host: str = "") -> str:
        if not text:
            return ""
        
        scrubbed = text
        
        # 1. Scrub configured Obsidian API Key if present
        if api_key and len(api_key) > 3:
            scrubbed = scrubbed.replace(api_key, "[API_KEY_SCRUBBED]")
            
        # 2. Scrub configured Obsidian Host if present (e.g. specific IP or localhost)
        if host and host not in ("127.0.0.1", "localhost", "0.0.0.0"):
            scrubbed = scrubbed.replace(host, "[HOST_SCRUBBED]")
            
        # 3. Scrub generic Bearer API keys / authorizations
        scrubbed = re.sub(
            r"(Authorization:\s*Bearer\s+)[a-zA-Z0-9_\-\.]+",
            r"\1[BEARER_TOKEN_SCRUBBED]",
            scrubbed,
            flags=re.IGNORECASE
        )
        
        # 4. Scrub custom passwords or secret keys in JSON strings
        scrubbed = re.sub(
            r"([\"']?(?:password|api_key|token|secret)[\"']?\s*[:=]\s*[\"'])[a-zA-Z0-9_\-\.]+",
            r"\1[SECRET_VALUE_SCRUBBED]",
            scrubbed,
            flags=re.IGNORECASE
        )
        
        return scrubbed

class DeepLoreDiagnostics:
    _trace_buffer = deque(maxlen=200)
    
    @classmethod
    def log_event(cls, event_type: str, details: dict) -> None:
        """
        Record a trace event inside the circular trace buffer.
        """
        cls._trace_buffer.append({
            "timestamp": time.time(),
            "event_type": event_type,
            "details": details
        })
        
    @classmethod
    def get_scrubbed_logs(cls, config_manager) -> list[dict]:
        """
        Extract logs and run the PII scrubber over all text fields.
        """
        # Read active configuration to know what keys/hosts to scrub
        api_key = ""
        host = ""
        if config_manager:
            try:
                api_key = str(config_manager.get_setting("deeplore", "obsidian_api_key") or "")
                host = str(config_manager.get_setting("deeplore", "obsidian_host") or "")
            except Exception:
                pass
                
        scrubbed_list = []
        for log in list(cls._trace_buffer):
            # Deepcopy-like scrub
            scrubbed_details = {}
            for k, v in log["details"].items():
                if isinstance(v, str):
                    scrubbed_details[k] = PIIScrubber.scrub_text(v, api_key, host)
                elif isinstance(v, dict):
                    scrubbed_details[k] = {
                        sub_k: PIIScrubber.scrub_text(sub_v, api_key, host) if isinstance(sub_v, str) else sub_v
                        for sub_k, sub_v in v.items()
                    }
                else:
                    scrubbed_details[k] = v
                    
            scrubbed_list.append({
                "timestamp": log["timestamp"],
                "event_type": log["event_type"],
                "details": scrubbed_details
            })
            
        return scrubbed_list
        
    @classmethod
    def clear(cls) -> None:
        cls._trace_buffer.clear()
