import re
import yaml
from typing import Dict, Any, List, Optional, Tuple
from utils.logger import Logger

class VaultScanner:
    @staticmethod
    def parse_frontmatter(content: str) -> Tuple[Dict[str, Any], str]:
        # Strip UTF-8 BOM
        content = content.lstrip("\ufeff")
        match = re.match(r"^---\r?\n([\s\S]*?)\r?\n---[ \t]*\r?\n?([\s\S]*)$", content)
        if not match:
            return {}, content
        
        yaml_text = match.group(1)
        body = match.group(2)
        try:
            frontmatter = yaml.safe_load(yaml_text)
            if not isinstance(frontmatter, dict):
                frontmatter = {}
        except Exception as e:
            Logger.warning(f"Failed to parse frontmatter YAML: {e}")
            frontmatter = {}
        return frontmatter, body

    @staticmethod
    def extract_title(body: str, filename: str) -> str:
        h1_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        if h1_match:
            title = h1_match.group(1).strip()
            title = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", title)
            title = re.sub(r"\[\[([^\]]+)\]\]", r"\1", title)
            return title
            
        parts = filename.replace("\\", "/").split("/")
        name = parts[-1]
        if name.endswith(".md"):
            return name[:-3]
        return name

    @staticmethod
    def extract_wiki_links(body: str) -> List[str]:
        if not body:
            return []
        links = set()
        body_no_h1 = re.sub(r"^#\s+.+$", "", body, flags=re.MULTILINE)
        pattern = re.compile(r"(?<!\!)\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")
        for match in pattern.finditer(body_no_h1):
            link = match.group(1).strip().rstrip("\\")
            if link:
                links.add(link)
        return list(links)

    @staticmethod
    def strip_obsidian_syntax(text: str) -> str:
        if not text:
            return ""
        result = text
        result = re.sub(r"\{\{[\s\S]*?\}\}", "", result)
        result = re.sub(r"<%[\s\S]*?%>", "", result)
        result = re.sub(r"%%[\s\S]*?%%", "", result)
        result = re.sub(r"`=\s[^`]*`", "", result)
        result = re.sub(r"```(?:dataview|dataviewjs)\s*\n[\s\S]*?```", "", result, flags=re.IGNORECASE)
        result = re.sub(r"\[([^\]]*)\]\(obsidian://[^)]*\)", r"\1", result)
        result = re.sub(r"```button\s*\n[\s\S]*?```", "", result, flags=re.IGNORECASE)
        result = re.sub(r"```customjs\s*\n[\s\S]*?```", "", result, flags=re.IGNORECASE)
        return result

    @staticmethod
    def clean_content(content: str) -> str:
        cleaned = VaultScanner.strip_obsidian_syntax(content)
        cleaned = re.sub(r"%%deeplore-exclude%%[\s\S]*?%%/deeplore-exclude%%", "", cleaned)
        cleaned = re.sub(r"%%[^%\n]+%%", "", cleaned)
        cleaned = re.sub(r"^%%[\s\S]*?^%%$", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"</?div[^>]*>", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"^#\s+.+$", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"!\[\[.*?\]\]", "", cleaned)
        cleaned = re.sub(r"!\[.*?\]\(.*?\)", "", cleaned)
        cleaned = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", cleaned)
        cleaned = re.sub(r"\[\[([^\]]+)\]\]", r"\1", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip()

    @classmethod
    def parse_vault_file(
        cls,
        filename: str,
        content: str,
        lorebook_tag: str = "lorebook",
        constant_tag: str = "constant",
        never_insert_tag: str = "never-insert",
        seed_tag: str = "seed",
        bootstrap_tag: str = "bootstrap",
        field_definitions: List[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        frontmatter, body = cls.parse_frontmatter(content)
        
        raw_tags = frontmatter.get("tags") or []
        if isinstance(raw_tags, str):
            tags = [raw_tags.lower()]
        elif isinstance(raw_tags, list):
            tags = [str(t).lower() for t in raw_tags]
        else:
            tags = []
            
        tag_to_match = lorebook_tag.lower()
        if tag_to_match not in tags:
            return None
            
        if frontmatter.get("enabled") is False:
            return None
            
        if never_insert_tag.lower() in tags:
            return None
            
        raw_keys = frontmatter.get("keys") or []
        if isinstance(raw_keys, list):
            keys = [str(k) for k in raw_keys]
        elif isinstance(raw_keys, str):
            if "," in raw_keys:
                keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
            else:
                keys = [raw_keys]
        else:
            keys = [str(raw_keys)]
            
        title = cls.extract_title(body, filename)
        wiki_links = cls.extract_wiki_links(body)
        cleaned = cls.clean_content(body)
        
        try:
            priority = int(frontmatter.get("priority", 100))
        except Exception:
            priority = 100
            
        constant = (frontmatter.get("constant") is True) or (constant_tag.lower() in tags)
        seed = (seed_tag.lower() in tags)
        bootstrap = (bootstrap_tag.lower() in tags)
        
        scan_depth = frontmatter.get("scanDepth")
        if not isinstance(scan_depth, int):
            scan_depth = None
            
        exclude_recursion = (frontmatter.get("excludeRecursion") is True)
        
        requires = frontmatter.get("requires") or []
        if not isinstance(requires, list):
            requires = [str(requires)] if requires else []
        requires = [str(r).strip() for r in requires if r]
        
        excludes = frontmatter.get("excludes") or []
        if not isinstance(excludes, list):
            excludes = [str(excludes)] if excludes else []
        excludes = [str(e).strip() for e in excludes if e]
        
        cascade_links = frontmatter.get("cascadeLinks") or frontmatter.get("cascade_links") or []
        if not isinstance(cascade_links, list):
            cascade_links = [str(cascade_links)] if cascade_links else []
        cascade_links = [str(c).strip() for c in cascade_links if c]
        
        refine_keys = frontmatter.get("refineKeys") or frontmatter.get("refine_keys") or []
        if not isinstance(refine_keys, list):
            refine_keys = [str(refine_keys)] if refine_keys else []
        refine_keys = [str(rk).strip() for rk in refine_keys if rk]
        
        folder_path = None
        normalized_filename = filename.replace("\\", "/")
        if "/" in normalized_filename:
            folder_path = "/".join(normalized_filename.split("/")[:-1])
            
        outlet = frontmatter.get("outlet")
        if isinstance(outlet, str) and outlet.strip():
            outlet = outlet.strip()
        else:
            outlet = None
            
        position_map = {"before": 2, "after": 0, "in_chat": 1}
        raw_position = frontmatter.get("position")
        injection_position = None
        if isinstance(raw_position, str):
            injection_position = position_map.get(raw_position.lower())
            
        injection_depth = frontmatter.get("depth")
        if not isinstance(injection_depth, int):
            injection_depth = None
            
        raw_role = frontmatter.get("role")
        injection_role = None
        if isinstance(raw_role, str):
            role_map = {"system": 0, "user": 1, "assistant": 2}
            injection_role = role_map.get(raw_role.lower())
            
        try:
            cooldown = int(frontmatter.get("cooldown")) if frontmatter.get("cooldown") is not None else None
        except Exception:
            cooldown = None
            
        try:
            warmup = int(frontmatter.get("warmup")) if frontmatter.get("warmup") is not None else None
        except Exception:
            warmup = None
            
        try:
            probability = float(frontmatter.get("probability")) if frontmatter.get("probability") is not None else None
        except Exception:
            probability = None
            
        entry_tags = [t for t in tags if t not in (tag_to_match, constant_tag.lower())]
        token_estimate = len(cleaned) // 4

        # Extract Custom Fields
        custom_fields = {}
        if field_definitions:
            for fd in field_definitions:
                f_name = fd["name"]
                f_type = fd["type"]
                f_multi = fd.get("multi", False)
                raw_val = frontmatter.get(f_name)
                
                if raw_val is None:
                    continue
                    
                if f_type == "string":
                    if f_multi:
                        if isinstance(raw_val, list):
                            custom_fields[f_name] = [str(x).strip() for x in raw_val if str(x).strip()]
                        elif isinstance(raw_val, str):
                            custom_fields[f_name] = [raw_val.strip()]
                        else:
                            custom_fields[f_name] = [str(raw_val)]
                    else:
                        custom_fields[f_name] = str(raw_val).strip()
                elif f_type == "number":
                    try:
                        custom_fields[f_name] = float(raw_val)
                    except Exception:
                        custom_fields[f_name] = None
                elif f_type == "boolean":
                    custom_fields[f_name] = (raw_val is True or str(raw_val).lower() == "true")
        
        return {
            "filename": filename,
            "title": title,
            "keys": keys,
            "content": cleaned,
            "summary": str(frontmatter.get("summary") or "").strip(),
            "priority": priority,
            "constant": constant,
            "seed": seed,
            "bootstrap": bootstrap,
            "tokenEstimate": token_estimate,
            "scanDepth": scan_depth,
            "excludeRecursion": exclude_recursion,
            "links": wiki_links,
            "resolvedLinks": [],
            "tags": entry_tags,
            "requires": requires,
            "excludes": excludes,
            "cascadeLinks": cascade_links,
            "refineKeys": refine_keys,
            "outlet": outlet,
            "injectionPosition": injection_position,
            "injectionDepth": injection_depth,
            "injectionRole": injection_role,
            "cooldown": cooldown,
            "warmup": warmup,
            "probability": probability,
            "folderPath": folder_path,
            "customFields": custom_fields
        }
