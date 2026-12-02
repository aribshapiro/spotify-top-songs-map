# #1 Song in Every Country — Spotify Charts

To view map, open using this link: https://aribshapiro.github.io/spotify-top-songs-map/

An interactive world map showing the #1 song in every country that has a
Spotify daily chart. Click a country to see its #1 song (album art, artist,
daily streams, "Listen on Spotify" link) and its top 5. Countries with no Spotify chart are
grey, and the map says so rather than guessing.

Live data, no server: the page is a static site. A scheduled GitHub Action
rebuilds `charts.json` once a day, and GitHub Pages serves the updated map.

## Files (all go in the repo root)

| File | What it is |
|---|---|
| `index.html` | The map page (Leaflet; reads `charts.json` + `countries.geojson` by relative path) |
| `charts.json` | The chart data — 72 countries, top 5 each, chart date 2026-11-29 (regenerated daily by the Action) |
| `countries.geojson` | World country polygons (Natural Earth 110m, trimmed to name + ISO code) |
| `fetch_charts.py` | Fetches the daily charts from kworb and rewrites `charts.json` (stdlib only, no keys) |
| `build_index.py` | Source for `index.html` — run it once to regenerate the page if you edit it |
| `.github/workflows/update-charts.yml` | The daily auto-refresh (12:00 UTC) |

## Setup (about 10 minutes)

1. Create a public repo on GitHub named **`spotify-top-songs-map`**.
2. Upload all of these files to the repo root, keeping the folder structure
   (`.github/workflows/update-charts.yml` must stay in that exact path).
3. Go to **Settings → Pages**. Under "Build and deployment", set Source to
   **Deploy from a branch**, Branch to **main**, folder to **/ (root)**. Save.
4. Wait a minute or two. The map is live at
   **https://aribshapiro.github.io/spotify-top-songs-map/**

No secrets needed — the map works out of the box.

## How the data works

[kworb.net](https://kworb.net/spotify/) mirrors the Spotify Charts daily
Top 200 per country as plain public HTML — no credentials needed.
`fetch_charts.py` scrapes it (72 countries). Album art comes from
Spotify's public oEmbed endpoint (no auth). Daily stream counts come
straight from kworb's chart tables (the Streams column, plus the
day-over-day change). Each track link on kworb carries the Spotify track
ID, so "Listen on Spotify" links need no API.

- **Coverage:** 72 countries in the current file. Spotify publishes charts
  for roughly 70 markets — not every country in the world. Dead charts are
  dropped automatically (Russia's page is frozen at 2022/04/07, Malta's at
  2019/12/25, Cyprus's at 2017/08/05, Andorra's page 404s).
- **Refresh:** charts update once a day on Spotify's side, so the Action
  runs once a day (12:00 UTC) and the map is as live as the data gets.
  You can also re-run it by hand from the repo's Actions tab
  ("Update Spotify charts" → Run workflow).
- **Hong Kong and Singapore** are drawn as small marker squares at their
  real locations — too small to appear as polygons at 110m map scale.
  (Two codes in the Natural Earth file were also fixed: France and Norway
  ship with ISO code "-99" there; they are corrected to FR and NO here.)

## Honest caveats

- **GitHub pauses scheduled workflows after 60 days of no repo activity.**
  If the map ever goes stale months from now, that is why — re-enable the
  schedule in the Actions tab (or push any small change to wake it up).
- kworb is a third-party mirror, not Spotify itself. If kworb ever changes
  its page layout, `fetch_charts.py` will fail loudly (exit non-zero, writes
  nothing) instead of publishing bad data — and the map keeps showing the
  last good `charts.json`.
- The map needs internet at view time: Leaflet from a CDN, map tiles from
  Esri, album art from Spotify's image CDN.

## Run the fetch locally (optional)

```sh
python fetch_charts.py   # kworb path — rewrites charts.json in place
```

Stdlib only — works on plain Python 3 on Windows, macOS, or Linux.
