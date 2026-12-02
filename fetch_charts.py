#!/usr/bin/env python3
"""Fetch Spotify daily Top 200 charts per country and write charts.json.

Data source: kworb.net (https://kworb.net/spotify/), which mirrors the
Spotify Charts daily Top 200 for each country. The official Spotify Web API
cannot supply this data: since Nov 2024 new apps cannot read Spotify-owned
playlists (country Top 50s return 404/403), and the Spotify Charts service
endpoint for per-country charts requires auth. kworb's pages are plain HTML,
fetchable with no credentials, and each track link carries the Spotify track
ID, so "Listen on Spotify" links need no API either. Album art comes from
Spotify's public oEmbed endpoint (no auth).

Output: charts.json next to this script, shaped as:
  {
    "generated": "<UTC ISO timestamp>",
    "chart_date": "YYYY-MM-DD",            # newest chart date found
    "source": "kworb.net ...",
    "countries_with_charts": <int>,
    "countries": {
      "US": {"name": "United States", "iso": "US", "chart_date": "2026-11-29",
             "top": [{"rank": 1, "title": "...", "artist": "...",
                      "art": "https://... (or null)",
                      "spotify_url": "https://open.spotify.com/track/...",
                      "movement": "=",
                      "streams": 1572406, "streams_change": 45513}, ... up to 5]}
    }
  }

Freshness guard: a country page is kept only if its chart date is within
2 days of the newest date seen across all pages. This drops dead charts
(e.g. Russia, frozen at 2022/04/07 after Spotify left the market).

Exits non-zero and writes NOTHING if the index cannot be fetched, no
country page parses, or no country passes the freshness check.

Stdlib only. Runs on plain Python 3 (Windows, macOS, Linux, GitHub
Actions runners). No API keys, no secrets.
"""

import html as html_mod
import json
import os
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

INDEX_URL = "https://kworb.net/spotify/"
COUNTRY_URL = "https://kworb.net/spotify/country/{cc}_daily.html"
OEMBED_URL = "https://open.spotify.com/oembed?url=https://open.spotify.com/track/{tid}"
SPOTIFY_URL = "https://open.spotify.com/track/{tid}"
TOP_N = 5
MAX_WORKERS_KWORB = 6
MAX_WORKERS_OEMBED = 10
TIMEOUT = 25
FRESH_DAYS = 2

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}


def fetch(url, timeout=TIMEOUT):
    """GET a URL, return decoded text. Raises on any failure."""
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise urllib.error.HTTPError(url, resp.status, "non-200", None, None)
        raw = resp.read()
    return raw.decode("utf-8", "replace")


def fetch_with_retry(url, timeout=TIMEOUT, retries=1):
    last = None
    for _ in range(retries + 1):
        try:
            return fetch(url, timeout)
        except Exception as exc:  # noqa: BLE001 - retry then report
            last = exc
    raise last


ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
ANCHOR_RE = re.compile(r'<a href="([^"]+)">([^<]+)</a>')
DATE_RE = re.compile(r"Spotify Daily Chart - (.+?) - (\d{4})/(\d{2})/(\d{2})")
INDEX_LINK_RE = re.compile(r"country/([a-z]{2})_daily\.html")
TRACK_ID_RE = re.compile(r"\.\./track/([A-Za-z0-9]+)\.html")


def strip_tags(s):
    return html_mod.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def _parse_int(s):
    """'1,572,406' -> 1572406; '+45,513' -> 45513; anything else -> None."""
    txt = strip_tags(s).replace(",", "").strip()
    if not txt or not re.fullmatch(r"[+-]?\d+", txt):
        return None
    try:
        return int(txt)
    except ValueError:
        return None


def parse_country_page(cc, page):
    """Return (country_name, chart_date_str, top_list) or raise ValueError."""
    m = DATE_RE.search(page)
    if not m:
        raise ValueError("no chart date in page")
    name = html_mod.unescape(m.group(1)).strip()
    date = "%s-%s-%s" % (m.group(2), m.group(3), m.group(4))
    top = []
    for row in ROW_RE.findall(page):
        tds = TD_RE.findall(row)
        if len(tds) < 3:
            continue  # header row
        rank_txt = strip_tags(tds[0])
        if not rank_txt.isdigit():
            continue
        rank = int(rank_txt)
        if rank > TOP_N:
            continue
        movement = strip_tags(tds[1])
        anchors = ANCHOR_RE.findall(tds[2])
        if len(anchors) < 2:
            continue
        artist = html_mod.unescape(anchors[0][1]).strip()
        title = html_mod.unescape(anchors[1][1]).strip()
        tid_m = TRACK_ID_RE.search(anchors[1][0])
        if not tid_m:
            continue
        # Streams columns: Pos | P+ | Artist | Days | Pk | (x?) | Streams | Streams+ | ...
        streams = _parse_int(tds[6]) if len(tds) > 6 else None
        streams_change = _parse_int(tds[7]) if len(tds) > 7 else None
        top.append(
            {
                "rank": rank,
                "title": title,
                "artist": artist,
                "art": None,
                "spotify_url": SPOTIFY_URL.format(tid=tid_m.group(1)),
                "movement": movement,
                "streams": streams,
                "streams_change": streams_change,
                "_tid": tid_m.group(1),
            }
        )
    top.sort(key=lambda t: t["rank"])
    if len(top) < TOP_N:
        raise ValueError("only %d chart rows parsed" % len(top))
    return name, date, top


