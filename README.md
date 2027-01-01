# X Year in Review

A beat-synced motion-graphics engine that turns an X account's year into two shareable videos:
**vertical 1080×1920** and **square 1080×1080**, 30 fps H.264 MP4 with AAC audio.
The video opens with a countdown, reveals the year's headline reach on the music drop, and continues
through highlights, activity, monthly rhythm, topics, standout posts, milestones, a persona, a rapid
montage, and an end card. An optional **Your circle** scene can appear after topics when it is
explicitly enabled.

This guide is written for a bot running the process as well as for a person. Follow the steps in order.
Do not render until the data check passes, and do not deliver until the self-review passes.

## Requirements

- **Node.js 18+** and npm
- **ffmpeg** and **ffprobe** on PATH
- **Python 3.10+** with **librosa**, **numpy**, and **scipy** (Pillow is optional, for contact sheets)
- **Chromium Headless Shell** for Remotion. System Google Chrome no longer supports the old
  headless mode and fails. After `npm ci --prefix remotion`, run `npx remotion browser ensure`
  in `remotion/` and pass that `chrome-headless-shell` binary with `--browser`.
- An X API bearer token for fetching posts, set as the environment variable `X_BEARER_TOKEN`.
  A bot can instead supply posts it retrieved through an approved X connector (see below).

From the repository root:

```bash
npm ci --prefix remotion
python3 -m pip install -r requirements.txt
cd remotion && npx remotion browser ensure && cd ..
```

```bash
cd remotion
npx remotion browser ensure
# Prints a path like:
# .../chrome-headless-shell-linux64/chrome-headless-shell
```

Pass that binary to the renderer:

```bash
python3 scripts/render.py --stats work/stats.json --work work --out renders --format both \
  --browser /path/to/chrome-headless-shell
```

`REMOTION_BROWSER_EXECUTABLE` can point at the same file. If `--browser` is omitted, the renderer
looks for a Remotion-managed `chrome-headless-shell` first.

## Quick test with the example

```bash
python3 scripts/prepare_audio.py --audio music/default_track_majik.aiff --out work
cp examples/stats.example.json work/stats.json

# The example has known gaps between public per-post counts and account analytics
# for reposts and bookmarks. The first check reports them.
python3 scripts/data_check.py --stats work/stats.json
python3 scripts/data_check.py --stats work/stats.json \
  --acknowledge "Example: reviewed gaps; analytics totals remain authoritative."

# Short preview in both formats
python3 scripts/render.py --stats work/stats.json --work work --out renders \
  --format both --start 7 --duration 1 --draft
```

## End-to-end process

### a. Collect inputs

Ask for:

1. **X handle** (or numeric user ID).
2. **Year**.
3. **Timezone**, as an IANA name such as `America/Chicago` or `Europe/Berlin`.
4. **X Analytics Overview screenshot for the year.** Confirm that the screenshot belongs to this
   account and covers the same year. If the user cannot provide it, continue only with clearly
   labeled public post data.
5. Optional **music**. The default is the bundled `music/default_track_majik.aiff`.
6. Optional **wordmark**: a transparent image, or text. By default no wordmark is shown.
7. Optional **Your circle** scene. This is **off by default**. Ask before enabling it: the scene
   shows the handles the user replied to, quoted, or mentioned, and some users do not want to
   reveal those connections.

Never ask the user to paste an API token into chat or commit one to the repository.
Read credentials only from environment variables.

### Fetch and compute

```bash
python3 scripts/fetch_posts.py \
  --handle example_user --year 2026 --timezone America/Chicago --out work

# Use --user-id 123456 instead of --handle if preferred.
```

The fetcher uses full-archive search by default and falls back to the user timeline if full-archive
search is unavailable. The timeline only returns the account's most recent 3,200 posts, so fallback
coverage is flagged for review. Use `--source both` to merge the timeline and archive, at the cost
of additional API requests. Raw responses stay in `work/raw/`, which Git ignores.

