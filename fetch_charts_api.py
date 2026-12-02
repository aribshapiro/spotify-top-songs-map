#!/usr/bin/env python3
"""Fetch Spotify daily Top 50 playlists per country and write charts.json.

Data source: the official Spotify Web API, reading each country's
"Top 50 - {country}" playlist (the daily chart — NOT the weekly
"Top Songs" playlists). Playlist order IS the rank (1-5).

Auth: Client Credentials flow. The client ID and secret come from the
environment (SPOTIFY_CLIENT_ID / SPOTIFY_CLIENT_SECRET) — or from a
local .env file next to the script (same two keys, one per line). Real
environment variables win over .env, so GitHub Actions (which sets them
from repo secrets) is unaffected. Nothing is hardcoded or logged. No
credentials -> clear error, exit non-zero, write NOTHING. NOTE: .env is
for your own computer only — NEVER upload it to the repo (see .gitignore);
the Action gets the values from repo secrets instead.

Output: charts.json next to this script, in the EXACT same shape as
fetch_charts.py (kworb) produces:
  {
    "generated": "<UTC ISO timestamp>",
    "chart_date": "YYYY-MM-DD",            # today (UTC) — the API chart date
    "source": "Spotify Web API ...",
    "countries_with_charts": <int>,
    "countries": {
      "US": {"name": "United States", "iso": "US", "chart_date": "2026-12-01",
             "top": [{"rank": 1, "title": "...", "artist": "...",
                      "art": "https://... (or null)",
                      "spotify_url": "https://open.spotify.com/track/...",
                      "movement": "="}, ... 5 per country]}
    }
  }
The API gives no movement data, so movement is always "=".

Playlist list: top50_playlists.json next to this script — 71 countries,
each ID verified live against the official "Top 50 - {country}" playlist
(title + track overlap vs the kworb daily chart). Kazakhstan (KZ) has no
official Top 50 playlist and is NOT in that file. KZ handling: if a
previous charts.json exists and its KZ entry is no more than 7 days old,
it is carried over unchanged (its own chart_date is kept, so staleness is
visible); otherwise KZ is simply absent from the output. The source string
says so when a carry-over happened.

Failure behavior (strict, by design): any auth failure, any playlist
returning a non-200 status (403/404/429), or any playlist with fewer than
5 tracks -> print a clear error, exit non-zero, write NOTHING. The script
never writes a partial or empty charts.json. The GitHub Action falls back
to the kworb script (fetch_charts.py) when this one fails, so the map
stays fresh either way.

STATUS: PROVEN BLOCKED for a new Spotify app (Dec 1, 2026 run): the
token request succeeds, but every playlist-items call returns HTTP 401
(Unauthorized) — a new Development Mode app cannot read Spotify-owned
playlists. The workflow falls back to kworb automatically, so the map
stays fresh; this script remains as the first attempt in case Spotify
ever lifts the restriction.

Stdlib only. Runs on plain Python 3 (Windows, macOS, Linux, GitHub
Actions runners).
"""

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

TOKEN_URL = "https://accounts.spotify.com/api/token"
ITEMS_URL = "https://api.spotify.com/v1/playlists/{pid}/items"
TOP_N = 5
MAX_WORKERS = 6
TIMEOUT = 25
CARRY_MAX_DAYS = 7

# Keep the response small: only the fields the map needs.
FIELDS = "items.track(name,artists,album.images,external_urls.spotify)"


def get_token(client_id, client_secret):
    """Client Credentials flow. Returns the access token or raises."""
    creds = base64.b64encode(
        ("%s:%s" % (client_id, client_secret)).encode("utf-8")
    ).decode("ascii")
    data = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode("ascii")
    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        headers={
            "Authorization": "Basic " + creds,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            "token request failed: HTTP %d (%s). Check that "
            "SPOTIFY_CLIENT_ID / SPOTIFY_CLIENT_SECRET are correct."
            % (exc.code, exc.reason)
        ) from exc
    except Exception as exc:  # noqa: BLE001 - network errors
        raise RuntimeError("token request failed: %s" % exc) from exc
    token = payload.get("access_token")
    if not token:
        raise RuntimeError("token response had no access_token: %r" % (payload,))
    return token


