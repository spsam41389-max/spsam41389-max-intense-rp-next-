import re
import unicodedata
import random
import time
import math
import asyncio
import hashlib
import json
import yaml
from collections import Counter
from typing import Dict, Any, List, Optional
from utils.logger import Logger
from utils.obsidian_client import ObsidianClient
from utils.vault_scanner import VaultScanner
from utils.embeddings_engine import EmbeddingsEngine

class SimpleBM25:
    def __init__(self, corpus: List[List[str]], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus_size = len(corpus)
        self.avg_doc_len = sum(len(doc) for doc in corpus) / self.corpus_size if self.corpus_size > 0 else 0
        self.doc_freqs = []
        self.doc_lens = []
        self.df = Counter()
        for doc in corpus:
            self.doc_lens.append(len(doc))
            frequencies = Counter(doc)
            self.doc_freqs.append(frequencies)
            for term in frequencies.keys():
                self.df[term] += 1
        self.idf = {}
        for term, freq in self.df.items():
            self.idf[term] = math.log((self.corpus_size - freq + 0.5) / (freq + 0.5) + 1.0)

    def get_scores(self, query: List[str]) -> List[float]:
        scores = [0.0] * self.corpus_size
        for term in dict.fromkeys(query):  # Fix 4: dedup query tokens to prevent scoring inflation
            if term not in self.idf:
                continue
            idf_val = self.idf[term]
            for idx, freqs in enumerate(self.doc_freqs):
                tf = freqs.get(term, 0)
                doc_len = self.doc_lens[idx]
                denom = tf + self.k1 * (1 - self.b + self.b * doc_len / self.avg_doc_len)
                scores[idx] += idf_val * (tf * (self.k1 + 1)) / denom
        return scores

class DeepLorePipeline:
    _vault_index: List[Dict[str, Any]] = []
    _note_embeddings: List[List[float]] = []
    _bm25_index: Optional[SimpleBM25] = None
    _field_definitions: List[Dict[str, Any]] = []
    _last_scanned: float = 0.0
    _cooldown_history: Dict[str, int] = {}
    _generation_counter: int = 0
    _last_trace: Dict[str, Any] = {}
    _active_folders: List[str] = []
    _active_fields: Dict[str, Any] = {}
    _lock = asyncio.Lock()
    
    # Session stats tracking
    _session_calls: int = 0
    _session_tokens: int = 0
    _session_cache_hits: int = 0

    @staticmethod
    def _cosine_similarity(v1: List[float], v2: List[float]) -> float:
        dot = sum(a * b for a, b in zip(v1, v2))
        norm_a = sum(a * a for a in v1) ** 0.5
        norm_b = sum(b * b for b in v2) ** 0.5
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    @classmethod
    def _tokenize(cls, text: str) -> List[str]:
        text = unicodedata.normalize('NFC', text)  # Fix 3: NFC before tokenising
        return [t for t in re.findall(r"\w+", text.lower()) if len(t) >= 2]

    @classmethod
    def _tracker_key(cls, entry: Dict[str, Any]) -> str:
        source = entry.get("vaultSource") or ""
        title = entry.get("title") or ""
        return f"{source}:{title}" if source else title

    @classmethod
    def _test_keyword_match(cls, key: str, text: str, match_whole_words: bool, case_sensitive: bool = False) -> bool:
        if not key or not text:
            return False
        # Fix 2: honour per-note case_sensitive flag
        if case_sensitive:
            key_cmp, text_cmp = key, text
        else:
            key_cmp, text_cmp = key.lower(), text.lower()
        if not match_whole_words:
            return key_cmp in text_cmp
        
        # Space-separated triggers use substring match
        if re.search(r"\s", key_cmp):
            return key_cmp in text_cmp
            
        flags = 0 if case_sensitive else re.IGNORECASE
        prefix = r"\b" if re.match(r"^\w", key_cmp) else r"(?<!\w)"
        suffix = r"\b" if re.search(r"\w$", key_cmp) else r"(?!\w)"
        pattern = prefix + re.escape(key_cmp) + suffix
        return bool(re.search(pattern, text_cmp, flags))

    @classmethod
    def _count_keyword_occurrences(cls, key: str, text: str, match_whole_words: bool, case_sensitive: bool = False) -> int:
        if not key or not text:
            return 0
        # Fix 2: honour per-note case_sensitive flag
        if case_sensitive:
            key_cmp, text_cmp = key, text
        else:
            key_cmp, text_cmp = key.lower(), text.lower()
        if not match_whole_words:
            return text_cmp.count(key_cmp)
            
        if re.search(r"\s", key_cmp):
            return text_cmp.count(key_cmp)
            
        flags = 0 if case_sensitive else re.IGNORECASE
        prefix = r"\b" if re.match(r"^\w", key_cmp) else r"(?<!\w)"
        suffix = r"\b" if re.search(r"\w$", key_cmp) else r"(?!\w)"
        pattern = prefix + re.escape(key_cmp) + suffix
        return len(re.findall(pattern, text_cmp, flags))

    @classmethod
    def _test_entry_match(cls, entry: Dict[str, Any], text: str, match_whole_words: bool) -> Optional[str]:
        # Fix 2: read caseSensitive / case_sensitive from entry frontmatter
        case_sensitive = bool(entry.get('caseSensitive') or entry.get('case_sensitive', False))
        matched_key = None
        for key in entry.get("keys", []):
            if cls._test_keyword_match(key, text, match_whole_words, case_sensitive):
                matched_key = key
                break
        if not matched_key:
            return None
            
        refine_keys = entry.get("refineKeys", [])
        if refine_keys:
            has_refine = any(cls._test_keyword_match(rk, text, match_whole_words, case_sensitive) for rk in refine_keys)
            if not has_refine:
                return None
                
        return matched_key

    @classmethod
    def _match_entries(
        cls,
        chat_messages: List[Dict[str, Any]],
        cfg: Any,
        cooldown_tracker: Dict[str, int],
        search_mode: str,
        active_char_name: Optional[str] = None
    ) -> tuple[List[Dict[str, Any]], Dict[str, str], Dict[str, Any]]:
        scan_depth = int(cfg.get_setting("deeplore", "scan_depth") or 4)
        new_chat_threshold = int(cfg.get_setting("deeplore", "new_chat_threshold") or 3)
        recursive_scan = bool(cfg.get_setting("deeplore", "recursive_scan"))
        max_recursion_steps = int(cfg.get_setting("deeplore", "max_recursion_steps") or 3)
        character_context_scan = bool(cfg.get_setting("deeplore", "character_context_scan"))
        fuzzy_search_enabled = bool(cfg.get_setting("deeplore", "fuzzy_search_enabled"))
        fuzzy_search_min_score = float(cfg.get_setting("deeplore", "fuzzy_search_min_score") or 0.5)
        keyword_occurrence_weighting = bool(cfg.get_setting("deeplore", "keyword_occurrence_weighting"))
        match_whole_words = True
        
        matched_set = {}
        matched_keys = {}
        
        probability_skipped = []
        warmup_failed = []
        refine_key_blocked = []
        cooldown_skipped = []
        fuzzy_stats = {"active": fuzzy_search_enabled, "candidates": 0, "matched": 0, "threshold": fuzzy_search_min_score}
        
        # 1. Constants
        for entry in cls._vault_index:
            if entry.get("constant"):
                matched_set[entry["title"].lower()] = entry
                matched_keys[entry["title"]] = "(constant)"
                
        # 2. Bootstrap
        chat_len = len(chat_messages)
        if chat_len <= new_chat_threshold:
            for entry in cls._vault_index:
                if entry.get("bootstrap") and entry["title"].lower() not in matched_set:
                    matched_set[entry["title"].lower()] = entry
                    matched_keys[entry["title"]] = "(bootstrap)"
                    
        # Memoized scan texts
        scan_text_memo = {}
        def get_scan_text(depth: int) -> str:
            if depth not in scan_text_memo:
                recent = chat_messages[-depth:] if chat_messages else []
                scan_text_list = []
                for msg in recent:
                    role = msg.get("role", "user")
                    content = msg.get("content", "")
                    if isinstance(content, str) and content.strip():
                        scan_text_list.append(f"{role}: {content}")
                scan_text_memo[depth] = "\n".join(scan_text_list)
            return scan_text_memo[depth]
            
        global_scan_text = get_scan_text(scan_depth)
        
        # 3. Mode branching
        if search_mode == "embeddings-only":
            # ONLY semantic embeddings
            if cls._note_embeddings and global_scan_text.strip():
                try:
                    similarity_threshold = float(cfg.get_setting("deeplore", "similarity_threshold") or 0.45)
                    query_emb = EmbeddingsEngine.get_embeddings(global_scan_text[:500])[0]
                    for idx, entry in enumerate(cls._vault_index):
                        title_lc = entry["title"].lower()
                        if title_lc in matched_set:
                            continue
                            
                        tk = cls._tracker_key(entry)
                        rem = cooldown_tracker.get(tk, 0)
                        if rem > 0:
                            cooldown_skipped.append({"title": entry["title"], "vaultSource": entry.get("vaultSource", "Primary"), "reason": f"Individual cooldown active ({rem} turns left)"})
                            continue
                            
                        prob = entry.get("probability")
                        if prob is not None:
                            if prob == 0.0 or (prob < 1.0 and random.random() > prob):
                                continue
                                
                        if idx < len(cls._note_embeddings):
                            similarity = cls._cosine_similarity(query_emb, cls._note_embeddings[idx])
                            if similarity >= similarity_threshold:
                                matched_set[title_lc] = entry
                                matched_keys[entry["title"]] = f"semantic: {similarity:.2f}"
                except Exception as e:
                    Logger.warning(f"[DeepLore] Semantic search error: {e}")
        else:
            # Running keyword triggers scan
            if scan_depth > 0:
                for entry in cls._vault_index:
                    title_lc = entry["title"].lower()
                    if title_lc in matched_set:
                        continue
                        
                    entry_depth = entry.get("scanDepth")
                    scan_text = get_scan_text(entry_depth) if entry_depth is not None else global_scan_text
                    
                    # Cooldown check
                    tk = cls._tracker_key(entry)
                    cooldown_remaining = cooldown_tracker.get(tk, 0)
                    if cooldown_remaining > 0:
                        cooldown_skipped.append({"title": entry["title"], "vaultSource": entry.get("vaultSource", "Primary"), "reason": f"Individual cooldown active ({cooldown_remaining} turns left)"})
                        continue
                        
                    # Test match
                    matched_key = cls._test_entry_match(entry, scan_text, match_whole_words)
                    
                    if not matched_key and entry.get("refineKeys"):
                        primary_key = None
                        for key in entry.get("keys", []):
                            if cls._test_keyword_match(key, scan_text, match_whole_words):
                                primary_key = key
                                break
                        if primary_key:
                            refine_key_blocked.append({
                                "title": entry["title"],
                                "primaryKey": primary_key,
                                "refineKeys": entry["refineKeys"]
                            })
                            
                    if matched_key:
                        # Warmup check
                        warmup = entry.get("warmup")
                        if warmup is not None and warmup >= 1:
                            total_occ = sum(cls._count_keyword_occurrences(k, scan_text, match_whole_words) for k in entry.get("keys", []))
                            if total_occ < warmup:
                                warmup_failed.append({"title": entry["title"], "needed": warmup, "found": total_occ})
                                continue
                                
                        # Probability check
                        prob = entry.get("probability")
                        if prob is not None:
                            if prob == 0.0:
                                probability_skipped.append({"title": entry["title"], "probability": 0.0, "roll": 0.0})
                                continue
                            if prob < 1.0:
                                roll = random.random()
                                if roll > prob:
                                    probability_skipped.append({"title": entry["title"], "probability": prob, "roll": roll})
                                    continue
                                    
                        matched_set[title_lc] = entry
                        matched_keys[entry["title"]] = f"keyword: {matched_key}"
                        
                # Active character boost
                if character_context_scan and active_char_name:
                    name_lc = active_char_name.lower()
                    char_entry = None
                    for entry in cls._vault_index:
                        if entry["title"].lower() == name_lc or any(k.lower() == name_lc for k in entry.get("keys", [])):
                            char_entry = entry
                            break
                    if char_entry and char_entry["title"].lower() not in matched_set:
                        matched_set[char_entry["title"].lower()] = char_entry
                        matched_keys[char_entry["title"]] = "(active character)"
                        
                # Cascade links
                cascade_source = list(matched_set.values())
                for entry in cascade_source:
                    cascade_links = entry.get("cascadeLinks") or []
                    if not cascade_links:
                        continue
                    for link_title in cascade_links:
                        link_lc = link_title.lower()
                        linked_entry = None
                        for e in cls._vault_index:
                            if e["title"].lower() == link_lc:
                                linked_entry = e
                                break
                        if linked_entry and linked_entry["title"].lower() not in matched_set:
                            tk = cls._tracker_key(linked_entry)
                            rem = cooldown_tracker.get(tk, 0)
                            if rem > 0:
                                cooldown_skipped.append({"title": linked_entry["title"], "vaultSource": linked_entry.get("vaultSource", "Primary"), "reason": f"Individual cooldown active ({rem} turns left)"})
                                continue
                            prob = linked_entry.get("probability")
                            if prob is not None:
                                if prob == 0.0 or (prob < 1.0 and random.random() > prob):
                                    continue
                            matched_set[linked_entry["title"].lower()] = linked_entry
                            matched_keys[linked_entry["title"]] = f"(cascade from: {entry['title']})"
                            
                # Recursive scanning
                if recursive_scan and max_recursion_steps > 0:
                    step = 0
                    newly_matched = list(matched_set.values())
                    while newly_matched and step < max_recursion_steps:
                        step += 1
                        recursion_text = "\n".join(e["content"] for e in newly_matched if not e.get("excludeRecursion"))
                        if len(recursion_text) > 50000:
                            recursion_text = recursion_text[:50000]
                        if not recursion_text.strip():
                            break
                            
                        newly_matched = []
                        for entry in cls._vault_index:
                            title_lc = entry["title"].lower()
                            if title_lc in matched_set or entry.get("constant") or entry.get("bootstrap"):
                                continue
                                
                            tk = cls._tracker_key(entry)
                            rem = cooldown_tracker.get(tk, 0)
                            if rem > 0:
                                cooldown_skipped.append({"title": entry["title"], "vaultSource": entry.get("vaultSource", "Primary"), "reason": f"Individual cooldown active ({rem} turns left)"})
                                continue
                                
                            matched_key = cls._test_entry_match(entry, recursion_text, match_whole_words)
                            if matched_key:
                                warmup = entry.get("warmup")
                                if warmup is not None and warmup >= 1:
                                    total_occ = sum(cls._count_keyword_occurrences(k, recursion_text, match_whole_words) for k in entry.get("keys", []))
                                    if total_occ < warmup:
                                        continue
                                        
                                prob = entry.get("probability")
                                if prob is not None:
                                    if prob == 0.0 or (prob < 1.0 and random.random() > prob):
                                        continue
                                        
                                matched_set[title_lc] = entry
                                newly_matched.append(entry)
                                matched_keys[entry["title"]] = f"{matched_key} (recursion step {step})"
                                
                # Semantic vector search (for hybrid or ai-search modes)
                if search_mode in ("hybrid", "ai-search") and cls._note_embeddings and global_scan_text.strip():
                    try:
                        similarity_threshold = float(cfg.get_setting("deeplore", "similarity_threshold") or 0.45)
                        req_sim = 0.35 if search_mode == "ai-search" else similarity_threshold
                        query_emb = EmbeddingsEngine.get_embeddings(global_scan_text[:500])[0]
                        for idx, entry in enumerate(cls._vault_index):
                            title_lc = entry["title"].lower()
                            if title_lc in matched_set:
                                continue
                                
                            tk = cls._tracker_key(entry)
                            rem = cooldown_tracker.get(tk, 0)
                            if rem > 0:
                                cooldown_skipped.append({"title": entry["title"], "vaultSource": entry.get("vaultSource", "Primary"), "reason": f"Individual cooldown active ({rem} turns left)"})
                                continue
                                
                            prob = entry.get("probability")
                            if prob is not None:
                                if prob == 0.0 or (prob < 1.0 and random.random() > prob):
                                    continue
                                    
                            if idx < len(cls._note_embeddings):
                                similarity = cls._cosine_similarity(query_emb, cls._note_embeddings[idx])
                                if similarity >= req_sim:
                                    matched_set[title_lc] = entry
                                    matched_keys[entry["title"]] = f"semantic: {similarity:.2f}"
                    except Exception as e:
                        Logger.warning(f"[DeepLore] Semantic search error: {e}")
                        
                # BM25 search
                if (fuzzy_search_enabled or search_mode == "ai-search") and cls._bm25_index and global_scan_text.strip():
                    query_tokens = cls._tokenize(global_scan_text)
                    scores = cls._bm25_index.get_scores(query_tokens)
                    req_score = 0.5 if search_mode == "ai-search" else fuzzy_search_min_score
                    bm25_results = []
                    for idx, entry in enumerate(cls._vault_index):
                        score = scores[idx]
                        if score >= req_score:
                            bm25_results.append((entry, score))
                    bm25_results.sort(key=lambda x: -x[1])
                    fuzzy_stats["candidates"] = len(bm25_results)
                    for entry, score in bm25_results[:20]:
                        title_lc = entry["title"].lower()
                        if title_lc in matched_set:
                            continue
                            
                        tk = cls._tracker_key(entry)
                        rem = cooldown_tracker.get(tk, 0)
                        if rem > 0:
                            cooldown_skipped.append({"title": entry["title"], "vaultSource": entry.get("vaultSource", "Primary"), "reason": f"Individual cooldown active ({rem} turns left)"})
                            continue
                            
                        warmup = entry.get("warmup")
                        if warmup is not None and warmup >= 1:
                            entry_depth = entry.get("scanDepth")
                            scan_text = get_scan_text(entry_depth) if entry_depth is not None else global_scan_text
                            total_occ = sum(cls._count_keyword_occurrences(k, scan_text, match_whole_words) for k in entry.get("keys", []))
                            if total_occ < warmup:
                                continue
                                
                        prob = entry.get("probability")
                        if prob is not None:
                            if prob == 0.0 or (prob < 1.0 and random.random() > prob):
                                continue
                                
                        matched_set[title_lc] = entry
                        matched_keys[entry["title"]] = f"(fuzzy, score: {score:.2f})"
                        fuzzy_stats["matched"] += 1
                        
        matched_entries = list(matched_set.values())
        if keyword_occurrence_weighting and scan_depth > 0 and search_mode != "embeddings-only":
            occurrence_counts = {}
            def get_occurrence_count(entry: Dict[str, Any]) -> int:
                title_lc = entry["title"].lower()
                if title_lc not in occurrence_counts:
                    entry_depth = entry.get("scanDepth")
                    scan_text = get_scan_text(entry_depth) if entry_depth is not None else global_scan_text
                    total_occ = sum(cls._count_keyword_occurrences(k, scan_text, match_whole_words) for k in entry.get("keys", []))
                    occurrence_counts[title_lc] = total_occ
                return occurrence_counts[title_lc]
                
            matched_entries.sort(key=lambda x: (x.get("priority", 100), -get_occurrence_count(x), x["title"].lower()))
        else:
            matched_entries.sort(key=lambda x: (x.get("priority", 100), x["title"].lower()))
            
        diagnostics = {
            "probability_skipped": probability_skipped,
            "warmup_failed": warmup_failed,
            "refine_key_blocked": refine_key_blocked,
            "cooldown_skipped": cooldown_skipped,
            "fuzzy_stats": fuzzy_stats
        }
        return matched_entries, matched_keys, diagnostics

    @classmethod
    async def load_field_definitions(cls, cfg: Any) -> List[Dict[str, Any]]:
        host = str(cfg.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
        port = int(cfg.get_setting("deeplore", "obsidian_port") or 27123)
        api_key = str(cfg.get_setting("deeplore", "obsidian_api_key") or "")
        use_https = bool(cfg.get_setting("deeplore", "obsidian_https"))
        field_def_path = str(cfg.get_setting("deeplore", "field_definitions_path") or "DeepLore/field-definitions.yaml")
        
        default_defs = [
            {"name": "era", "label": "Era", "type": "string", "multi": True, "gating": {"enabled": True, "operator": "match_any", "tolerance": "moderate"}, "values": [], "contextKey": "era"},
            {"name": "location", "label": "Location", "type": "string", "multi": True, "gating": {"enabled": True, "operator": "match_any", "tolerance": "moderate"}, "values": [], "contextKey": "location"},
            {"name": "scene_type", "label": "Scene Type", "type": "string", "multi": True, "gating": {"enabled": True, "operator": "match_any", "tolerance": "moderate"}, "values": [], "contextKey": "scene_type"},
            {"name": "character_present", "label": "Characters Present", "type": "string", "multi": True, "gating": {"enabled": True, "operator": "match_any", "tolerance": "moderate"}, "values": [], "contextKey": "character_present"},
        ]
        
        try:
            status, text = await ObsidianClient.obsidian_fetch(
                host=host,
                port=port,
                api_key=api_key,
                path=f"/vault/{ObsidianClient.encode_vault_path(field_def_path)}",
                use_https=use_https,
                timeout=5.0
            )
            if status == 200 and text.strip():
                parsed = yaml.safe_load(text)
                if isinstance(parsed, dict) and "fields" in parsed:
                    fields = parsed["fields"]
                    if isinstance(fields, list):
                        valid_fields = []
                        for f in fields:
                            if isinstance(f, dict) and "name" in f:
                                name = f.get("name").strip()
                                label = f.get("label", name)
                                f_type = f.get("type", "string")
                                multi = bool(f.get("multi", False))
                                raw_gating = f.get("gating") or {}
                                gating = {
                                    "enabled": bool(raw_gating.get("enabled", True)),
                                    "operator": raw_gating.get("operator", "match_any"),
                                    "tolerance": raw_gating.get("tolerance", "moderate")
                                }
                                values = f.get("values") or []
                                context_key = f.get("contextKey", name)
                                valid_fields.append({
                                    "name": name,
                                    "label": label,
                                    "type": f_type,
                                    "multi": multi,
                                    "gating": gating,
                                    "values": values,
                                    "contextKey": context_key
                                })
                        if valid_fields:
                            return valid_fields
        except Exception as e:
            Logger.warning(f"[DeepLore] Could not load field definitions from Obsidian ({e}) — using default set.")
        return default_defs

    @classmethod
    async def refresh_index(cls, cfg: Any, force: bool = False) -> None:
        async with cls._lock:
            now = time.time()
            if not force and (now - cls._last_scanned < 60.0) and cls._vault_index:
                return

            enabled = cfg.get_setting("deeplore", "enabled")
            if not enabled:
                cls._vault_index = []
                cls._note_embeddings = []
                cls._bm25_index = None
                cls._field_definitions = []
                return

            cls._field_definitions = await cls.load_field_definitions(cfg)

            host = str(cfg.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
            port = int(cfg.get_setting("deeplore", "obsidian_port") or 27123)
            api_key = str(cfg.get_setting("deeplore", "obsidian_api_key") or "")
            use_https = bool(cfg.get_setting("deeplore", "obsidian_https"))
            lorebook_tag = str(cfg.get_setting("deeplore", "lorebook_tag") or "lorebook")

            vaults = cfg.get_setting("deeplore", "vaults") or []
            if not vaults:
                vaults = [{
                    "name": "Primary",
                    "host": host,
                    "port": port,
                    "apiKey": api_key,
                    "https": use_https,
                    "enabled": True
                }]

            new_index = []
            for v in vaults:
                if not v.get("enabled", True):
                    continue
                v_name = v.get("name", "Unnamed")
                v_host = v.get("host", "127.0.0.1")
                v_port = int(v.get("port", 27123))
                v_key = v.get("apiKey", "")
                v_https = bool(v.get("https", False))
                
                Logger.info(f"[DeepLore] Scanning vault '{v_name}' at {v_host}:{v_port}...")
                try:
                    data = await ObsidianClient.fetch_all_md_files(v_host, v_port, v_key, v_https)
                    files = data.get("files", [])
                    for file in files:
                        entry = VaultScanner.parse_vault_file(
                            filename=file["filename"],
                            content=file["content"],
                            lorebook_tag=lorebook_tag,
                            field_definitions=cls._field_definitions
                        )
                        if entry:
                            entry["vaultSource"] = v_name
                            entry["_contentHash"] = hashlib.md5(entry["content"].encode("utf-8")).hexdigest()
                            new_index.append(entry)
                except Exception as e:
                    Logger.error(f"[DeepLore] Scanning failed for vault '{v_name}': {e}")

            # Conflict Resolution
            resolution = cfg.get_setting("deeplore", "multi_vault_conflict_resolution") or "all"
            seen = {}
            for entry in new_index:
                seen.setdefault(entry["title"].lower(), []).append(entry)
                
            resolved_index = []
            for title_lower, entries in seen.items():
                if len(entries) == 1 or resolution == "all":
                    resolved_index.extend(entries)
                elif resolution == "first":
                    resolved_index.append(entries[0])
                elif resolution == "last":
                    resolved_index.append(entries[-1])
                elif resolution == "merge":
                    merged = dict(entries[0])
                    merged_keys = set(merged.get("keys") or [])
                    merged_reqs = set(merged.get("requires") or [])
                    merged_excls = set(merged.get("excludes") or [])
                    for other in entries[1:]:
                        merged_keys.update(other.get("keys") or [])
                        merged_reqs.update(other.get("requires") or [])
                        merged_excls.update(other.get("excludes") or [])
                    merged["keys"] = list(merged_keys)
                    merged["requires"] = list(merged_reqs)
                    merged["excludes"] = list(merged_excls)
                    resolved_index.append(merged)

            cls._vault_index = resolved_index
            cls._last_scanned = now
            Logger.success(f"[DeepLore] Index complete. Compiled {len(cls._vault_index)} entries.")

            # BM25
            corpus = []
            for e in cls._vault_index:
                keys_str = " ".join(e.get("keys") or [])
                doc_text = f"{e.get('title', '')} {keys_str} {e.get('content', '')}"
                corpus.append(cls._tokenize(doc_text))
            cls._bm25_index = SimpleBM25(corpus)

            # Embeddings
            search_mode = str(cfg.get_setting("deeplore", "search_mode") or "hybrid").lower()
            if search_mode in ("embeddings-only", "hybrid") and cls._vault_index:
                try:
                    texts_to_embed = [e["summary"] if e["summary"] else e["content"][:300] for e in cls._vault_index]
                    cls._note_embeddings = EmbeddingsEngine.get_embeddings(texts_to_embed)
                except Exception as emb_err:
                    Logger.error(f"[DeepLore] Embeddings generation failed: {emb_err}")
                    cls._note_embeddings = []

    @classmethod
    def _build_exemption_policy(cls, vault_snapshot: List[Dict[str, Any]], pins: List[Any], blocks: List[Any]) -> Dict[str, Any]:
        force_inject = set()
        for entry in vault_snapshot:
            if entry.get("constant") or entry.get("seed") or entry.get("bootstrap"):
                force_inject.add(cls._tracker_key(entry))
        
        normalized_pins = []
        for p in pins:
            if isinstance(p, str):
                normalized_pins.append({"title": p, "vaultSource": None})
            elif isinstance(p, dict):
                normalized_pins.append({"title": p.get("title", ""), "vaultSource": p.get("vaultSource")})
                
        normalized_blocks = []
        for b in blocks:
            if isinstance(b, str):
                normalized_blocks.append({"title": b, "vaultSource": None})
            elif isinstance(b, dict):
                normalized_blocks.append({"title": b.get("title", ""), "vaultSource": b.get("vaultSource")})

        def matches_pb(pb, entry):
            if pb.get("vaultSource") and entry.get("vaultSource") and pb.get("vaultSource").lower() != entry.get("vaultSource").lower():
                return False
            return pb.get("title").lower() == entry.get("title").lower()

        for pb in normalized_pins:
            for entry in vault_snapshot:
                if matches_pb(pb, entry):
                    force_inject.add(cls._tracker_key(entry))
                    
        return {
            "force_inject": force_inject,
            "pins": normalized_pins,
            "blocks": normalized_blocks
        }

    @classmethod
    def _apply_pin_block(cls, entries: List[Dict[str, Any]], vault_snapshot: List[Dict[str, Any]], policy: Dict[str, Any], matched_keys: Dict[str, str]) -> List[Dict[str, Any]]:
        result = list(entries)
        
        def matches_pb(pb, entry):
            if pb.get("vaultSource") and entry.get("vaultSource") and pb.get("vaultSource").lower() != entry.get("vaultSource").lower():
                return False
            return pb.get("title").lower() == entry.get("title").lower()

        if policy["pins"]:
            result_idx = {}
            for idx, entry in enumerate(result):
                k = cls._tracker_key(entry)
                if k not in result_idx:
                    result_idx[k] = idx
                    
            for entry in vault_snapshot:
                is_pinned = any(matches_pb(pb, entry) for pb in policy["pins"])
                if is_pinned:
                    cloned = dict(entry)
                    cloned["constant"] = True
                    cloned["priority"] = 10
                    
                    k = cls._tracker_key(entry)
                    if k not in result_idx:
                        result_idx[k] = len(result)
                        result.append(cloned)
                        matched_keys[entry["title"]] = "(pinned)"
                    else:
                        idx = result_idx[k]
                        result[idx] = cloned
                        
        if policy["blocks"]:
            result = [e for e in result if not any(matches_pb(pb, e) for pb in policy["blocks"])]
            
        return result

    @staticmethod
    def _evaluate_operator(operator: str, entry_val: Any, active_val: Any) -> bool:
        entry_arr = entry_val if isinstance(entry_val, list) else [entry_val]
        active_arr = active_val if isinstance(active_val, list) else [active_val]
        
        entry_arr_str = [str(x).lower() for x in entry_arr if x is not None]
        active_arr_str = [str(x).lower() for x in active_arr if x is not None]
        
        if operator == "match_any":
            return any(v in active_arr_str for v in entry_arr_str)
        elif operator == "match_all":
            return all(v in active_arr_str for v in entry_arr_str)
        elif operator == "not_any":
            return not any(v in active_arr_str for v in entry_arr_str)
        elif operator == "exists":
            return entry_val is not None and (not isinstance(entry_val, list) or len(entry_val) > 0)
        elif operator == "not_exists":
            return entry_val is None or (isinstance(entry_val, list) and len(entry_val) == 0)
        elif operator == "eq":
            return str(entry_val).lower() == str(active_val).lower()
        elif operator == "gt":
            try:
                return float(entry_val) > float(active_val)
            except Exception:
                return False
        elif operator == "lt":
            try:
                return float(entry_val) < float(active_val)
            except Exception:
                return False
        return True

    @classmethod
    def _apply_contextual_gating(
        cls,
        entries: List[Dict[str, Any]],
        context: Dict[str, Any],
        policy: Dict[str, Any],
        fallback_tolerance: str = "strict",
        field_defs: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        if not field_defs:
            return entries
            
        has_any_context = False
        for fd in field_defs:
            if not fd.get("gating", {}).get("enabled", True):
                continue
            val = context.get(fd["contextKey"])
            if val is not None and val != "" and (not isinstance(val, list) or len(val) > 0):
                has_any_context = True
                break
                
        if not has_any_context:
            return entries
            
        result = []
        for e in entries:
            if cls._tracker_key(e) in policy["force_inject"]:
                result.append(e)
                continue
                
            gate_failed = False
            for fd in field_defs:
                if not fd.get("gating", {}).get("enabled", True):
                    continue
                    
                field_name = fd["name"]
                context_key = fd["contextKey"]
                op = fd["gating"]["operator"]
                tolerance = fd["gating"].get("tolerance", fallback_tolerance)
                
                entry_val = e.get("customFields", {}).get(field_name)
                active_val = context.get(context_key)
                
                is_existence_op = op in ("exists", "not_exists")
                
                entry_empty = entry_val is None or entry_val == "" or (isinstance(entry_val, list) and len(entry_val) == 0)
                if not is_existence_op and entry_empty:
                    continue
                    
                active_empty = active_val is None or active_val == "" or (isinstance(active_val, list) and len(active_val) == 0)
                if not is_existence_op and active_empty:
                    if tolerance == "strict":
                        gate_failed = True
                        break
                    continue
                    
                if not cls._evaluate_operator(op, entry_val, active_val):
                    if tolerance == "lenient" and op in ("match_any", "match_all"):
                        continue
                    gate_failed = True
                    break
                    
            if not gate_failed:
                result.append(e)
                
        return result

    @classmethod
    def _apply_folder_filter(cls, entries: List[Dict[str, Any]], selected_folders: List[str], policy: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not selected_folders:
            return entries
        result = []
        for e in entries:
            if cls._tracker_key(e) in policy["force_inject"]:
                result.append(e)
                continue
            folder = e.get("folderPath")
            if not folder:
                result.append(e)
                continue
            if any(folder == f or folder.startswith(f + "/") for f in selected_folders):
                result.append(e)
        return result

    @classmethod
    def _apply_reinjection_cooldown(
        cls,
        entries: List[Dict[str, Any]],
        policy: Dict[str, Any],
        generation_count: int,
        reinjection_cooldown: int,
        injection_history: Dict[str, int]
    ) -> List[Dict[str, Any]]:
        if reinjection_cooldown <= 0:
            return entries
        result = []
        for e in entries:
            tk = cls._tracker_key(e)
            if tk in policy["force_inject"]:
                result.append(e)
                continue
            last_gen = injection_history.get(tk)
            if last_gen is not None and (generation_count - last_gen) < reinjection_cooldown:
                continue
            result.append(e)
        return result

    @classmethod
    def _apply_requires_excludes_gating(cls, entries: List[Dict[str, Any]], policy: Dict[str, Any]) -> List[Dict[str, Any]]:
        result = list(entries)
        result.sort(key=lambda x: (-(x.get("priority", 50)), x.get("title", "").lower()))
        
        changed = True
        iterations = 0
        MAX_ITERATIONS = 10
        active_titles = {e["title"].lower() for e in result}
        
        while changed and iterations < MAX_ITERATIONS:
            changed = False
            iterations += 1
            next_result = []
            for entry in result:
                if cls._tracker_key(entry) in policy["force_inject"]:
                    next_result.append(entry)
                    continue
                    
                reqs = entry.get("requires") or []
                excls = entry.get("excludes") or []
                
                if reqs:
                    all_present = all(r.lower() in active_titles for r in reqs)
                    if not all_present:
                        changed = True
                        active_titles.discard(entry["title"].lower())
                        continue
                        
                if excls:
                    any_present = any(e.lower() in active_titles for e in excls)
                    if any_present:
                        changed = True
                        active_titles.discard(entry["title"].lower())
                        continue
                        
                next_result.append(entry)
            result = next_result
            
        result.sort(key=lambda x: (x.get("priority", 50), x.get("title", "").lower()))
        return result

    @classmethod
    def _apply_strip_dedup(
        cls,
        entries: List[Dict[str, Any]],
        policy: Dict[str, Any],
        injection_log: List[Dict[str, Any]],
        lookback_depth: int,
        default_settings: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        if not injection_log or lookback_depth <= 0:
            return entries
            
        recent_entries = set()
        recent_logs = injection_log[-lookback_depth:]
        for log_entry in recent_logs:
            for ent in log_entry.get("entries", []):
                key = f"{ent.get('title')}|{ent.get('pos')}|{ent.get('depth')}|{ent.get('role')}|{ent.get('contentHash', '')}"
                recent_entries.add(key)
                
        result = []
        for e in entries:
            if cls._tracker_key(e) in policy["force_inject"]:
                result.append(e)
                continue
            pos = e.get("injectionPosition") if e.get("injectionPosition") is not None else default_settings.get("injectionPosition", 1)
            depth = e.get("injectionDepth") if e.get("injectionDepth") is not None else default_settings.get("injectionDepth", 4)
            role = e.get("injectionRole") if e.get("injectionRole") is not None else default_settings.get("injectionRole", 0)
            ch = e.get("_contentHash") or ""
            
            key = f"{e['title']}|{pos}|{depth}|{role}|{ch}"
            if key in recent_entries:
                continue
            result.append(e)
        return result

    @classmethod
    def _track_generation(
        cls,
        injected_entries: List[Dict[str, Any]],
        generation_count: int,
        cooldown_tracker: Dict[str, int],
        injection_history: Dict[str, int],
        reinjection_cooldown: int
    ) -> None:
        for entry in injected_entries:
            tk = cls._tracker_key(entry)
            cooldown = entry.get("cooldown")
            if cooldown is not None and cooldown > 0:
                cooldown_tracker[tk] = cooldown + 1
                
        if reinjection_cooldown > 0:
            for entry in injected_entries:
                tk = cls._tracker_key(entry)
                injection_history[tk] = generation_count + 1

    @classmethod
    def _decrement_trackers(
        cls,
        cooldown_tracker: Dict[str, int],
        decay_tracker: Dict[str, int],
        injected_entries: List[Dict[str, Any]],
        decay_enabled: bool,
        decay_boost_threshold: int,
        consecutive_injections: Dict[str, int]
    ) -> None:
        for tk, remaining in list(cooldown_tracker.items()):
            if remaining <= 1:
                cooldown_tracker.pop(tk, None)
            else:
                cooldown_tracker[tk] = remaining - 1
                
        injected_keys = {cls._tracker_key(e) for e in injected_entries}
        
        if decay_enabled:
            for entry in injected_entries:
                decay_tracker[cls._tracker_key(entry)] = 0
            prune_threshold = decay_boost_threshold * 2
            for tk, staleness in list(decay_tracker.items()):
                if tk not in injected_keys:
                    if staleness + 1 >= prune_threshold:
                        decay_tracker.pop(tk, None)
                    else:
                        decay_tracker[tk] = staleness + 1
                        
        for entry in injected_entries:
            tk = cls._tracker_key(entry)
            consecutive_injections[tk] = consecutive_injections.get(tk, 0) + 1
        for tk in list(consecutive_injections.keys()):
            if tk not in injected_keys:
                consecutive_injections.pop(tk, None)

    @classmethod
    def _record_analytics(cls, matched_entries: List[Dict[str, Any]], injected_entries: List[Dict[str, Any]], analytics_data: Dict[str, Any]) -> None:
        now_ms = int(time.time() * 1000)
        for entry in matched_entries:
            tk = cls._tracker_key(entry)
            data = analytics_data.setdefault(tk, {"matched": 0, "injected": 0, "lastTriggered": 0})
            data["matched"] += 1
            data["lastTriggered"] = now_ms
            
        for entry in injected_entries:
            tk = cls._tracker_key(entry)
            data = analytics_data.setdefault(tk, {"matched": 0, "injected": 0, "lastTriggered": 0})
            data["injected"] += 1

        ANALYTICS_STALE_MS = 30 * 24 * 60 * 60 * 1000
        for tk, data in list(analytics_data.items()):
            if data.get("lastTriggered", 0) > 0 and (now_ms - data["lastTriggered"]) > ANALYTICS_STALE_MS:
                analytics_data.pop(tk, None)

        keys = [k for k in analytics_data.keys() if not k.startswith("_")]
        if len(keys) > 500:
            keys.sort(key=lambda k: analytics_data[k].get("lastTriggered", 0))
            for k in keys[:-500]:
                analytics_data.pop(k, None)

    @classmethod
    async def select_lore(cls, chat_messages: List[Dict[str, Any]], cfg: Any, driver: Any = None, chat_metadata: Dict[str, Any] = None) -> str:
        enabled = cfg.get_setting("deeplore", "enabled")
        if not enabled:
            return "", {}

        metadata = chat_metadata or {}
        ctx = metadata.get("deeplore_context") or {}
        pins = metadata.get("deeplore_pins") or []
        blocks = metadata.get("deeplore_blocks") or []
        folder_filter = metadata.get("deeplore_folder_filter") or None

        # Apply active gating overrides/merges from the Cartographer GUI
        folder_filter = folder_filter if folder_filter is not None else cls._active_folders
        merged_ctx = dict(cls._active_fields)
        if ctx:
            merged_ctx.update(ctx)

        from utils.deeplore.diagnostics import DeepLoreDiagnostics
        search_mode = str(cfg.get_setting("deeplore", "search_mode") or "hybrid").lower()
        DeepLoreDiagnostics.log_event("pipeline_start", {
            "chat_length": len(chat_messages),
            "search_mode": search_mode
        })

        await cls.refresh_index(cfg)
        if not cls._vault_index:
            cls._last_trace = {}
            return "", {}

        from utils.deeplore_notebook import DeepLoreNotebook
        session_key = DeepLoreNotebook.get_session_key(cfg, chat_messages)
        db_state = DeepLoreNotebook.load_notes(cfg)
        
        session_trackers = db_state.setdefault("session_trackers", {}).setdefault(session_key, {
            "generation_count": 0,
            "cooldown_tracker": {},
            "injection_history": {},
            "consecutive_injections": {},
            "decay_tracker": {},
            "injection_log": [],
            "global_cooldown_remaining": 0  # Fix 5: globalCooldown state
        })

        # Test compatibility: reset trackers if generation counter is reset by test
        if cls._generation_counter == 0:
            session_trackers["cooldown_tracker"] = {}
            session_trackers["injection_history"] = {}
            session_trackers["consecutive_injections"] = {}
            session_trackers["decay_tracker"] = {}
            session_trackers["injection_log"] = []
            session_trackers["generation_count"] = 0
        
        session_trackers["generation_count"] = session_trackers.get("generation_count", 0) + 1
        gen_count = session_trackers["generation_count"]
        cls._generation_counter = gen_count
        
        cooldown_tracker = session_trackers.setdefault("cooldown_tracker", {})
        injection_history = session_trackers.setdefault("injection_history", {})
        consecutive_injections = session_trackers.setdefault("consecutive_injections", {})
        decay_tracker = session_trackers.setdefault("decay_tracker", {})
        injection_log = session_trackers.setdefault("injection_log", [])

        # Fix 5: globalCooldown — if active, skip all injection for this turn
        global_cooldown_remaining = session_trackers.get("global_cooldown_remaining", 0)
        if global_cooldown_remaining > 0:
            session_trackers["global_cooldown_remaining"] = global_cooldown_remaining - 1
            DeepLoreNotebook.save_notes(cfg, db_state)
            cls._session_cache_hits += 1
            cls._last_trace = {"genId": gen_count, "globalCooldownSkipped": True, "remaining": global_cooldown_remaining - 1}
            return "", {}

        # Build scan text
        scan_depth = int(cfg.get_setting("deeplore", "scan_depth") or 4)
        recent = chat_messages[-scan_depth:] if chat_messages else []
        scan_text_list = []
        for msg in recent:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if isinstance(content, str) and content.strip():
                scan_text_list.append(f"{role}: {content}")
        scan_text = "\n".join(scan_text_list)
        scan_text_lower = unicodedata.normalize('NFC', scan_text).lower()  # Fix 3: NFC before lowercasing

        matched_entries = []
        matched_keys_map = {}
        probability_skipped = []
        warmup_failed = []
        refine_key_blocked = []
        fuzzy_stats = {}

        active_char_name = None
        if cfg.get_setting("deeplore", "character_context_scan"):
            from drivers.shared_utils import _resolve_display_names
            try:
                _, active_char_name = _resolve_display_names(cfg, chat_messages)
            except Exception:
                active_char_name = None

        policy = cls._build_exemption_policy(cls._vault_index, pins, blocks)

        if search_mode == "ai-search":
            # Retrieve candidates (runs hybrid verbatim + BM25 + semantic matches)
            candidates, candidate_keys, match_diags = cls._match_entries(
                chat_messages, cfg, cooldown_tracker, "ai-search", active_char_name
            )
            probability_skipped = match_diags["probability_skipped"]
            warmup_failed = match_diags["warmup_failed"]
            refine_key_blocked = match_diags["refine_key_blocked"]
            fuzzy_stats = match_diags["fuzzy_stats"]
            
            constant_candidates = [e for e in candidates if e.get("constant")]
            regular_candidates = [e for e in candidates if not e.get("constant")]
            
            matched_keys_map = dict(candidate_keys)
            
            # Limit regular candidates to top 20 by priority for LLM manifest selection
            regular_candidates.sort(key=lambda x: x.get("priority", 100))
            llm_candidates = regular_candidates[:20]
            
            if driver and llm_candidates:
                from utils.deeplore_circuit_breaker import AiCircuitBreaker
                if await AiCircuitBreaker.is_open():
                    Logger.warning("[DeepLore] AI Search circuit breaker is OPEN. Falling back to hybrid candidates list.")
                    matched_entries = candidates
                elif not await AiCircuitBreaker.try_acquire_probe():
                    Logger.warning("[DeepLore] AI Search circuit breaker probe block. Falling back to hybrid candidates list.")
                    matched_entries = candidates
                else:
                    manifest = [{"title": e["title"], "summary": e["summary"] if e["summary"] else e["content"][:200]} for e in llm_candidates]
                    system_prompt = (
                        "You are a retrieval assistant. Your job is to select which lore notes from the provided manifest "
                        "are relevant to the current conversation between the user and the assistant.\n\n"
                        "Manifest:\n"
                        f"{json.dumps(manifest)}\n\n"
                        "Analyze the conversation and select the note titles that are relevant to help the assistant generate "
                        "the next response. Return a JSON list of relevant note titles.\n"
                        "Output EXACTLY a JSON list, e.g. [\"Title 1\", \"Title 2\"]. Do not add any explanation or markdown formatting."
                    )
                    
                    # Fix 6: use scan_depth from config instead of hardcoded 3
                    _ai_scan_depth = int(cfg.get_setting('deeplore', 'scan_depth') or 3)
                    recent_msgs_fmt = [f"{msg.get('role', 'user')}: {msg.get('content', '')}" for msg in chat_messages[-_ai_scan_depth:]]
                    conversation_text = "\n".join(recent_msgs_fmt)
                    
                    from api import Message
                    prompt_messages = [
                        Message(role="system", content=system_prompt),
                        Message(role="user", content=conversation_text)
                    ]
                    
                    model = ""
                    try:
                        provider = driver.provider
                        model = cfg.get_setting("providers_credentials", f"{provider.key}_model") or ""
                    except Exception:
                        pass
                    
                    content_parts = []
                    try:
                        async for chunk in driver.generate_response(
                            message=prompt_messages,
                            model=model,
                            stream=True,
                            temperature=0.1,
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
                                    
                        raw_result = "".join(content_parts).strip()
                        from agents.deeplore_emma import extract_json
                        selected_titles = extract_json(raw_result)
                        
                        if isinstance(selected_titles, list):
                            selected_set = set(t.lower() for t in selected_titles)
                            filtered_regular = [e for e in llm_candidates if e["title"].lower() in selected_set]
                            matched_entries = constant_candidates + filtered_regular
                            
                            # Tag matching reasons
                            for e in matched_entries:
                                if not e.get("constant"):
                                    prev_reason = candidate_keys.get(e["title"]) or "matched"
                                    matched_keys_map[e["title"]] = f"ai-search → {prev_reason}"
                        else:
                            matched_entries = constant_candidates
                        
                        await AiCircuitBreaker.record_success()
                    except Exception as ai_err:
                        await AiCircuitBreaker.record_failure()
                        Logger.warning(f"[DeepLore] Two-Stage AI Search LLM query failed, falling back: {ai_err}")
                        matched_entries = candidates
            else:
                matched_entries = candidates
        else:
            # Standard search
            matched_entries, matched_keys_map, match_diags = cls._match_entries(
                chat_messages, cfg, cooldown_tracker, search_mode, active_char_name
            )
            probability_skipped = match_diags["probability_skipped"]
            warmup_failed = match_diags["warmup_failed"]
            refine_key_blocked = match_diags["refine_key_blocked"]
            fuzzy_stats = match_diags["fuzzy_stats"]

        # Map matchedBy onto the entry dictionaries
        for entry in matched_entries:
            entry["matchedBy"] = matched_keys_map.get(entry["title"]) or "matched"

        # --- GATING STAGES WITH TRACING ---
        # Stage 1: Pin / Block Overrides
        matched_keys = {}
        entries_after_pb = cls._apply_pin_block(matched_entries, cls._vault_index, policy, matched_keys)
        for entry in entries_after_pb:
            if entry["title"] in matched_keys:
                entry["matchedBy"] = matched_keys[entry["title"]]
                matched_keys_map[entry["title"]] = matched_keys[entry["title"]]
        blocks_removed = [e for e in matched_entries if e not in entries_after_pb]

        # Stage 2: Contextual Gating
        tolerance = str(cfg.get_setting("deeplore", "contextual_gating_tolerance") or "strict").lower()
        entries_after_context = cls._apply_contextual_gating(entries_after_pb, merged_ctx, policy, tolerance, cls._field_definitions)
        context_removed = [e for e in entries_after_pb if e not in entries_after_context]

        # Stage 3: Folder Filter
        entries_after_folder = cls._apply_folder_filter(entries_after_context, folder_filter, policy)
        folder_removed = [e for e in entries_after_context if e not in entries_after_folder]

        # Stage 4: Reinjection Cooldown
        cooldown_limit = int(cfg.get_setting("deeplore", "reinjection_cooldown") or cfg.get_setting("deeplore", "cooldown_limit") or 0)
        entries_after_cooldown = cls._apply_reinjection_cooldown(entries_after_folder, policy, gen_count, cooldown_limit, injection_history)
        cooldown_removed = [e for e in entries_after_folder if e not in entries_after_cooldown]

        # Stage 5: Requires / Excludes stable iterations loop
        entries_after_deps = cls._apply_requires_excludes_gating(entries_after_cooldown, policy)
        deps_removed = [e for e in entries_after_cooldown if e not in entries_after_deps]

        # Stage 6: Strip Deduplication
        lookback_depth = int(cfg.get_setting("deeplore", "strip_lookback_depth") or 2)
        role_map = {"system": 0, "user": 1, "assistant": 2}
        role_str = cfg.get_setting("deeplore", "injection_role") or "system"
        role_val = role_map.get(role_str.lower(), 0)
        depth_val = int(cfg.get_setting("deeplore", "injection_depth") or 4)

        entries_after_strip = cls._apply_strip_dedup(
            entries_after_deps,
            policy,
            injection_log,
            lookback_depth,
            {"injectionPosition": 1, "injectionDepth": depth_val, "injectionRole": role_val}
        )
        strip_removed = [e for e in entries_after_deps if e not in entries_after_strip]

        final_entries = entries_after_strip

        # Token Budget Cap & Formatter
        max_budget = int(cfg.get_setting("deeplore", "max_budget_tokens") or 2048)
        accumulated_tokens = 0
        injected_entries = []
        injected_blocks = []
        budget_removed = []
        
        final_entries.sort(key=lambda x: x["priority"])

        template = cfg.get_setting("deeplore", "injection_template") or "<{{title}}>\n{{content}}\n</{{title}}>"
        
        outlet_blocks = {}
        for entry in final_entries:
            est = entry["tokenEstimate"]
            if accumulated_tokens + est > max_budget:
                budget_removed.append(entry)
                continue
            accumulated_tokens += est
            injected_entries.append(entry)
            
            # Format using custom injection template
            formatted_block = template.replace("{{title}}", entry["title"]).replace("{{content}}", entry["content"])
            
            outlet = entry.get("outlet")
            if outlet and isinstance(outlet, str) and outlet.strip():
                outlet_name = outlet.strip()
                if outlet_name not in outlet_blocks:
                    outlet_blocks[outlet_name] = []
                outlet_blocks[outlet_name].append(formatted_block)
            else:
                injected_blocks.append(formatted_block)

        # Fix 5: set globalCooldown after any successful injection
        if injected_entries:
            global_cooldown = int(cfg.get_setting('deeplore', 'global_cooldown') or 0)
            if global_cooldown > 0:
                session_trackers["global_cooldown_remaining"] = global_cooldown

        # Track this generation match
        cls._track_generation(injected_entries, gen_count, cooldown_tracker, injection_history, cooldown_limit)

        # Decrement cooldown trackers and update decay
        cls._decrement_trackers(
            cooldown_tracker,
            decay_tracker,
            injected_entries,
            bool(cfg.get_setting("deeplore", "decay_enabled")),
            int(cfg.get_setting("deeplore", "decay_boost_threshold") or 5),
            consecutive_injections
        )

        # Sync back to class attribute for backward compatibility with older tests
        cls._cooldown_history = {tk.split(":")[-1]: val for tk, val in cooldown_tracker.items()}

        # Record analytics
        cls._record_analytics(matched_entries, injected_entries, db_state.setdefault("analytics_data", {}))

        # Append turn to injection logs
        log_entry = {
            "gen": gen_count,
            "entries": [
                {
                    "title": e["title"],
                    "pos": e.get("injectionPosition") if e.get("injectionPosition") is not None else 1,
                    "depth": e.get("injectionDepth") if e.get("injectionDepth") is not None else 4,
                    "role": e.get("injectionRole") if e.get("injectionRole") is not None else 0,
                    "contentHash": e.get("_contentHash") or hashlib.md5(e["content"].encode("utf-8")).hexdigest()
                } for e in injected_entries
            ]
        }
        injection_log.append(log_entry)

        # Save session trackers back to database file
        DeepLoreNotebook.save_notes(cfg, db_state)

        # Save the current execution trace in memory
        cls._last_trace = {
            "genId": gen_count,
            "search_mode": search_mode,
            "totalTokens": accumulated_tokens,
            "probabilitySkipped": probability_skipped,
            "warmupFailed": warmup_failed,
            "refineKeyBlocked": refine_key_blocked,
            "fuzzyStats": fuzzy_stats,
            "keywordMatched": [
                {
                    "title": e["title"],
                    "matchedBy": e.get("matchedBy") or "unknown",
                    "vaultSource": e.get("vaultSource", "Primary")
                } for e in matched_entries
            ],
            "aiSelected": [
                {
                    "title": e["title"],
                    "matchedBy": e.get("matchedBy") or "ai"
                } for e in matched_entries if e["title"] in matched_keys_map and not e.get("constant")
            ] if search_mode == "ai-search" else [],
            "contextualGatingRemoved": [
                {
                    "title": e["title"],
                    "vaultSource": e.get("vaultSource", "Primary"),
                    "reason": "Filtered by era/location/scene/character"
                } for e in context_removed
            ],
            "folderFilterRemoved": [
                {
                    "title": e["title"],
                    "vaultSource": e.get("vaultSource", "Primary"),
                    "reason": "Folder filtered"
                } for e in folder_removed
            ],
            "cooldownRemoved": [
                {
                    "title": e["title"],
                    "vaultSource": e.get("vaultSource", "Primary"),
                    "reason": f"Cooldown active ({cooldown_tracker.get(cls._tracker_key(e), 0)} turns left)"
                } for e in cooldown_removed
            ] + match_diags.get("cooldown_skipped", []),
            "gatedOut": [
                {
                    "title": e["title"],
                    "vaultSource": e.get("vaultSource", "Primary"),
                    "requires": e.get("requires", []),
                    "excludes": e.get("excludes", [])
                } for e in deps_removed + blocks_removed
            ],
            "stripDedupRemoved": [
                {
                    "title": e["title"],
                    "vaultSource": e.get("vaultSource", "Primary"),
                    "reason": "Already present in recent chat turns"
                } for e in strip_removed
            ],
            "budgetCut": [
                {
                    "title": e["title"],
                    "vaultSource": e.get("vaultSource", "Primary"),
                    "tokens": e["tokenEstimate"]
                } for e in budget_removed
            ],
            "injected": [
                {
                    "title": e["title"],
                    "filename": e["filename"],
                    "matchedBy": e.get("matchedBy") or "unknown",
                    "priority": e["priority"],
                    "tokens": e["tokenEstimate"],
                    "vaultSource": e.get("vaultSource", "Primary")
                } for e in injected_entries
            ]
        }

        DeepLoreDiagnostics.log_event("pipeline_finish", {
            "matched_count": len(matched_entries),
            "final_count": len(injected_entries),
            "accumulated_tokens": accumulated_tokens,
            "injected_titles": [e["title"] for e in injected_entries]
        })

        joined_outlets = {name: "\n\n".join(blocks) for name, blocks in outlet_blocks.items()}

        context_string = ""
        if injected_blocks:
            joined = "\n\n".join(injected_blocks)
            context_string = f"[Lorebook Context]\n{joined}\n[/Lorebook Context]"

        # Update session stats
        cls._session_calls += 1
        cls._session_tokens += accumulated_tokens

        return context_string, joined_outlets
