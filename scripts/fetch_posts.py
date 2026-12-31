#!/usr/bin/env python3
"""Fetch a full year of X posts, including replies. Credentials come only from X_BEARER_TOKEN."""
import argparse, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from common import *

API = "https://api.x.com/2"
FIELDS = "id,text,author_id,created_at,public_metrics,referenced_tweets,in_reply_to_user_id,conversation_id,edit_history_tweet_ids,note_tweet,attachments,entities"

class APIError(RuntimeError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status

class Client:
    def __init__(self, max_wait=900):
        token = os.environ.get("X_BEARER_TOKEN", "").strip()
        if not token:
            raise SystemExit("Set the X_BEARER_TOKEN environment variable to an X API bearer token.")
        self.token = token
        self.max_wait = max_wait
        self.calls = 0

    def get(self, path, params=None):
        url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
        for attempt in range(6):
            req = urllib.request.Request(url, headers={"Authorization": "Bearer " + self.token, "User-Agent": "x-year-in-review/1.0"})
            try:
                self.calls += 1
                with urllib.request.urlopen(req, timeout=60) as resp:
                    return json.load(resp)
            except urllib.error.HTTPError as e:
                if e.code == 429 or 500 <= e.code < 600:
                    wait = min(60, 2 ** (attempt + 1))
                    if e.code == 429:
                        reset = e.headers.get("x-rate-limit-reset")
                        if reset and reset.isdigit():
                            wait = max(1, int(reset) - time.time() + 1)
                    if wait > self.max_wait:
                        raise APIError(e.code, f"X API rate limit: retry in about {int(wait)} seconds.") from None
                    print(f"X API returned {e.code}; retrying in {int(wait)}s.", file=sys.stderr)
                    time.sleep(wait)
                    continue
                detail = e.read().decode("utf-8", "replace")[:800].replace(self.token, "[redacted]")
                raise APIError(e.code, f"X API {e.code} on {path}: {detail}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == 5:
                    raise RuntimeError(f"Network error while contacting X API: {type(e).__name__}") from None
                time.sleep(min(30, 2 ** (attempt + 1)))
        raise RuntimeError(f"X API request failed after several retries: {path}")

def normalize_post(p):
    p = dict(p)
    p["id"] = str(p["id"])
    aliases = {
        "referenced_posts": "referenced_tweets",
        "edit_history_post_ids": "edit_history_tweet_ids",
        "note_post": "note_tweet",
    }
    for new, old in aliases.items():
        if new in p and old not in p:
            p[old] = p[new]
    return p

def add_includes(target, incoming):
    if not incoming:
        return
    for key in ("tweets", "posts"):
        items = incoming.get(key) or []
        if isinstance(items, dict):
            items = list(items.values())
        for it in items:
            target.setdefault("tweets", {})[str(it["id"])] = normalize_post(it)
    users = incoming.get("users") or []
    if isinstance(users, dict):
        users = list(users.values())
    for u in users:
        target.setdefault("users", {})[str(u["id"])] = u

def paginate(client, path, params, token_name, includes):
    posts, seen = [], set()
    token = None
    params = dict(params)
    while True:
        if token:
            params[token_name] = token
        page = client.get(path, params)
        posts.extend(normalize_post(p) for p in page.get("data") or [])
        add_includes(includes, page.get("includes"))
        token = (page.get("meta") or {}).get("next_token")
        if not token:
            break
        if token in seen:
            raise RuntimeError("X API repeated a pagination token.")
        seen.add(token)
    return posts

def fetch_source(client, source, user, start, end, non_replies, includes):
    base = {
        "start_time": iso_utc(start),
        "end_time": iso_utc(end),
        "tweet.fields": FIELDS,
    }
    if not non_replies:
        base.update({"expansions": "referenced_tweets.id,referenced_tweets.id.author_id", "user.fields": "username"})
    if source == "archive":
        q = f"from:{user['username']} -is:retweet"
        if non_replies:
            q += " -is:reply"
        base.update(query=q, max_results=500)
        return paginate(client, "/tweets/search/all", base, "next_token", includes)
    base.update(max_results=100, exclude="retweets,replies" if non_replies else "retweets")
    return paginate(client, f"/users/{user['id']}/tweets", base, "pagination_token", includes)

def merge_posts(posts):
    by_id = {}
    for raw in posts:
        p = normalize_post(raw)
        old = by_id.get(p["id"])
        if old is None:
            by_id[p["id"]] = p
        else:
            merged = dict(old)
            for k, v in p.items():
                if v is not None:
                    merged[k] = v
            by_id[p["id"]] = merged
    return list(by_id.values())

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    add_account_args(ap)
    ap.add_argument("--out", "--output-dir", dest="out", default="work", help="Working directory (default: work)")
    ap.add_argument("--source", choices=["auto", "archive", "timeline", "both"], default="auto",
                    help="auto: full-archive search, falling back to the timeline if unavailable; both: merge both sources")
    ap.add_argument("--max-wait", type=int, default=900, help="Maximum rate-limit wait in seconds")
    a = ap.parse_args()
    check_timing(a.year)
    start, end = year_bounds(a.year, a.timezone)
    now = datetime.now(timezone.utc)
    if start >= now:
        raise SystemExit("The requested year has not started yet.")
    partial_year = end > now
    if partial_year:
        end = now - timedelta(seconds=60)
    client = Client(a.max_wait)
    user_params = {"user.fields": "description,public_metrics,url,username,name"}
    if a.handle:
        handle = a.handle.strip().lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9_]{1,15}", handle):
            raise SystemExit("Invalid X handle.")
        user = client.get("/users/by/username/" + handle, user_params).get("data")
    else:
        if not a.user_id.isdigit():
            raise SystemExit("User ID must be numeric.")
        user = client.get("/users/" + a.user_id, user_params).get("data")
    if not user:
        raise SystemExit("X user not found.")

    includes = {"tweets": {}, "users": {}}
    all_posts, results, warnings = [], {}, []
    sources = ["archive", "timeline"] if a.source in ("auto", "both") else [a.source]
    for source in sources:
        try:
            print(f"Fetching {source}: all posts including replies...", file=sys.stderr)
            posts = fetch_source(client, source, user, start, end, False, includes)
            all_posts.extend(posts)
            results[source] = {"posts": len(posts), "complete": True}
            try:
                print(f"Fetching {source}: non-replies for classification...", file=sys.stderr)
                non = fetch_source(client, source, user, start, end, True, includes)
                all_posts.extend(non)
                results[source]["_non_replies"] = non
            except APIError as e:
                warnings.append(f"{source}: non-reply classification query failed ({e.status}).")
        except APIError as e:
            if a.source == "auto" and source == "archive" and e.status in (400, 402, 403, 404):
                warnings.append(f"Full-archive search unavailable ({e.status}); fell back to the user timeline, which only covers the most recent 3,200 posts.")
                continue
            if a.source == "both" and results:
                warnings.append(f"{source} fetch failed ({e.status}); continuing with the other source.")
                continue
            raise
        if a.source == "auto":
            break

    all_posts = [p for p in merge_posts(all_posts)
                 if not p.get("author_id") or str(p["author_id"]) == str(user["id"])]

    # Prefer archive classification because it covers the full year.
    non_ids = None
    classification_source = "metadata"
    if "archive" in results and "_non_replies" in results["archive"]:
        non = results["archive"]["_non_replies"]
        non_ids = sorted({str(x) for p in non for x in [p["id"], *(p.get("edit_history_tweet_ids") or [])]})
        classification_source = "archive_non_reply_search"
    elif "timeline" in results and "_non_replies" in results["timeline"]:
        non = results["timeline"]["_non_replies"]
        non_ids = sorted({str(x) for p in non for x in [p["id"], *(p.get("edit_history_tweet_ids") or [])]})
        classification_source = "timeline_non_reply_query"

    # Timeline-only classification cannot classify archive posts older than the timeline.
    timeline_oldest = None
    if classification_source == "timeline_non_reply_query":
        times = [p["created_at"] for p in results["timeline"]["_non_replies"] if p.get("created_at")]
        timeline_oldest = min(times, key=parse_time) if times else None
        if len(results) > 1:
            non_ids = None
            classification_source = "metadata"

    complete = "archive" in results
    if not complete:
        warnings.append("Coverage is based only on the user timeline. Verify that the earliest posts of the year are present.")
    if partial_year:
        warnings.append("The requested year is still in progress; this is a year-to-date recap.")
    for s in results.values():
        s.pop("_non_replies", None)

    out = Path(a.out)
    data = {
        "user": {k: user.get(k) for k in ("id", "username", "name", "url", "public_metrics") if k in user},
        "year": a.year,
        "timezone": a.timezone,
        "posts": sorted(all_posts, key=lambda p: parse_time(p["created_at"])),
        "includes": includes,
        "non_reply_ids": non_ids,
        "classification_source": classification_source,
        "coverage": {
            "start": iso_utc(start), "end": iso_utc(end),
            "complete": complete, "year_to_date": partial_year,
            "sources": results, "warnings": warnings,
        },
    }
    dest = out / "raw" / "posts.json"
    write_json(dest, data)
    for w in warnings:
        print("WARNING:", w, file=sys.stderr)
    print(f"Saved {len(all_posts)} posts to {dest} ({client.calls} API calls).")

if __name__ == "__main__":
    try:
        main()
    except (APIError, RuntimeError) as e:
        raise SystemExit(str(e))