def fetch_playlist(pid, token, retries=1):
    """Return the playlist's top-5 track list, or raise."""
    params = urllib.parse.urlencode({"limit": TOP_N, "fields": FIELDS})
    url = ITEMS_URL.format(pid=pid) + "?" + params
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    last = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            last = RuntimeError("HTTP %d (%s)" % (exc.code, exc.reason))
            # One retry on rate-limit / server errors, then give up.
            if exc.code in (429, 500, 502, 503) and attempt < retries:
                time.sleep(3)
                continue
            raise last from exc
        except Exception as exc:  # noqa: BLE001 - network errors
            last = RuntimeError(str(exc))
            if attempt < retries:
                time.sleep(3)
                continue
            raise last from exc
    items = data.get("items") or []
    top = []
    for i, item in enumerate(items, 1):
        track = (item or {}).get("track") or {}
        name = track.get("name")
        artists = track.get("artists") or []
        if not name or not artists:
            continue  # unavailable / local track — not a chart entry
        images = (track.get("album") or {}).get("images") or []
        art = None
        if images:
            # Largest image (Spotify returns 640 / 300 / 64).
            art = max(images, key=lambda im: im.get("width") or 0).get("url")
        top.append(
            {
                "rank": i,
                "title": name,
                "artist": ", ".join(a.get("name") for a in artists if a.get("name")),
                "art": art,
                "spotify_url": (track.get("external_urls") or {}).get("spotify"),
                "movement": "=",
            }
        )
    if len(top) < TOP_N:
        raise RuntimeError(
            "only %d usable tracks (expected %d)" % (len(top), TOP_N)
        )
    return top


def _safe_fetch(job, token):
    cc, pid = job
    try:
        return cc, fetch_playlist(pid, token)
    except Exception as exc:  # noqa: BLE001 - collected and reported
        return cc, exc


def load_carryover(out_path, mapping, today):
    """Carry forward countries with no Top 50 playlist (KZ) from the
    previous charts.json, if their entry is at most CARRY_MAX_DAYS old.
    Returns {cc: country_entry} (possibly empty)."""
    carried = {}
    if not os.path.exists(out_path):
        return carried
    try:
        prev = json.load(open(out_path, encoding="utf-8"))
    except Exception:  # noqa: BLE001 - corrupt/missing file, no carry-over
        return carried
    for cc, entry in (prev.get("countries") or {}).items():
        if cc in mapping:
            continue  # has a Top 50 playlist; fetched fresh below
        try:
            entry_date = datetime.strptime(entry["chart_date"], "%Y-%m-%d").date()
        except Exception:  # noqa: BLE001 - bad date, don't carry
            continue
        if (today - entry_date).days <= CARRY_MAX_DAYS:
            carried[cc] = entry
    return carried


def build_payload(results, chart_date, carried):
    """Assemble the charts.json payload from per-country results.

    results: {cc: {"name": ..., "top": [...]}} for API-fetched countries.
    carried: {cc: country_entry} carried over from the previous file.
    Separated out so the output shape can be tested without credentials.
    """
    countries = {}
    for cc, r in results.items():
        countries[cc] = {
            "name": r["name"],
            "iso": cc,
            "chart_date": chart_date,
            "top": r["top"],
        }
    for cc, entry in carried.items():
        countries[cc] = entry
    source = "Spotify Web API — Top 50 playlists per country (daily chart)"
    if carried:
        names = ", ".join(sorted(v["name"] for v in carried.values()))
        source += (
            "; %s carried over from previous chart data (no Top 50 playlist)"
            % names
        )
    return {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "chart_date": chart_date,
        "source": source,
        "countries_with_charts": len(countries),
        "countries": countries,
    }


