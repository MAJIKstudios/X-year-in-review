#!/usr/bin/env python3
"""Shared helpers for the X Year in Review pipeline."""
import json, math, os, re, subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]

def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)

def run(cmd, **kw):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, **kw)
    if p.returncode:
        err = p.stderr
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        raise RuntimeError(f"Command failed ({p.returncode}): {cmd[0]}\n{err[-3000:]}")
    return p

def parse_time(s):
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError(f"Timestamp has no timezone: {s}")
    return d

def iso_utc(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def year_bounds(year, tz):
    z = ZoneInfo(tz)
    start = datetime(int(year), 1, 1, tzinfo=z)
    end = datetime(int(year) + 1, 1, 1, tzinfo=z)
    return start, end

def check_timing(year):
    if not 2006 <= int(year) <= 2100:
        raise ValueError("Year must be between 2006 and 2100.")

def add_account_args(ap, required=True):
    g = ap.add_mutually_exclusive_group(required=required)
    g.add_argument("--handle", help="X handle, with or without @")
    g.add_argument("--user-id", help="Numeric X user ID")
    ap.add_argument("--year", type=int, required=required, help="Calendar year")
    ap.add_argument("--timezone", default="UTC", help="IANA timezone, e.g. Europe/Berlin (default: UTC)")

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

def compact(n):
    if n is None or n == "":
        return ""
    n = float(n)
    sign = "-" if n < 0 else ""
    n = abs(n)
    for div, suffix in ((1_000_000_000, "B"), (1_000_000, "M"), (1000, "K")):
        if n >= div:
            # Never round a count upward past what the user actually achieved.
            import math
            v = math.floor(n / div * 10 + 1e-8) / 10
            return sign + (f"{v:.1f}".rstrip("0").rstrip(".")) + suffix
    return sign + str(int(n))

def parse_count(v):
    """Accept 1234, '1,234', '125.4K', '1.2M'."""
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        raise ValueError("Metric cannot be a boolean.")
    if isinstance(v, (int, float)):
        n = float(v)
    else:
        s = str(v).strip().replace(",", "").lstrip("~≈").strip()
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([kKmMbB]?)", s)
        if not m:
            raise ValueError(f"Cannot read metric value: {v!r}")
        n = float(m.group(1)) * {"": 1, "k": 1e3, "m": 1e6, "b": 1e9}[m.group(2).lower()]
    if n < 0:
        raise ValueError("Metric cannot be negative.")
    return int(round(n))

def near_milestone(n):
    """Return a phrase like 'NEARLY 1M' when n is within 10% below a round milestone."""
    if not n or n < 100:
        return None
    import math
    mag = 10 ** int(math.floor(math.log10(n)))
    for mult in (1, 2, 2.5, 5, 10):
        target = mult * mag
        if target > n and n / target >= 0.9:
            return target
    return None

def date_label(d, year=True):
    return f"{MONTHS[d.month-1].upper()} {d.day}" + (f", {d.year}" if year else "")

def hour_label(h):
    return f"{(h % 12) or 12} {'AM' if h < 12 else 'PM'}"

SCENE_LABELS = [
    "intro", "hero_drop", "highlights", "activity", "monthly",
    "themes", "posts", "milestones", "persona_montage", "outro",
]
CIRCLE_SCENE_LABELS = [
    "intro", "hero_drop", "highlights", "activity", "monthly",
    "themes", "circle", "posts", "milestones", "persona_montage", "outro",
]

def circle_accounts(stats):
    circle = (stats or {}).get("circle")
    if not isinstance(circle, dict):
        return []
    accounts = circle.get("accounts") or []
    return accounts if isinstance(accounts, list) else []

def circle_enabled(stats):
    return len(circle_accounts(stats)) > 0

def make_scene_sections(duration, period, drop, labels):
    """Beat-aligned scene starts. The hero starts exactly at the drop."""
    n = len(labels)
    beat_end = duration / period
    drop_beat = int(round(drop / period))
    remaining = max(n - 1, int(math.floor(beat_end + 0.05)) - drop_beat)
    slots = n - 1
    starts = [0, drop_beat]
    for i in range(1, slots):
        raw = drop_beat + remaining * i / slots
        if n == 10:
            bar_candidate = drop_beat + 4 * round((raw - drop_beat) / 4)
            if abs(bar_candidate - raw) < 0.01:
                b = int(bar_candidate)
            elif remaining >= 36:
                b = int(round(bar_candidate))
            else:
                b = int(round(raw))
        else:
            b = int(round(raw))
        starts.append(max(starts[-1] + 1, b))
    return [
        {"label": labels[i], "beat": int(b), "bar": round(b / 4, 3), "time": round(b * period, 6)}
        for i, b in enumerate(starts)
    ]

def beat_map_for_stats(beat_map, stats):
    """Keep the default 10-scene map unless circle accounts are present."""
    bm = dict(beat_map)
    if not circle_enabled(stats):
        return bm
    sections = bm.get("sections") or []
    if len(sections) == 11 and any(s.get("label") == "circle" for s in sections):
        return bm
    bm["sections"] = make_scene_sections(
        float(bm["duration"]), float(bm["beat_period"]), float(bm["drop"]), CIRCLE_SCENE_LABELS
    )
    return bm