Transcribe the analytics screenshot into `work/analytics.json`. See
`examples/analytics.example.json`. Values may be integers or X's displayed strings such as `"982.9K"`.
Omit fields that are not visible; do not guess.

```bash
python3 scripts/compute_stats.py \
  --handle example_user --year 2026 --timezone America/Chicago \
  --out work --analytics work/analytics.json
```

If the user declines to share analytics, replace `--analytics work/analytics.json` with
`--public-only`. The video then displays **"Stats from public post data"**.

Optional arguments:

- `--themes work/themes.json`: an object mapping topic names to keyword lists,
  for example `{"Music": ["music", "song", "synth"], "Travel": ["travel", "trip"]}`.
  The five most frequent topics are shown. Without it, topics are derived from frequent words and hashtags.
- `--exclude-post ID`: leave a post off the featured cards while still counting it.
- `--config work/config.json`: merge presentation settings into `stats.json`.
- `--include-circle`: opt in to the **Your circle** block. Off by default. The same switch is
  `include_circle: true` in the config file. Without this flag, `stats.json` contains no circle
  data and the video omits the scene. Circle stats use handles only: no names, avatars, or extra
  API calls.

#### Supplying posts from a connector

Save a JSON file as `work/raw/posts.json` with this shape:

```json
{
  "user": {"id": "123", "username": "example_user"},
  "year": 2026,
  "timezone": "America/Chicago",
  "posts": [],
  "includes": {
    "tweets": {},
    "users": {}
  },
  "non_reply_ids": null,
  "classification_source": "metadata",
  "coverage": {"complete": true, "year_to_date": false, "warnings": []}
}
```

Put all X API v2 post objects in `posts`, including replies, across every page.
Include `id`, `created_at`, `text`, `author_id`, `public_metrics`, `referenced_tweets`,
`in_reply_to_user_id`, `conversation_id`, `edit_history_tweet_ids`, and, when available,
`note_tweet`, `attachments`, and `entities`.
For the most accurate classification, run a second complete search with
`from:example_user -is:retweet -is:reply` and put every returned ID and edit-history ID in
`non_reply_ids`. Set `coverage.complete` to false if any page is missing.

The built-in fetcher already stores X API expansions in `includes`. Connector data should do the
same when **Your circle** is enabled:

- `includes.users`: objects with `id` and `username` for reply targets, mention IDs, and authors of
  referenced posts.
- `includes.tweets` (or `includes.posts`): referenced posts with `id` and `author_id`, so quotes and
  replies can be attributed when the username is not on the user's own post.

`entities.mentions` may include `username` and `id`. Mentions in post text are also counted.
Without those expansions, unresolved reply and quote targets are skipped and a warning is recorded.
No extra profile lookups are made.

### b. DATA CHECK gate — required before rendering

```bash
python3 scripts/data_check.py --stats work/stats.json --analytics work/analytics.json
```

The renderer refuses to run without a passing check for the exact current `stats.json`.
Rerun the check after editing that file.

1. **Replies are included by default** in total activity, monthly counts, active days, streaks,
   weekdays, peak hour, topics, and top posts. Reposts made by the user are excluded.
   Confirm `scope.replies_included` is true.
2. **Headline totals come from the user's X Analytics screenshot**: impressions, engagements,
   likes, replies received, reposts, bookmarks, and profile visits. Shares are optional.
   These are account-level totals; do not replace them with sums of public post metrics.
   If there is no screenshot, label the statistics **"from public post data"**.
3. **Cross-check** computed per-post sums against analytics. The script flags any difference
   **greater than 10%**: `(public per-post sum − analytics) / analytics`.
   Investigate each flag: check for missing pages, missing replies, wrong dates, or a transcription
   error. If the difference is explained by the two sources measuring different things, keep the
   analytics figure and rerun with `--acknowledge "explanation"`. Tell the user about unresolved
   discrepancies. Never acknowledge a flag without reviewing it.
