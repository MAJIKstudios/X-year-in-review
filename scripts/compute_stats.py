#!/usr/bin/env python3
"""Collapse edits, classify posts and compute a render-ready stats.json."""
import argparse, html, re, sys
from collections import Counter, defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo
from common import *
from fetch_posts import normalize_post, merge_posts

METRICS = {
    "impressions": "impression_count",
    "likes": "like_count",
    "replies_received": "reply_count",
    "reposts": "retweet_count",
    "bookmarks": "bookmark_count",
}
HEADLINES = ["impressions", "engagements", "likes", "replies_received", "reposts", "bookmarks", "profile_visits"]

STOP = set("""a an the and or but if then than so to of in on at by for from with without about as is are was were be been being am
it its this that these those i me my mine we our ours you your yours he him his she her hers they them their what which who whom
when where why how all any both each few more most other some such no nor not only own same too very can will just should now
do does did doing have has had having would could may might must there here also into out up down over under again further once
because while through during before after above below between off again get got let lets like really just one two yes yeah yeah
im i'm it's that's don't can't you're i've i'll i'd we're they're isn't don't wont won't think know see go going went make made
much many still even well way want need say said people thing things time good new day today lol amp via http https www co
""".split())

def ids_of(p):
    return [str(p["id"]), *[str(x) for x in (p.get("edit_history_tweet_ids") or [])]]

def collapse(posts):
    parent = {}
    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    posts = merge_posts(posts)
    for p in posts:
        chain = ids_of(p)
        for x in chain:
            a, b = find(p["id"]), find(x)
            if a != b:
                parent[a] = b
    groups = defaultdict(list)
    for p in posts:
        groups[find(p["id"])].append(p)
    groups_all = defaultdict(set)
    for x in list(parent):
        groups_all[find(x)].add(x)
    out = []
    for key, versions in groups.items():
        versions.sort(key=lambda p: int(p["id"]) if p["id"].isdigit() else parse_time(p["created_at"]))
        latest = dict(versions[-1])
        refs, seen = [], set()
        for v in reversed(versions):
            for r in v.get("referenced_tweets") or []:
                k = (r.get("type"), str(r.get("id")))
                if k not in seen:
                    refs.append(r); seen.add(k)
            if not latest.get("in_reply_to_user_id") and v.get("in_reply_to_user_id"):
                latest["in_reply_to_user_id"] = v["in_reply_to_user_id"]
        latest["referenced_tweets"] = refs
        latest["_chain"] = sorted(groups_all[key])
        latest["_first"] = min((v["created_at"] for v in versions), key=parse_time)
        out.append(latest)
    return out

def classify(p, non_reply_ids=None):
    refs = {r.get("type") for r in p.get("referenced_tweets") or []}
    if "retweeted" in refs or "reposted" in refs:
        return "repost"
    chain = set(p.get("_chain") or ids_of(p))
    if non_reply_ids is not None:
        if chain.isdisjoint(non_reply_ids):
            return "reply"
        return "quote" if "quoted" in refs else "original"
    if "replied_to" in refs or p.get("in_reply_to_user_id"):
        return "reply"
    conv = p.get("conversation_id")
    if conv and str(conv) not in chain:
        return "reply"
    if "quoted" in refs:
        return "quote"
    return "original"

def post_text(p):
    text = (p.get("note_tweet") or {}).get("text") or p.get("text") or ""
    text = html.unescape(text)
    # Replace shortened links with readable domains where the API provides them.
    for u in (p.get("entities") or {}).get("urls") or []:
        if u.get("url") and u["url"] in text:
            display = u.get("display_url") or ""
            text = text.replace(u["url"], display)
    text = re.sub(r"https?://t\.co/\w+", "", text)
    text = re.sub(r"^(?:@[A-Za-z0-9_]{1,15}\s+)+", "", text.strip())
    return re.sub(r"\s+", " ", text).strip()

def excerpt(text, limit=180):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= limit:
        return text
    window = text[:limit]
    sentence = max(window.rfind(". "), window.rfind("! "), window.rfind("? "))
    if sentence >= int(limit * 0.4):
        return window[:sentence + 1].strip()
    cut = window.rsplit(" ", 1)[0] if " " in window else window
    return cut.rstrip(" ,;:.-")

def metric(p, key):
    return int((p.get("public_metrics") or {}).get(key) or 0)

