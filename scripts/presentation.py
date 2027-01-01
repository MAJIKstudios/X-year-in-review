"""Merge optional presentation settings into stats."""
import copy

ALLOWED = {"brand", "colors", "copy", "wordmark", "persona", "milestones", "featured_posts", "themes", "include_circle"}

def merge_config(stats, config):
    unknown = set(config) - ALLOWED
    if unknown:
        raise ValueError("Unsupported config keys: " + ", ".join(sorted(unknown)))
    out = copy.deepcopy(stats)
    for k, v in config.items():
        if k == "include_circle":
            continue
        if k in ("brand", "colors", "copy"):
            out[k] = {**(out.get(k) or {}), **copy.deepcopy(v)}
        else:
            out[k] = copy.deepcopy(v)
    h = out.get("brand", {}).get("handle")
    if h and not str(h).startswith("@"):
        out["brand"]["handle"] = "@" + str(h)
    return out
