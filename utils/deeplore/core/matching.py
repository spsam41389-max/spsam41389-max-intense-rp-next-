import re
import html
import math
import unicodedata

_PT_FALLBACK = {"NONE": -1, "IN_PROMPT": 0, "IN_CHAT": 1, "BEFORE_PROMPT": 2}
_PR_FALLBACK = {"SYSTEM": 0, "USER": 1, "ASSISTANT": 2}
_PT = _PT_FALLBACK
_PR = _PR_FALLBACK
_MAX_DEPTH = 10000

def clamp_depth(depth, label: str = None) -> int:
    try:
        n = int(depth)
    except (ValueError, TypeError):
        return 0
    if n < 0:
        print(f"[DLE] injection depth {n} < 0" + (f" ({label})" if label else "") + " — clamping to 0")
        return 0
    if n > _MAX_DEPTH:
        print(f"[DLE] injection depth {n} > MAX_INJECTION_DEPTH ({_MAX_DEPTH})" + (f" ({label})" if label else "") + " — clamping")
        return _MAX_DEPTH
    return n

_regex_cache = {}
_last_scan_text = ""
_last_scan_text_lower = ""

def clear_scan_text_cache():
    global _last_scan_text, _last_scan_text_lower
    _last_scan_text = ""
    _last_scan_text_lower = ""

def get_cached_regexes(entry: dict, settings: dict) -> dict:
    entry_id = id(entry)
    cache = _regex_cache.get(entry_id)
    cache_key = f"{settings.get('caseSensitive', False)}|{settings.get('matchWholeWords', False)}"
    if cache and cache.get('_key') == cache_key:
        return cache

    MAX_KEYWORD_LENGTH = 200
    cache = {'_key': cache_key, 'primary': [], 'refine': []}
    
    case_sensitive = settings.get('caseSensitive', False)
    match_whole_words = settings.get('matchWholeWords', False)
    
    for raw_key in entry.get('keys', []):
        if not raw_key or not str(raw_key).strip():
            continue
        if len(raw_key) > MAX_KEYWORD_LENGTH:
            print(f"[DLE] keyword \"{raw_key[:40]}...\" exceeds MAX_KEYWORD_LENGTH ({MAX_KEYWORD_LENGTH}) on entry \"{entry.get('title')}\" — truncated")
        truncated_key = raw_key[:MAX_KEYWORD_LENGTH]
        key = truncated_key if case_sensitive else unicodedata.normalize('NFC', truncated_key).lower()
        
        if match_whole_words:
            if re.search(r'\s', key):
                cache['primary'].append({'rawKey': raw_key, 'key': key, 'regex': None, 'regexG': None, 'isMultiWord': True})
            else:
                escaped = re.escape(key)
                prefix = r'\b' if re.match(r'^\w', key) else r'(?<!\w)'
                suffix = r'\b' if re.search(r'\w$', key) else r'(?!\w)'
                flags = 0 if case_sensitive else re.IGNORECASE
                pattern = f"{prefix}{escaped}{suffix}"
                cache['primary'].append({
                    'rawKey': raw_key,
                    'key': key,
                    'regex': re.compile(pattern, flags),
                    'regexG': re.compile(pattern, flags),
                    'isMultiWord': False
                })
        else:
            cache['primary'].append({'rawKey': raw_key, 'key': key, 'regex': None, 'regexG': None})

    for rk in entry.get('refineKeys', []):
        r_key = rk if case_sensitive else unicodedata.normalize('NFC', rk).lower()
        if match_whole_words:
            if re.search(r'\s', r_key):
                cache['refine'].append({'rKey': r_key, 'regex': None, 'isMultiWord': True})
            else:
                escaped = re.escape(r_key)
                prefix = r'\b' if re.match(r'^\w', r_key) else r'(?<!\w)'
                suffix = r'\b' if re.search(r'\w$', r_key) else r'(?!\w)'
                flags = 0 if case_sensitive else re.IGNORECASE
                pattern = f"{prefix}{escaped}{suffix}"
                cache['refine'].append({
                    'rKey': r_key,
                    'regex': re.compile(pattern, flags),
                    'isMultiWord': False
                })
        else:
            cache['refine'].append({'rKey': r_key, 'regex': None})

    _regex_cache[entry_id] = cache
    return cache

