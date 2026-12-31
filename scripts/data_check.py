#!/usr/bin/env python3
"""Required data gate. Run before rendering and after any change to stats.json."""
import argparse, hashlib, re, sys
from datetime import datetime, timezone
from common import *

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def report_path(stats_path):
    p = Path(stats_path)
    return p.with_name(p.stem + ".check.json")

def recompute_checks(s):
    sums = s.get("public_post_sums") or {}
    a = s.get("analytics") or {}
    rows = []
    for k in ("impressions", "likes", "replies_received", "reposts", "bookmarks"):
        if sums.get(k) is None or a.get(k) is None:
            continue
        cv, av = sums[k], a[k]
        gap = ((cv-av)/av*100) if av else (0.0 if cv == 0 else None)
        rows.append({"metric": k, "api_per_post_sum": cv, "analytics": av,
                     "gap_pct": round(gap, 2) if gap is not None else None,
                     "flag_over_10pct": abs(gap) > 10 if gap is not None else True})
    return rows

def validate(s):
    errors, flags = [], []
    b = s.get("brand") or {}
    if not b.get("handle"):
        errors.append("brand.handle is missing.")
    if not b.get("year"):
        errors.append("brand.year is missing.")
    scope = s.get("scope") or {}
    if scope.get("replies_included") is not True or (s.get("rhythm") or {}).get("includes_replies") is not True:
        errors.append("Replies must be included in activity counts.")
    if "reply" not in (scope.get("includes_types") or []):
        errors.append("scope.includes_types must include reply.")

    t = s.get("totals") or {}
    total = t.get("posts_including_replies")
    bt = t.get("by_type") or {}
    if not isinstance(total, int) or total <= 0:
        errors.append("No posts were counted.")
        total = 0
    if set(bt) - {"original", "quote", "reply"}:
        errors.append("totals.by_type contains unexpected categories.")
    if any(not isinstance(bt.get(k, 0), int) or bt.get(k, 0) < 0 for k in ("original","quote","reply")):
        errors.append("Post category counts must be non-negative integers.")
    elif sum(bt.get(k, 0) for k in ("original","quote","reply")) != total:
        errors.append(f"Original + quote + reply counts do not equal the total ({total}).")

    months = (s.get("rhythm") or {}).get("monthly") or []
    if len(months) != 12:
        errors.append("rhythm.monthly must contain 12 months.")
    elif sum(m.get("posts", 0) for m in months) != total:
        errors.append("Monthly counts do not add up to the total.")
    elif all(all(k in m for k in ("original","quote","reply")) for m in months):
        for k in ("original","quote","reply"):
            if sum(m[k] for m in months) != bt.get(k, 0):
                errors.append(f"Monthly {k} counts do not match totals.by_type.")

    src = s.get("source") or {}
    kind = src.get("headline_type")
    a = s.get("analytics") or {}
    if kind == "x_analytics":
        if not src.get("analytics_range"):
            errors.append("Record the date range shown in the analytics screenshot as source.analytics_range.")
        else:
            years = set(re.findall(r"(?<!\d)(20\d{2})(?!\d)", str(src["analytics_range"])))
            if years and str(b.get("year")) not in years:
                errors.append("Analytics date range does not include the requested year.")
        checks = recompute_checks(s)
        if not checks:
            errors.append("Cannot cross-check analytics: public per-post sums are missing.")
        for c in checks:
            if c["flag_over_10pct"]:
                flags.append(f"{c['metric']}: public per-post sum {c['api_per_post_sum']:,} vs analytics {c['analytics']:,} "
                             + (f"({c['gap_pct']:+.1f}%)" if c["gap_pct"] is not None else "(analytics value is zero)"))
    elif kind == "public_posts":
        checks = []
        if "from public post data" not in str(src.get("headline_label", "")).lower():
            errors.append('Public-only stats must be labeled "from public post data".')
        sums = s.get("public_post_sums") or {}
        for k in ("impressions","likes","replies_received","reposts","bookmarks"):
            if k in a and k in sums and a[k] != sums[k]:
                errors.append(f"Public headline {k} does not match the public per-post sum.")
    else:
        checks = []
        errors.append("source.headline_type must be x_analytics or public_posts.")

    if a.get("impressions") is None:
        errors.append("analytics.impressions is missing.")
    for k, v in a.items():
        if k.endswith("_display") or not isinstance(v, (int, float)):
            continue
        if v < 0:
            errors.append(f"analytics.{k} is negative.")

    if not scope.get("complete", False):
        flags.append("Post retrieval is not marked complete (timeline-only or unknown coverage).")
    for w in s.get("warnings") or []:
        if "no public impression count" in w:
            flags.append(w)

    for k, v in (s.get("colors") or {}).items():
        if not isinstance(v, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            errors.append(f"colors.{k} must be a six-digit hex color such as #000000.")
    return errors, flags, checks

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stats", required=True, help="Path to stats.json")
    ap.add_argument("--analytics", help="Optional original analytics JSON to verify the headline values against")
    ap.add_argument("--acknowledge", metavar="REASON", help="Acknowledge flagged discrepancies or incomplete coverage after reviewing them")
    a = ap.parse_args()
    s = read_json(a.stats)
    errors, flags, checks = validate(s)
    if a.analytics:
        ai = read_json(a.analytics)
        metrics = ai.get("metrics", ai)
        if (s.get("source") or {}).get("headline_type") != "x_analytics":
            errors.append("stats.json is not using X Analytics as its headline source.")
        for k in ("impressions","engagements","likes","replies_received","reposts","bookmarks","profile_visits","shares"):
            if metrics.get(k) not in (None, "") and (s.get("analytics") or {}).get(k) != parse_count(metrics[k]):
                errors.append(f"Headline {k} differs from the analytics input.")
    for c in checks:
        print(f"[{'FLAG' if c['flag_over_10pct'] else 'ok'}] {c['metric']}: public {c['api_per_post_sum']:,} / analytics {c['analytics']:,} / gap {c['gap_pct']}%")
    for e in errors:
        print("ERROR:", e, file=sys.stderr)
    for f in flags:
        print("FLAG:", f, file=sys.stderr)
    passed = not errors and (not flags or bool(a.acknowledge))
    report = {
        "passed": passed,
        "stats_sha256": digest(a.stats),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "errors": errors, "flags": flags,
        "acknowledgement": a.acknowledge or None,
        "cross_check": checks,
    }
    write_json(report_path(a.stats), report)
    if not passed:
        if flags and not errors:
            print('Review the flags. Keep analytics values as headline totals, then rerun with --acknowledge and a reason.', file=sys.stderr)
        raise SystemExit(1)
    print(f"DATA CHECK passed. Report: {report_path(a.stats)}")

def require_check(stats_path):
    rp = report_path(stats_path)
    if not rp.exists():
        raise SystemExit(f"DATA CHECK required: run python3 scripts/data_check.py --stats {stats_path}")
    report = read_json(rp)
    if not report.get("passed"):
        raise SystemExit(f"DATA CHECK did not pass. See {rp}.")
    if report.get("stats_sha256") != digest(stats_path):
        raise SystemExit(f"Stats changed since the last data check. Rerun python3 scripts/data_check.py --stats {stats_path}")
    errors, _, _ = validate(read_json(stats_path))
    if errors:
        raise SystemExit("DATA CHECK failed: " + "; ".join(errors))

if __name__ == "__main__":
    main()