def display_analytics(raw):
    return str(raw).strip() if isinstance(raw, str) else compact(raw)

def cross_check(sums, analytics):
    rows = []
    for key in METRICS:
        av = analytics.get(key)
        if av is None:
            continue
        cv = sums[key]
        if av == 0:
            gap = 0.0 if cv == 0 else None
            flag = cv != 0
        else:
            gap = (cv - av) / av * 100
            flag = abs(gap) > 10
        rows.append({
            "metric": key, "api_per_post_sum": cv, "analytics": av,
            "gap_pct": round(gap, 2) if gap is not None else None,
            "flag_over_10pct": flag,
        })
    return rows

def make_themes(rows, custom=None):
    if custom:
        themes = []
        for name, words in custom.items():
            if not words:
                continue
            rx = re.compile("|".join(r"(?<!\w)" + re.escape(str(w)) + r"(?!\w)" for w in words), re.I)
            hits = [r for r in rows if rx.search(r["text"])]
            if hits:
                themes.append({"name": name, "posts": len(hits), "views": sum(metric(r["p"], "impression_count") for r in hits)})
        return sorted(themes, key=lambda t: -t["posts"])[:5]
    counts = Counter()
    labels = {}
    for r in rows:
        p = r["p"]
        tags = [h.get("tag", "") for h in (p.get("entities") or {}).get("hashtags") or []]
        text = (p.get("note_tweet") or {}).get("text") or p.get("text") or ""
        text = re.sub(r"https?://\S+|@[A-Za-z0-9_]+", " ", text)
        tags += re.findall(r"#(\w+)", text)
        words = re.findall(r"[^\W\d_][^\W\d_'’-]{2,}", text.lower(), flags=re.UNICODE)
        terms = set()
        for t in tags:
            if t and len(t) <= 20:
                k = "#" + t.lower()
                labels[k] = k.upper()[:1] + t
                terms.add(k)
        for w in words:
            if w not in STOP and 3 <= len(w) <= 18 and not any("#" + w == t for t in terms):
                labels.setdefault(w, w.capitalize())
                terms.add(w)
        counts.update(terms)
    themes = []
    for k, n in counts.most_common(5):
        if n < 2 and themes:
            break
        themes.append({"name": labels[k], "posts": n})
    return themes

HANDLE_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z0-9_]{1,15})")
HANDLE_OK = re.compile(r"^[A-Za-z0-9_]{1,15}$")

def _index_users(data):
    users = {}
    raw = ((data.get("includes") or {}).get("users") if isinstance(data.get("includes"), dict) else None)
    if raw is None:
        raw = data.get("users") or {}
    items = raw.values() if isinstance(raw, dict) else (raw or [])
    for u in items:
        if isinstance(u, dict) and u.get("id") is not None:
            users[str(u["id"])] = u
    owner = data.get("user") or {}
    if owner.get("id") is not None:
        users.setdefault(str(owner["id"]), owner)
    return users

def _index_tweets(data):
    tweets = {}
    inc = data.get("includes") if isinstance(data.get("includes"), dict) else {}
    raw = inc.get("tweets") or inc.get("posts") or data.get("referenced_posts") or {}
    items = raw.values() if isinstance(raw, dict) else (raw or [])
    for t in items:
        if isinstance(t, dict) and t.get("id") is not None:
            tweets[str(t["id"])] = normalize_post(t)
    for p in data.get("posts") or []:
        if isinstance(p, dict) and p.get("id") is not None:
            tweets.setdefault(str(p["id"]), normalize_post(p))
    return tweets

def _username_for(uid, users):
    if uid is None:
        return None
    user = users.get(str(uid)) or {}
    name = str(user.get("username") or "").lstrip("@")
    return name if HANDLE_OK.fullmatch(name) else None

def _post_text_raw(p):
    return html.unescape((p.get("note_tweet") or {}).get("text") or p.get("text") or "")