def test_entry_match(entry: dict, scan_text: str, settings: dict, trace: list = None) -> str:
    if not entry.get('keys'):
        return None

    cached = get_cached_regexes(entry, settings)
    case_sensitive = settings.get('caseSensitive', False)
    match_whole_words = settings.get('matchWholeWords', False)
    
    global _last_scan_text, _last_scan_text_lower
    
    if case_sensitive:
        haystack = scan_text
    else:
        if scan_text != _last_scan_text:
            _last_scan_text_lower = unicodedata.normalize('NFC', scan_text).lower()
            _last_scan_text = scan_text
        haystack = _last_scan_text_lower

    primary_match = None
    for item in cached['primary']:
        if match_whole_words:
            if item.get('isMultiWord'):
                if item['key'] in haystack:
                    primary_match = item['rawKey']
                    break
            elif item['regex'].search(haystack):
                primary_match = item['rawKey']
                break
        else:
            if item['key'] in haystack:
                primary_match = item['rawKey']
                break

    if not primary_match:
        if trace is not None:
            trace.append({
                'title': entry.get('title'),
                'vaultSource': entry.get('vaultSource'),
                'result': 'no-primary',
                'primaryMatched': None,
                'refineKeys': [r['rKey'] for r in cached['refine']],
                'reason': 'no primary key in scan text'
            })
        return None

    if cached['refine']:
        has_refine = False
        for item in cached['refine']:
            if match_whole_words:
                if item.get('isMultiWord'):
                    if item['rKey'] in haystack:
                        has_refine = True
                        break
                elif item['regex'].search(haystack):
                    has_refine = True
                    break
            else:
                if item['rKey'] in haystack:
                    has_refine = True
                    break
        
        if not has_refine:
            if trace is not None:
                trace.append({
                    'title': entry.get('title'),
                    'vaultSource': entry.get('vaultSource'),
                    'result': 'refine-blocked',
                    'primaryMatched': primary_match,
                    'refineKeys': [r['rKey'] for r in cached['refine']],
                    'reason': f'primary matched "{primary_match}" but no refine_keys present in scan text'
                })
            return None

    if trace is not None:
        trace.append({
            'title': entry.get('title'),
            'vaultSource': entry.get('vaultSource'),
            'result': 'match',
            'primaryMatched': primary_match,
            'refineKeys': [r['rKey'] for r in cached['refine']],
            'reason': None
        })
    return primary_match

def test_primary_match_only(entry: dict, scan_text: str, settings: dict) -> str:
    if not entry.get('keys'):
        return None

    cached = get_cached_regexes(entry, settings)
    case_sensitive = settings.get('caseSensitive', False)
    match_whole_words = settings.get('matchWholeWords', False)
    
    global _last_scan_text, _last_scan_text_lower
    
    if case_sensitive:
        haystack = scan_text
    else:
        if scan_text != _last_scan_text:
            _last_scan_text_lower = unicodedata.normalize('NFC', scan_text).lower()
            _last_scan_text = scan_text
        haystack = _last_scan_text_lower

    for item in cached['primary']:
        if match_whole_words:
            if item.get('isMultiWord'):
                if item['key'] in haystack:
                    return item['rawKey']
            elif item['regex'].search(haystack):
                return item['rawKey']
        else:
            if item['key'] in haystack:
                return item['rawKey']
    return None