def fetch_art(tid):
    """Album art URL for a track via Spotify's public oEmbed endpoint."""
    try:
        data = json.loads(fetch_with_retry(OEMBED_URL.format(tid=tid), timeout=15))
        return data.get("thumbnail_url")
    except Exception:  # noqa: BLE001 - art is best-effort
        return None


def fetch_country(cc):
    """Fetch + parse one country's daily chart. Returns dict or raises."""
    page = fetch_with_retry(COUNTRY_URL.format(cc=cc))
    name, date, top = parse_country_page(cc, page)
    return {"cc": cc.upper(), "name": name, "chart_date": date, "top": top}


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(here, "charts.json")

    print("Fetching country list from %s ..." % INDEX_URL, flush=True)
    try:
        index = fetch_with_retry(INDEX_URL)
    except Exception as exc:  # noqa: BLE001
        print("FATAL: could not fetch kworb index: %s" % exc, file=sys.stderr)
        return 1
    codes = sorted(set(INDEX_LINK_RE.findall(index)))
    if not codes:
        print("FATAL: no country links found on kworb index page", file=sys.stderr)
        return 1
    print("Found %d country pages." % len(codes), flush=True)

    results, failures = [], []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_KWORB) as pool:
        for cc, res in zip(codes, pool.map(_safe_fetch_country, codes)):
            if isinstance(res, Exception):
                failures.append((cc, str(res)))
            else:
                results.append(res)
    print(
        "Parsed %d countries, %d failed: %s"
        % (len(results), len(failures), failures[:10]),
        flush=True,
    )
    if not results:
        print("FATAL: no country chart parsed at all", file=sys.stderr)
        return 1

    # Freshness guard: keep only pages within FRESH_DAYS of the newest date.
    newest = max(r["chart_date"] for r in results)
    newest_dt = datetime.strptime(newest, "%Y-%m-%d").date()
    cutoff = newest_dt - timedelta(days=FRESH_DAYS)
    kept, stale = [], []
    for r in results:
        d = datetime.strptime(r["chart_date"], "%Y-%m-%d").date()
        (kept if d >= cutoff else stale).append(r)
    print(
        "Newest chart date %s; keeping %d countries, dropping %d stale: %s"
        % (newest, len(kept), len(stale), [s["cc"] for s in stale]),
        flush=True,
    )
    if not kept:
        print("FATAL: no country passed the freshness check", file=sys.stderr)
        return 1

    # Album art for the top 5 of each kept country (public oEmbed, no auth).
    jobs = [(r, t) for r in kept for t in r["top"]]
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_OEMBED) as pool:
        arts = list(pool.map(lambda jt: fetch_art(jt[1]["_tid"]), jobs))
    for (r, t), art in zip(jobs, arts):
        t["art"] = art
    n_art = sum(1 for _, t in jobs if t["art"])
    print("Album art fetched for %d of %d tracks." % (n_art, len(jobs)), flush=True)

    countries = {}
    for r in kept:
        for t in r["top"]:
            t.pop("_tid", None)
        countries[r["cc"]] = {
            "name": r["name"],
            "iso": r["cc"],
            "chart_date": r["chart_date"],
            "top": r["top"],
        }

    payload = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "chart_date": newest,
        "source": (
            "kworb.net Spotify daily charts (mirror of Spotify Charts "
            "daily Top 200); album art via Spotify public oEmbed"
        ),
        "countries_with_charts": len(countries),
        "countries": countries,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print(
        "Wrote %s: %d countries, chart date %s"
        % (out_path, len(countries), newest),
        flush=True,
    )
    for cc in ("US", "GB", "BR", "JP"):
        c = countries.get(cc)
        if c:
            print(
                "  #%s %s: %s - %s"
                % (cc, c["name"], c["top"][0]["artist"], c["top"][0]["title"]),
                flush=True,
            )
    return 0


def _safe_fetch_country(cc):
    try:
        return fetch_country(cc)
    except Exception as exc:  # noqa: BLE001 - collected and reported
        return exc


if __name__ == "__main__":
    sys.exit(main())