def compute_circle(rows, data, own_handle, own_id=None):
    """Count replies, quotes, and @mentions of other accounts. Handles only."""
    users = _index_users(data)
    tweets = _index_tweets(data)
    own = str(own_handle or "").lstrip("@").lower()
    own_uid = str(own_id) if own_id is not None else None
    counts = defaultdict(lambda: {"replies": 0, "quotes": 0, "mentions": 0})
    unresolved = 0

    def add(handle, kind):
        name = str(handle or "").lstrip("@")
        if not HANDLE_OK.fullmatch(name) or name.lower() == own:
            return False
        counts[name.lower()][kind] += 1
        counts[name.lower()]["handle"] = name
        return True

    for r in rows:
        p = r["p"]
        refs = p.get("referenced_tweets") or []
        reply_uid = p.get("in_reply_to_user_id")
        quoted_ids = []
        for ref in refs:
            kind = ref.get("type")
            rid = str(ref.get("id") or "")
            if kind == "replied_to" and not reply_uid:
                reply_uid = (tweets.get(rid) or {}).get("author_id")
            elif kind == "quoted" and rid:
                quoted_ids.append(rid)
        if r["type"] == "reply" or reply_uid:
            if own_uid and reply_uid is not None and str(reply_uid) == own_uid:
                pass
            else:
                handle = _username_for(reply_uid, users)
                if handle:
                    add(handle, "replies")
                elif reply_uid:
                    unresolved += 1
        for qid in quoted_ids:
            author_id = (tweets.get(qid) or {}).get("author_id")
            if own_uid and author_id is not None and str(author_id) == own_uid:
                continue
            handle = _username_for(author_id, users)
            if handle:
                add(handle, "quotes")
            elif qid:
                unresolved += 1
        mentioned = set()
        for m in (p.get("entities") or {}).get("mentions") or []:
            if not isinstance(m, dict):
                continue
            name = str(m.get("username") or "").lstrip("@")
            if not name and m.get("id") is not None:
                name = _username_for(m.get("id"), users) or ""
            if name:
                mentioned.add(name.lower())
                counts[name.lower()].setdefault("handle", name if HANDLE_OK.fullmatch(name) else counts[name.lower()].get("handle"))
        for name in HANDLE_RE.findall(_post_text_raw(p)):
            mentioned.add(name.lower())
            counts[name.lower()].setdefault("handle", name)
        for key in mentioned:
            handle = counts[key].get("handle") or key
            add(handle, "mentions")

    ranked = []
    for key, c in counts.items():
        handle = c.get("handle") or key
        if handle.lower() == own:
            continue
        total = c["replies"] + c["quotes"] + c["mentions"]
        if total <= 0:
            continue
        ranked.append({
            "handle": handle,
            "replies": c["replies"],
            "quotes": c["quotes"],
            "mentions": c["mentions"],
            "total": total,
        })
    ranked.sort(key=lambda a: (-a["total"], -a["replies"], -a["quotes"], -a["mentions"], a["handle"].lower()))
    return {
        "accounts": ranked[:5],
        "unique_accounts": len(ranked),
    }, unresolved