def count_keyword_occurrences(entry: dict, scan_text: str, settings: dict) -> int:
    count = 0
    cached = get_cached_regexes(entry, settings)
    case_sensitive = settings.get('caseSensitive', False)
    match_whole_words = settings.get('matchWholeWords', False)
    
    global _last_scan_text, _last_scan_text_lower
    
    if case_sensitive:
        text = scan_text
    else:
        if scan_text != _last_scan_text:
            _last_scan_text_lower = unicodedata.normalize('NFC', scan_text).lower()
            _last_scan_text = scan_text
        text = _last_scan_text_lower

    for item in cached['primary']:
        if match_whole_words:
            if item.get('isMultiWord'):
                idx = 0
                while True:
                    idx = text.find(item['key'], idx)
                    if idx == -1:
                        break
                    count += 1
                    idx += len(item['key'])
            else:
                matches = item['regexG'].findall(text)
                count += len(matches)
        else:
            idx = 0
            while True:
                idx = text.find(item['key'], idx)
                if idx == -1:
                    break
                count += 1
                idx += len(item['key'])
    return count

def apply_gating(entries: list[dict]) -> list[dict]:
    result = sorted(entries, key=lambda e: (-(e.get('priority', 50)), e.get('title', '')))
    changed = True
    iterations = 0
    MAX_ITERATIONS = 10

    active_titles = {e.get('title', '').lower() for e in result}

    while changed and iterations < MAX_ITERATIONS:
        changed = False
        iterations += 1

        next_result = []
        for entry in result:
            requires = entry.get('requires', [])
            if requires:
                all_present = all(r.lower() in active_titles for r in requires)
                if not all_present:
                    changed = True
                    active_titles.discard(entry.get('title', '').lower())
                    continue
                    
            excludes = entry.get('excludes', [])
            if excludes:
                any_present = any(r.lower() in active_titles for r in excludes)
                if any_present:
                    changed = True
                    active_titles.discard(entry.get('title', '').lower())
                    continue
                    
            next_result.append(entry)
        result = next_result

    removed_entries = [e for e in entries if e not in result]
    if removed_entries:
        for removed in removed_entries:
            requires = removed.get('requires', [])
            if requires:
                for req in requires:
                    req_entry = next((e for e in entries if e.get('title', '').lower() == req.lower()), None)
                    if req_entry and req_entry.get('excludes'):
                        if any(exc.lower() == removed.get('title', '').lower() for exc in req_entry['excludes']):
                            print(f"[DLE] Contradictory gating: \"{removed.get('title')}\" requires \"{req_entry.get('title')}\" but \"{req_entry.get('title')}\" excludes \"{removed.get('title')}\" — both dropped")

    if iterations >= MAX_ITERATIONS and changed:
        print('[DLE] Gating did not stabilize after', MAX_ITERATIONS, 'iterations — results may be incomplete. Check for circular requires/excludes.')

    return result

def resolve_links(vault_index: list[dict]):
    title_map = {e.get('title', '').lower(): e.get('title', '') for e in vault_index}
    for entry in vault_index:
        resolved = []
        for l in entry.get('links', []):
            if l.lower() in title_map:
                resolved.append(title_map[l.lower()])
        entry['resolvedLinks'] = resolved

def _trim_to_sentence_end(text: str) -> str:
    if not text:
        return None
    
    SENTENCE_PUNCT = {
        '.', '!', '?', '*', '"', ')', '}', '`', ']', '$',
        '。', '！', '？', '”', '）', '】', '’', '」', '_'
    }
    
    last = -1
    characters = list(text)
    for i in range(len(characters) - 1, -1, -1):
        char = characters[i]
        # Basic emoji detection approximation
        is_emoji = ord(char) > 0x1F300
        if char in SENTENCE_PUNCT or is_emoji:
            if not is_emoji and i > 0 and re.match(r'[\s\n]', characters[i - 1]):
                last = i - 1
            else:
                last = i
            break
            
    if last == -1:
        return None
    return ''.join(characters[:last + 1]).rstrip()