4. **Classification rules**, applied in this order:
   - **Edits:** collapse each `edit_history_tweet_ids` chain into one post. Keep the latest version
     and date it by the first version.
   - **Repost:** a post that reposts another post is excluded.
   - **Reply:** when a complete non-reply search is available, every remaining post absent from that
     search is a reply. This catches replies whose metadata is missing. If that search is unavailable,
     a post is a reply when it has a `replied_to` reference, an `in_reply_to_user_id`, or a
     `conversation_id` belonging to another post.
   - **Quote:** a non-reply post that quotes another post.
   - **Original:** every other post.
   - A reply that also quotes a post counts once, as a reply.
   - **original + quote + reply must equal total posts.** Monthly counts must also equal the total.
5. Days, weeks, and hours use the requested timezone. A streak is consecutive local calendar days
   with at least one post or reply. Top posts are ranked by per-post impressions.
6. **Your circle is optional and off by default.** Enable it only when the user wants those
   connections shown. When `circle` is present, `data_check.py` verifies handles, per-type counts,
   totals, the top-5 limit, and that the user's own handle is excluded. When `circle` is absent,
   the check is unchanged.

### c. Creative rules — make the user look as cool as possible

The viewer should think: that was my year, it was pretty cool, and I want to share this.

- Write **hype, celebratory copy in second person**: "YOUR BIGGEST MONTH", "YOU SHOWED UP".
- Put the **strongest true numbers first**.
- Use **honest rounding only**. "Nearly 1M" for 982.9K is fine. Never round a number up into a
  milestone the user has not reached, and never invent a comparison.
- **Skip weak-looking stats**, such as a low engagement rate or a zero count. Replace them with
  stronger true statistics using `copy.hero_tiles`, `copy.highlights`, and `copy.montage`.
- Choose a **flattering persona title that the data supports**, and keep its evidence factual.
- Review featured posts and milestones. Choose positive moments the user would be happy to share.
  You may replace the generated milestones with up to three verified events from the user's year.
- Make the **end card worth reposting**: a strong closing line, the user's handle, and an optional
  small wordmark. When a wordmark is supplied, it stays in the bottom-right corner for the whole
  video at about 0.8 opacity.
- The default base is **true black `#000000`** with blue and white accents. Users may choose other
  accent colors.

Edit `work/stats.json` directly or create a separate configuration based on
`examples/config.example.json`. Pass that configuration to either `compute_stats.py --config` or
`render.py --config`.

```json
{
  "brand": {
    "website": "",
    "wordmark": "",
    "wordmark_text": ""
  },
  "colors": {
    "background": "#000000",
    "primary": "#2F7BFF",
    "primary_bright": "#56ACFF",
    "accent": "#00E5FF",
    "text": "#FFFFFF",
    "muted": "#8A9BB8"
  },
  "copy": {
    "intro_kicker": "YOUR YEAR ON X",
    "end_title": "THAT WAS A GREAT YEAR"
  },
  "include_circle": false
}
```

Every scene label can be overridden in `copy`; the full list of neutral default labels is in
`remotion/src/copy.ts`. Relative wordmark paths in a configuration are resolved from the repository
root. You can also pass `--wordmark /path/to/logo.png` to the renderer.
Personalize the copy for each user, and keep text short enough to read on a phone.

### d. Prepare music and render

```bash
# Default track: uses its verified beat map
python3 scripts/prepare_audio.py --out work

# Or any other track the user has the right to use
# python3 scripts/prepare_audio.py --audio /path/to/song.mp3 --out work

python3 scripts/render.py --stats work/stats.json --work work --out renders --format both
```

For a custom track, audio preparation detects the tempo, builds a BPM and downbeat grid, detects
the drop, and cuts the track so the drop follows a four-bar intro. Scene boundaries follow the
resulting beat grid. It masters to **−14 LUFS** with a true peak of **−1 dBTP or lower**, using gain
and transparent peak limiting only. The bundled source file is never modified.

Automatic drop detection is heuristic. Check the reported drop time against the music.
Use `--drop SECONDS` (time in the source file) or `--bpm VALUE` to correct it.
Tracks shorter than 20 seconds are rejected. By default the output is at most 40 bars or
90 seconds; raise the duration limit with `--max-duration`.