def build(data, year, tz, handle=None, user_id=None, analytics_input=None, custom_themes=None, exclude_posts=None, include_circle=False):
    user = data.get("user") or {}
    actual_handle = str(user.get("username") or handle or "").lstrip("@")
    if handle and user.get("username") and handle.lstrip("@").lower() != actual_handle.lower():
        raise ValueError("The requested handle does not match the fetched data.")
    if user_id and str(user.get("id")) != str(user_id):
        raise ValueError("The requested user ID does not match the fetched data.")
    if not actual_handle:
        raise ValueError("Data has no user handle; pass --handle.")
    if data.get("year") is not None and int(data["year"]) != int(year):
        raise ValueError("The requested year does not match the fetched data.")
    z = ZoneInfo(tz)
    start, end = year_bounds(year, tz)
    posts = data.get("posts") or []
    posts = [normalize_post(p) for p in posts if not user.get("id") or not p.get("author_id") or str(p["author_id"]) == str(user["id"])]
    collapsed = collapse(posts)
    non = data.get("non_reply_ids")
    non_ids = set(map(str, non)) if non is not None else None
    rows = []
    reposts = 0
    for p in collapsed:
        dt = parse_time(p["_first"]).astimezone(z)
        if not (start <= dt < end):
            continue
        kind = classify(p, non_ids)
        if kind == "repost":
            reposts += 1
            continue
        rows.append({"p": p, "dt": dt, "type": kind, "text": post_text(p)})
    rows.sort(key=lambda r: r["dt"])
    if not rows:
        raise ValueError("No posts or replies were found for this account and year.")

    total = len(rows)
    types = Counter(r["type"] for r in rows)
    by_type = {k: types.get(k, 0) for k in ("original", "quote", "reply")}
    assert sum(by_type.values()) == total

    days = Counter(r["dt"].date() for r in rows)
    ds = sorted(days)
    best = cur = 1
    bs = be = st = ds[0]
    for i in range(1, len(ds)):
        if ds[i] - ds[i-1] == timedelta(days=1):
            cur += 1
        else:
            cur = 1
            st = ds[i]
        if cur > best:
            best, bs, be = cur, st, ds[i]

    months = [{"month": m+1, "label": MONTHS[m], "posts": 0, "original": 0, "quote": 0, "reply": 0} for m in range(12)]
    weekdays = Counter({d: 0 for d in ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]})
    hours = Counter({h: 0 for h in range(24)})
    day_imp = Counter()
    for r in rows:
        d = r["dt"]
        months[d.month-1]["posts"] += 1
        months[d.month-1][r["type"]] += 1
        weekdays[["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"][d.weekday()]] += 1
        hours[d.hour] += 1
        day_imp[d.date()] += metric(r["p"], "impression_count")
    bm = max(months, key=lambda m: m["posts"])
    bw = max(weekdays, key=weekdays.get)
    bh = max(hours, key=hours.get)
    peak_day = min(days, key=lambda d: (-days[d], d))

    sums = {k: sum(metric(r["p"], api) for r in rows) for k, api in METRICS.items()}
    sums["quotes_received"] = sum(metric(r["p"], "quote_count") for r in rows)
    missing_impressions = sum(1 for r in rows if (r["p"].get("public_metrics") or {}).get("impression_count") is None)

    ranked = sorted(rows, key=lambda r: (-metric(r["p"], "impression_count"), r["dt"]))
    def card(r, rank):
        p = r["p"]
        return {
            "id": p["id"], "rank": rank, "date": r["dt"].date().isoformat(),
            "date_label": date_label(r["dt"]), "type": r["type"],
            "text": excerpt(r["text"]) if r["text"] else "A post shared this year",
            "views": metric(p, "impression_count"), "likes": metric(p, "like_count"),
        }
    top = [card(r, i+1) for i, r in enumerate(ranked[:10])]
    excluded = set(map(str, exclude_posts or []))
    featured = [c for c in (card(r, i+1) for i, r in enumerate(ranked[:30])) if c["id"] not in excluded and not c["text"].startswith("A post shared this year")][:3]
    if not featured:
        featured = top[:3]
    featured = [dict(c, rank=i+1) for i, c in enumerate(featured)]

    analytics = {}
    checks = []
    warnings = list((data.get("coverage") or {}).get("warnings") or [])
    if analytics_input is not None:
        ai = analytics_input
        if ai.get("year") is not None and int(ai["year"]) != int(year):
            raise ValueError("Analytics year does not match the requested year.")
        if ai.get("handle") and str(ai["handle"]).lstrip("@").lower() != actual_handle.lower():
            raise ValueError("Analytics handle does not match the requested account.")
        metrics = ai.get("metrics", ai)
        for k in HEADLINES + ["shares"]:
            raw = metrics.get(k)
            if raw is None or raw == "":
                if k in HEADLINES:
                    warnings.append(f"Analytics screenshot value missing: {k}. It will be omitted.")
                continue
            analytics[k] = parse_count(raw)
            analytics[k + "_display"] = display_analytics(raw)
        if "impressions" not in analytics:
            raise ValueError("Analytics input must include impressions.")
        source_kind = "x_analytics"
        source_label = "X Analytics"
        checks = cross_check(sums, analytics)
        bd = ai.get("biggest_impression_day")
        if bd:
            n = parse_count(bd.get("impressions"))
            if n is not None:
                analytics["chart_notes"] = {"biggest_impression_day": {
                    "approx_impressions": n,
                    "display": ("~" if bd.get("approximate") else "") + display_analytics(bd.get("impressions")),
                    "when": bd.get("when", ""),
                }}
    else:
        source_kind = "public_posts"
        source_label = "from public post data"
        for k in METRICS:
            analytics[k] = sums[k]
            analytics[k + "_display"] = compact(sums[k])

    if "chart_notes" not in analytics and day_imp:
        d = max(day_imp, key=day_imp.get)
        if day_imp[d] > 0:
            analytics["chart_notes"] = {"biggest_impression_day": {
                "approx_impressions": day_imp[d], "display": compact(day_imp[d]),
                "when": date_label(d).title() + " (public post data)",
                "source": "public_posts",
            }}
    if missing_impressions:
        warnings.append(f"{missing_impressions} posts have no public impression count.")

    themes = make_themes(rows, custom_themes)
    imp = analytics["impressions"]
    imp_d = analytics["impressions_display"]
    near = near_milestone(imp)
    near_text = f"NEARLY {compact(near)}" if near else imp_d
    if near == 1_000_000:
        near_long = "NEARLY 1 MILLION"
    elif near:
        near_long = near_text
    else:
        near_long = imp_d

    def val(k):
        return analytics.get(k + "_display", "")
    handle_at = "@" + actual_handle
    coverage = data.get("coverage") or {}

    # Celebration tiles: strongest available metrics, never zero-value filler.
    tile_candidates = [
        ("engagements", "ENGAGEMENTS"), ("likes", "LIKES"),
        ("replies_received", "REPLIES RECEIVED"), ("reposts", "REPOSTS"),
        ("bookmarks", "BOOKMARKS"), ("profile_visits", "PROFILE VISITS"),
    ]
    tiles = [{"value": val(k), "label": label, "metric": k} for k, label in tile_candidates if (analytics.get(k) or 0) > 0][:4]
    activity_tiles = [
        {"value": f"{total:,}", "label": "POSTS + REPLIES", "metric": "posts"},
        {"value": f"{len(days):,}", "label": "ACTIVE DAYS", "metric": "active_days"},
        {"value": str(best), "label": "DAY STREAK", "metric": "longest_streak"},
    ]
    for t in activity_tiles:
        if len(tiles) < 4:
            tiles.append(t)

    highlights = []
    bd = (analytics.get("chart_notes") or {}).get("biggest_impression_day")
    if bd:
        sub = "IMPRESSIONS"
        if bd.get("source") == "public_posts":
            sub += " · PUBLIC DATA"
        highlights.append({"value": bd["display"], "label": "BIGGEST DAY", "sub": f"IMPRESSIONS · {bd.get('when','').upper()}".rstrip(" ·"), "accent": True})
    for k, label, sub in [
        ("profile_visits", "PROFILE VISITS", "PEOPLE CHECKING YOU OUT"),
        ("bookmarks", "BOOKMARKS", "SAVED BY OTHERS"),
        ("shares", "SHARES", "SENT TO SOMEONE"),
        ("likes", "LIKES", "YOUR POSTS CONNECTED"),
    ]:
        if (analytics.get(k) or 0) > 0 and len(highlights) < 4:
            highlights.append({"value": val(k), "label": label, "sub": sub})
    for h in [
        {"value": str(best), "label": "DAY STREAK", "sub": "YOU KEPT SHOWING UP"},
        {"value": f"{len(days):,}", "label": "ACTIVE DAYS", "sub": "A YEAR OF SHOWING UP"},
        {"value": f"{bm['posts']:,}", "label": "BIGGEST MONTH", "sub": MONTHS[bm["month"]-1].upper()},
    ]:
        if len(highlights) < 4:
            highlights.append(h)

    reply_share = by_type["reply"] / total
    quote_share = by_type["quote"] / total
    media = sum(1 for r in rows if (r["p"].get("attachments") or {}).get("media_keys"))
    if reply_share >= 0.5:
        persona = {"title": "THE CONVERSATIONALIST", "evidence": f"{by_type['reply']:,} replies across {len(days):,} active days, reaching {imp_d} impressions."}
    elif quote_share >= 0.4:
        persona = {"title": "THE CURATOR", "evidence": f"{by_type['quote']:,} quote posts across {len(days):,} active days, sharing your take with the world."}
    elif media / total >= 0.5:
        persona = {"title": "THE VISUAL STORYTELLER", "evidence": f"{media:,} posts with media across {len(days):,} active days."}
    elif len(days) >= 150:
        persona = {"title": "THE STEADY VOICE", "evidence": f"{total:,} posts and replies across {len(days):,} active days, with a {best}-day streak."}
    else:
        persona = {"title": "THE ORIGINAL VOICE", "evidence": f"{by_type['original']:,} original posts and {imp_d} impressions in {year}."}

    top_row = ranked[0]
    milestones = []
    seen_dates = set()
    candidates = [
        (top_row["dt"], "Your biggest moment", f"One post reached {metric(top_row['p'],'impression_count'):,} impressions."),
        (datetime.combine(peak_day, datetime.min.time()), "Your most active day", f"You shared {days[peak_day]:,} posts and replies in a single day."),
        (datetime.combine(be, datetime.min.time()), f"{best}-day streak", f"You showed up {best} consecutive {'day' if best == 1 else 'days'}."),
    ]
    for dt, title, detail in candidates:
        milestones.append({"date": dt.date().isoformat(), "date_label": date_label(dt, False), "title": title, "detail": detail})
    milestones.sort(key=lambda m: m["date"])

    montage = [{"value": imp_d, "label": "IMPRESSIONS"}]
    for k, label in [("engagements","ENGAGEMENTS"),("likes","LIKES"),("replies_received","REPLIES RECEIVED"),("reposts","REPOSTS")]:
        if (analytics.get(k) or 0) > 0:
            montage.append({"value": val(k), "label": label})
    montage += [
        {"value": f"{total:,}", "label": "POSTS + REPLIES"},
        {"value": f"{len(days):,}", "label": "ACTIVE DAYS"},
        {"value": str(best), "label": "DAY STREAK"},
    ]
    if near:
        montage.append({"value": near_text, "label": f"IMPRESSIONS IN {year}"})

    if not themes:
        themes = [
            {"name": name, "posts": n}
            for name, n in [("Original posts", by_type["original"]), ("Quote posts", by_type["quote"]), ("Replies", by_type["reply"])]
            if n
        ]

    copy = {
        "intro_kicker": f"YOUR {year} ON X",
        "intro_teasers": [f"{imp_d} IMPRESSIONS", f"{total:,} POSTS + REPLIES", f"{len(days):,} ACTIVE DAYS", f"{best}-DAY STREAK"],
        "intro_words": ["READY", "FOR", "YOUR", "YEAR?"],
        "hero_label": "IMPRESSIONS",
        "hero_caption": f"{near_long} IMPRESSIONS",
        "marquee": [f"{imp_d} IMPRESSIONS", *[f"{t['value']} {t['label']}" for t in tiles[:2]], f"{total:,} POSTS + REPLIES", handle_at, str(year)],
        "montage": montage,
        "end_title": f"SEE YOU IN {int(year)+1}",
        "end_line": f"{near_long} IMPRESSIONS. WHAT A YEAR.",
    }

    tz_name = d_tz(rows[-1]["dt"], tz)
    stats = {
        "schema_version": 1,
        "brand": {
            "name_primary": actual_handle,
            "handle": handle_at,
            "website": "",
            "year": int(year),
            "timezone": tz,
        },
        "colors": dict(DEFAULT_COLORS),
        "scope": {
            "year": int(year), "timezone": tz,
            "start": start.isoformat(), "end_exclusive": end.isoformat(),
            "includes_types": ["original", "quote", "reply"],
            "excludes_types": ["repost"],
            "replies_included": True,
            "reposts_excluded": reposts,
            "edit_versions_collapsed": len(posts) - len(collapsed),
            "classification_source": data.get("classification_source", "metadata" if non_ids is None else "non_reply_search"),
            "complete": bool(coverage.get("complete", False)),
            "year_to_date": bool(coverage.get("year_to_date", False)),
            "first_post": rows[0]["dt"].isoformat(),
            "last_post": rows[-1]["dt"].isoformat(),
        },
        "source": {
            "headline_type": source_kind,
            "headline_label": source_label,
            "headline_totals": "User-provided X Analytics Overview" if analytics_input is not None else "Sum of public metrics on retrieved posts and replies",
            "activity": "X posts and replies, with edited posts collapsed to their latest version; reposts excluded.",
        },
        "analytics": analytics,
        "public_post_sums": sums,
        "cross_check": checks,
        "totals": {
            "posts_including_replies": total,
            "by_type": by_type,
            "active_days": len(days),
            "with_media": media,
        },
        "rhythm": {
            "monthly": months,
            "busiest_month": {k: bm[k] for k in ("month","label","posts")},
            "busiest_weekday": {"day": bw, "posts": weekdays[bw]},
            "busiest_hour": {"hour": bh, "label": hour_label(bh), "posts": hours[bh], "timezone": tz, "timezone_label": tz_name},
            "weekday_distribution": dict(weekdays),
            "hour_distribution": {str(h): hours[h] for h in range(24)},
            "longest_streak_days": best,
            "longest_streak_range": [bs.isoformat(), be.isoformat()],
            "peak_activity_day": {"date": peak_day.isoformat(), "posts": days[peak_day]},
            "includes_replies": True,
        },
        "themes": themes,
        "top_posts_by_impressions": top,
        "featured_posts": featured,
        "milestones": milestones,
        "persona": persona,
        "copy": copy,
    }
    stats["copy"]["hero_tiles"] = tiles
    stats["copy"]["highlights"] = highlights
    if analytics_input is not None:
        stats["source"]["analytics_range"] = analytics_input.get("range_label", "")
    stats["warnings"] = warnings
    if include_circle:
        circle, unresolved = compute_circle(rows, data, actual_handle, user.get("id") or user_id)
        stats["circle"] = circle
        if unresolved:
            warnings.append(
                f"{unresolved} reply or quote targets could not be resolved to a handle. "
                "Include includes.users (id, username) and includes.tweets (id, author_id) in connector data."
            )
            stats["warnings"] = warnings
    return stats

