import re
from typing import List, Dict

def group_adjacent(segments: List[Dict], gap: float) -> List[Dict]:
    groups = []
    cur = []
    for s in segments:
        if not cur:
            cur = [s]; continue
        if s["start"] - cur[-1]["end"] < gap:
            cur.append(s)
        else:
            groups.append(_group_to_span(cur))
            cur = [s]
    if cur:
        groups.append(_group_to_span(cur))
    return groups

def _group_to_span(group: List[Dict]) -> Dict:
    return {
        "start": group[0]["start"],
        "end": group[-1]["end"],
        "text": " ".join(g["text"] for g in group).strip()
    }

def split_on_punct_and_rules(group: Dict, text: str, cfg) -> List[Dict]:
    regex = re.compile(cfg.punctuation_regex)
    parts = []
    last = 0
    for m in regex.finditer(text):
        end = m.end()
        parts.append(text[last:end].strip())
        last = end
    if last < len(text):
        tail = text[last:].strip()
        if tail:
            parts.append(tail)
    if not parts:
        parts = [text]

    total_chars = sum(len(p) for p in parts)
    total_dur = max(group["end"] - group["start"], 1e-6)
    cps = total_chars / total_dur

    out = []
    t = group["start"]
    for p in parts:
        dur = len(p) / max(cps, 1e-6)
        s = t; e = min(group["end"], t + dur)
        t = e

        # Check minimum character count and duration
        too_short_chars = len(p) < cfg.min_chars
        too_short_dur = (e - s) < cfg.min_dur_s
        too_long_dur = (e - s) > cfg.max_dur_s

        # If segment is too short, try to merge with previous
        if (too_short_chars or too_short_dur) and out:
            # Merge with previous segment
            prev = out[-1]
            prev["text"] = prev["text"] + " " + p
            prev["end"] = e
            continue

        # Skip if too long (can't merge)
        if too_long_dur:
            continue

        # Skip if still too short and can't merge (first segment)
        if too_short_chars or too_short_dur:
            continue

        out.append({"start": s, "end": e, "text": p})

    return out
