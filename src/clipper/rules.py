"""Campaign brief loading and deterministic candidate filtering."""
import json
from pathlib import Path

def load_rules(path=None):
    if not path or not Path(path).is_file(): return {}
    data=json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data,dict): raise ValueError("campaign rules must be an object")
    return data

def filter_candidates(candidates,rules):
    required=[str(x).lower() for x in rules.get("required_keywords",[])]
    blocked=[str(x).lower() for x in rules.get("blocked_keywords",[])]
    floor=float(rules.get("min_score",0))
    return [c for c in candidates if float(c.get("score",0))>=floor
            and (not required or any(k in c.get("text","").lower() for k in required))
            and not any(k in c.get("text","").lower() for k in blocked)]