def load_dotenv():
    """Load a local .env file (next to this script) into os.environ.

    Returns True if a .env file was found next to the script, else False.
    Only fills in keys that are not already set — real environment
    variables (including GitHub Actions secrets) always win. Lines are
    KEY=VALUE; blank lines and # comments are ignored; surrounding
    quotes are stripped. UTF-8 with or without a BOM is accepted. A
    missing .env is fine — nothing happens.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(here, ".env")
    try:
        lines = open(env_path, encoding="utf-8-sig").read().splitlines()
    except (OSError, UnicodeDecodeError):
        return False
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export ") :].strip()
        if not key or key in os.environ:
            continue
        value = value.strip().strip('"').strip("'")
        os.environ[key] = value
    return True


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(here, "charts.json")
    map_path = os.path.join(here, "top50_playlists.json")

    dotenv_found = load_dotenv()
    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET")
    if not client_id or not client_secret:
        if dotenv_found:
            hint = (
                "A .env file was found next to the script, but it does not "
                "define both keys — check the names are exactly "
                "SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET."
            )
        else:
            hint = (
                "No .env file was found next to the script (%s). If you "
                "saved it in Notepad, check it is really named .env and "
                "not .env.txt." % os.path.join(here, ".env")
            )
        print(
            "FATAL: SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET must both be "
            "set in the environment or in a .env file next to the script. "
            "(In GitHub Actions these come from the repo secrets of the same "
            "names.) %s Nothing was written." % hint,
            file=sys.stderr,
        )
        return 1

    try:
        mapping = json.load(open(map_path, encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print("FATAL: could not load %s: %s" % (map_path, exc), file=sys.stderr)
        return 1
    if not mapping:
        print("FATAL: %s is empty" % map_path, file=sys.stderr)
        return 1

    print("Requesting Spotify access token ...", flush=True)
    try:
        token = get_token(client_id, client_secret)
    except Exception as exc:  # noqa: BLE001
        print("FATAL: %s" % exc, file=sys.stderr)
        return 1
    print("Token OK.", flush=True)

    today = date.today()
    chart_date = today.strftime("%Y-%m-%d")
    # Each job is (country code, playlist ID string). The mapping values
    # are {"playlist_id": ..., "name": ...} dicts — passing the whole
    # dict through as `pid` built a garbage URL (the dict's repr landed
    # in the path), so every fetch failed and the old loop hid all 71.
    jobs = sorted((cc, info["playlist_id"]) for cc, info in mapping.items())
    print("Fetching %d Top 50 playlists ..." % len(jobs), flush=True)
    results, failures = {}, []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        # _safe_fetch returns (cc, top_list) or (cc, exception) — unpack
        # the pair directly. The earlier zip() passed the whole pair
        # through as `res`, so a failure was never detected (isinstance
        # check on a tuple is always False) and the exception object
        # leaked into the payload, which then died in json.dump with
        # "Object of type RuntimeError is not JSON serializable".
        for cc, res in pool.map(lambda j: _safe_fetch(j, token), jobs):
            if isinstance(res, Exception):
                failures.append((cc, str(res)))
            else:
                results[cc] = {"name": mapping[cc]["name"], "top": res}
    print(
        "Fetched %d countries, %d failed: %s"
        % (len(results), len(failures), failures[:10]),
        flush=True,
    )
    if failures:
        print(
            "FATAL: %d playlist(s) failed (%s). Writing nothing so the "
            "workflow can fall back to the kworb fetch."
            % (len(failures), failures[:5]),
            file=sys.stderr,
        )
        return 1
    if not results:
        print("FATAL: no playlist fetched at all", file=sys.stderr)
        return 1

    carried = load_carryover(out_path, mapping, today)
    if carried:
        print(
            "Carrying over %s from previous charts.json "
            "(no Top 50 playlist; entry at most %d days old)."
            % (", ".join(sorted(carried)), CARRY_MAX_DAYS),
            flush=True,
        )

    payload = build_payload(results, chart_date, carried)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print(
        "Wrote %s: %d countries, chart date %s"
        % (out_path, len(payload["countries"]), chart_date),
        flush=True,
    )
    for cc in ("US", "GB", "BR", "JP"):
        c = payload["countries"].get(cc)
        if c:
            print(
                "  #%s %s: %s - %s"
                % (cc, c["name"], c["top"][0]["artist"], c["top"][0]["title"]),
                flush=True,
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())