from datetime import datetime
DEFAULT_COLORS = {
    "background": "#000000",
    "primary": "#2F7BFF",
    "primary_bright": "#56ACFF",
    "accent": "#00E5FF",
    "text": "#FFFFFF",
    "muted": "#8A9BB8",
}

def d_tz(dt, tz):
    zones = {
        "America/Chicago": "CT", "US/Central": "CT",
        "America/New_York": "ET", "US/Eastern": "ET",
        "America/Denver": "MT", "US/Mountain": "MT",
        "America/Los_Angeles": "PT", "US/Pacific": "PT",
        "UTC": "UTC", "Etc/UTC": "UTC",
    }
    if tz in zones:
        return zones[tz]
    name = dt.tzname() or tz
    return name if len(name) <= 5 else tz.split("/")[-1].replace("_", " ")[:12]

def load_input(path):
    data = read_json(path)
    if not isinstance(data, dict) or "posts" not in data:
        raise ValueError("Input must be a JSON object with a 'posts' array. See README for the input format.")
    return data

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    add_account_args(ap)
    ap.add_argument("--out", "--output-dir", dest="out", default="work", help="Working directory (default: work)")
    ap.add_argument("--input", help="Fetched posts JSON (default: <out>/raw/posts.json)")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--analytics", help="JSON transcribed from the user's X Analytics Overview screenshot")
    group.add_argument("--public-only", action="store_true", help="Confirm the user declined to provide analytics; label results as public post data")
    ap.add_argument("--themes", help="Optional JSON object mapping theme names to lists of keywords")
    ap.add_argument("--exclude-post", action="append", default=[], help="Post ID to omit from featured cards; still counted in stats")
    ap.add_argument("--config", help="Optional presentation config JSON (brand, colors, copy, wordmark)")
    ap.add_argument("--include-circle", action="store_true",
                    help="Opt in to computing the private circle block (off by default)")
    a = ap.parse_args()
    if not a.analytics and not a.public_only:
        ap.error("Pass --analytics <file>, or --public-only if the user declined to share an analytics screenshot.")
    check_timing(a.year)
    out = Path(a.out)
    data = load_input(a.input or out / "raw" / "posts.json")
    config = read_json(a.config) if a.config else None
    include_circle = bool(a.include_circle or (config or {}).get("include_circle"))
    stats = build(data, a.year, a.timezone, a.handle, a.user_id,
                  read_json(a.analytics) if a.analytics else None,
                  read_json(a.themes) if a.themes else None, a.exclude_post,
                  include_circle=include_circle)
    if config:
        from presentation import merge_config
        stats = merge_config(stats, {k: v for k, v in config.items() if k != "include_circle"})
    dest = out / "stats.json"
    write_json(dest, stats)
    for w in stats["warnings"]:
        print("WARNING:", w, file=sys.stderr)
    for c in stats["cross_check"]:
        mark = "FLAG" if c["flag_over_10pct"] else "ok"
        print(f"[{mark}] {c['metric']}: public posts {c['api_per_post_sum']:,} vs analytics {c['analytics']:,}; gap {c['gap_pct']}%")
    print(f"Wrote {dest}: {stats['totals']['posts_including_replies']:,} posts and replies.")

if __name__ == "__main__":
    try:
        main()
    except ValueError as e:
        raise SystemExit(str(e))