def truncate_to_sentence(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    truncated = text[:max_len]
    trimmed = _trim_to_sentence_end(truncated)
    if trimmed and len(trimmed) > max_len * 0.4:
        return trimmed
    return truncated.rstrip() + '...'

def format_and_group(entries: list[dict], settings: dict, prompt_tag_prefix: str) -> dict:
    template = settings.get('injectionTemplate', '<{{title}}>\n{{content}}\n</{{title}}>')
    total_tokens = 0
    count = 0

    outlet_entries = [e for e in entries if e.get('outlet')]
    positional_entries = [e for e in entries if not e.get('outlet')]

    accepted = []
    truncated_count = 0
    MIN_TRUNCATION_TOKENS = 50

    unlimited_entries = settings.get('unlimitedEntries', False)
    max_entries = settings.get('maxEntries', 0)
    unlimited_budget = settings.get('unlimitedBudget', False)
    max_tokens_budget = settings.get('maxTokensBudget', 0)
    
    injection_position = settings.get('injectionPosition', 0)
    injection_depth = settings.get('injectionDepth', 0)
    injection_role = settings.get('injectionRole', 0)

    import copy

    for entry in positional_entries:
        if not unlimited_entries and count >= max_entries:
            break
            
        token_estimate = entry.get('tokenEstimate', 0)
        
        if not unlimited_budget and total_tokens + token_estimate > max_tokens_budget:
            remaining_tokens = max_tokens_budget - total_tokens

            if remaining_tokens >= MIN_TRUNCATION_TOKENS:
                content = entry.get('content', '')
                chars_per_token = (len(content) / token_estimate) if (token_estimate > 0 and content) else 4.0
                max_chars = int(remaining_tokens * chars_per_token)
                truncated_content = truncate_to_sentence(content, max_chars)
                
                truncated_entry = copy.deepcopy(entry)
                truncated_entry['content'] = truncated_content
                truncated_entry['tokenEstimate'] = math.ceil(len(truncated_content) / chars_per_token)
                truncated_entry['_truncated'] = True
                truncated_entry['_originalTokens'] = token_estimate
                
                content_hash = entry.get('_contentHash')
                if isinstance(content_hash, str):
                    truncated_entry['_contentHash'] = content_hash + '_trunc'
                else:
                    truncated_entry['_contentHash'] = ''

                pos = truncated_entry.get('injectionPosition')
                pos = pos if pos is not None else injection_position
                
                depth = truncated_entry.get('injectionDepth')
                depth = clamp_depth(depth if depth is not None else injection_depth, truncated_entry.get('title'))
                
                role = truncated_entry.get('injectionRole')
                role = role if role is not None else injection_role
                
                accepted.append({
                    'entry': truncated_entry,
                    'position': pos,
                    'depth': depth,
                    'role': role
                })
                total_tokens += truncated_entry['tokenEstimate']
                count += 1
                truncated_count += 1
                break

            if count > 0:
                break
            print(f"[DLE] Entry \"{entry.get('title')}\" ({token_estimate} tokens) exceeds entire budget ({max_tokens_budget}) — skipping")
            continue

        pos = entry.get('injectionPosition')
        pos = pos if pos is not None else injection_position
        
        depth = entry.get('injectionDepth')
        depth = clamp_depth(depth if depth is not None else injection_depth, entry.get('title'))
        
        role = entry.get('injectionRole')
        role = role if role is not None else injection_role
        
        accepted.append({
            'entry': entry,
            'position': pos,
            'depth': depth,
            'role': role
        })
        total_tokens += token_estimate
        count += 1

    def format_entry(entry: dict) -> str:
        text = template.replace('{{title}}', html.escape(entry.get('title', '')))
        text = text.replace('{{content}}', entry.get('content', ''))
        return text

    outlet_group_map = {}
    outlet_tokens = 0
    for entry in outlet_entries:
        key = f"customWIOutlet_{entry.get('outlet')}"
        if key not in outlet_group_map:
            outlet_group_map[key] = {'tag': key, 'texts': [], 'tokens': 0, 'role': None}
        g = outlet_group_map[key]
        g['texts'].append(format_entry(entry))
        g['tokens'] += entry.get('tokenEstimate', 0)
        
        entry_role = entry.get('injectionRole')
        if g['role'] is None and entry_role is not None:
            g['role'] = entry_role
        outlet_tokens += entry.get('tokenEstimate', 0)

    outlet_groups = [{
        'tag': g['tag'],
        'text': '\n\n'.join(g['texts']),
        'position': _PT['NONE'],
        'depth': 0,
        'role': g['role'] if g['role'] is not None else _PR['SYSTEM']
    } for g in outlet_group_map.values()]

    mode = settings.get('injectionMode', 'extension')

    if mode == 'prompt_list':
        group_map = {}
        IN_PROMPT = _PT['IN_PROMPT']
        SYSTEM_ROLE = _PR['SYSTEM']

        for item in accepted:
            entry = item['entry']
            has_override = (entry.get('injectionPosition') is not None or 
                            entry.get('injectionDepth') is not None or 
                            entry.get('injectionRole') is not None)

            if has_override:
                key = f"{prompt_tag_prefix}override_p{item['position']}_d{item['depth']}_r{item['role']}"
                position = item['position']
                depth = item['depth']
                role = item['role']
            elif entry.get('constant'):
                key = f"{prompt_tag_prefix}constants"
                position = IN_PROMPT
                depth = 0
                role = SYSTEM_ROLE
            else:
                key = f"{prompt_tag_prefix}lore"
                position = IN_PROMPT
                depth = 0
                role = SYSTEM_ROLE

            if key not in group_map:
                group_map[key] = {'tag': key, 'position': position, 'depth': depth, 'role': role, 'texts': []}
            group_map[key]['texts'].append(format_entry(entry))

        groups = [{
            'tag': g['tag'],
            'text': '\n\n'.join(g['texts']),
            'position': g['position'],
            'depth': g['depth'],
            'role': g['role']
        } for g in group_map.values()]

        groups.extend(outlet_groups)
        budget_str = str(total_tokens) if unlimited_budget else str(max_tokens_budget)
        trunc_str = f", {truncated_count} truncated" if truncated_count > 0 else ""
        print(f"[DLE] Format: {count}/{len(positional_entries)} entries, {total_tokens}/{budget_str} tokens{trunc_str}, {len(groups)} groups, {len(outlet_entries)} outlet")
        
        return {
            'groups': groups,
            'count': count + len(outlet_entries),
            'totalTokens': total_tokens + outlet_tokens,
            'acceptedEntries': [a['entry'] for a in accepted] + outlet_entries
        }

    group_map = {}
    for item in accepted:
        key = f"{prompt_tag_prefix}p{item['position']}_d{item['depth']}_r{item['role']}"
        if key not in group_map:
            group_map[key] = {
                'tag': key,
                'position': item['position'],
                'depth': item['depth'],
                'role': item['role'],
                'texts': []
            }
        group_map[key]['texts'].append(format_entry(item['entry']))

    groups = [{
        'tag': g['tag'],
        'text': '\n\n'.join(g['texts']),
        'position': g['position'],
        'depth': g['depth'],
        'role': g['role']
    } for g in group_map.values()]

    groups.extend(outlet_groups)
    budget_str = str(total_tokens) if unlimited_budget else str(max_tokens_budget)
    trunc_str = f", {truncated_count} truncated" if truncated_count > 0 else ""
    print(f"[DLE] Format: {count}/{len(positional_entries)} entries, {total_tokens}/{budget_str} tokens{trunc_str}, {len(groups)} groups, {len(outlet_entries)} outlet")
    
    return {
        'groups': groups,
        'count': count + len(outlet_entries),
        'totalTokens': total_tokens + outlet_tokens,
        'acceptedEntries': [a['entry'] for a in accepted] + outlet_entries
    }