Outputs are `renders/recap_vertical.mp4` and `renders/recap_square.mp4`.
When a video is rendered again, the previous version moves to `renders/attempts/`.
Use `--format vertical` or `--format square` for one format, `--still FRAME` for a still image,
or `--draft` for a faster preview without motion blur. Final delivery should use full-quality renders.

**Rendering on the user's connected computer:** offer this when the user's computer is connected and
faster. Ask permission first. Each command on that computer needs approval, so batch setup and
render into **one script**: copy the repository, `work/stats.json`, its check report, and prepared
audio (excluding `node_modules` and raw posts), create the venv, install npm and Python
dependencies, run `npx remotion browser ensure`, render both formats with that
`chrome-headless-shell`, extract review frames, and copy the results back. A first run should take
one or two approvals instead of several failed retries. Otherwise render on the bot's own machine.

### e. SELF-REVIEW loop

1. Extract frames from **both** videos:

   ```bash
   python3 scripts/review.py --video renders/recap_vertical.mp4 \
     --beat-map work/audio/beat_map.json --stats work/stats.json --out renders/review/vertical
   python3 scripts/review.py --video renders/recap_square.mp4 \
     --beat-map work/audio/beat_map.json --stats work/stats.json --out renders/review/square
   ```

   This captures the drop, every transition, a settled frame from every scene, and sampled beats.
   It also checks dimensions, duration, and loudness. Pass `--stats` so review follows the 10-scene
   default or the 11-scene cut when circle data is present. If `--stats` is omitted, review looks
   for `stats.json` beside the working directory.

2. Look at the extracted images and check:
   - no overlapping elements or leftover content from the previous scene;
   - no clipped text, and no text too small to read on a phone;
   - every number and claim on screen matches `stats.json`;
   - the source label is present when using public post data;
   - the base background is true black unless the user chose another color;
   - the wordmark, if any, is a small persistent bottom-right overlay at about 0.8 opacity, clear of
     the progress bar and cards;
   - cards, tiles, and text blocks stay inside 60px margins on vertical and 48px on square;
   - the music and visuals hit the drop together, the soundtrack fades over about 1.5–2 seconds,
     the last half-second is near silence, and the end card is held through that fade;
   - loudness is about **−14 LUFS** and true peak is **≤ −1 dBTP**.

3. Run a **video-review pass** on the full video as well, if a video understanding tool is available.
   Verify its claims against extracted frames and audio measurements: it can miss fast effects or
   report problems that are not present. If it is unavailable, inspect the full sequence
   as closely as possible and note the limitation.

4. If there are issues, fix them, rerun the data check if stats changed, re-render, and review again.
   **Allow at most three fix-and-re-render rounds.** If issues remain after the third round,
   **stop**. Report the remaining issues and what was tried to the user, and show the attempts
   (previous renders or their key frames) so the user can direct the next pass.
   Do not continue beyond this limit without the user's direction.

### f. Deliver

Send the **vertical MP4 first**, then the **square MP4**.
Include a short note with the key statistics and the data definitions: which date range and timezone
were used, whether headline totals came from X Analytics or public post data, that replies are
included, and that reposts are excluded. Say whether the optional circle scene was included.
Do not post or publish the videos unless the user explicitly asks.

## Repository layout

```text
remotion/    Remotion source, fonts, package files and configuration
scripts/     Fetching, statistics, data checks, audio preparation, rendering and review
music/       Default soundtrack, its beat map, and its separate license
examples/    Example statistics, analytics input, and presentation configuration
assets/      Placeholder and instructions for an optional wordmark
```

The example statistics come from MAJIK's 2026 account. Keep working data for other users out of
version control.

## License

The code is available under the [MIT License](LICENSE).
The default soundtrack is **not** covered by the MIT License; see
[music/LICENSE-TRACK.md](music/LICENSE-TRACK.md).
Bundled fonts use the SIL Open Font License 1.1; see
[remotion/public/fonts/NOTICE.md](remotion/public/fonts/NOTICE.md).
Remotion and other dependencies retain their own licenses; check Remotion's license terms for your use.
