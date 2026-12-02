# #1 Song in Every Country — Spotify Charts

An interactive world map showing the #1 song in every country that has a
Spotify daily chart. Click a country to see its #1 song (album art, artist,
"Listen on Spotify" link) and its top 5. Countries with no Spotify chart are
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
| `fetch_charts_api.py` | Fetches the daily charts from the official Spotify API and rewrites `charts.json` (stdlib only, needs a Spotify app — see below) |
| `top50_playlists.json` | The 71 verified "Top 50 - {country}" playlist IDs the API script reads |
| `build_index.py` | Source for `index.html` — run it once to regenerate the page if you edit it |
| `.github/workflows/update-charts.yml` | The daily auto-refresh (12:00 UTC) |

## Setup (about 10 minutes)

1. Create a public repo on GitHub named **`spotify-top-songs-map`**.
2. Upload all of these files to the repo root, keeping the folder structure
   (`.github/workflows/update-charts.yml` must stay in that exact path).
3. Go to **Settings → Pages**. Under "Build and deployment", set Source to
   **Deploy from a branch**, Branch to **main**, folder to **/ (root)**. Save.
4. Wait a minute or two. The map is live at
   **https://arishapiro.github.io/spotify-top-songs-map/**

The map works out of the box with no secrets — the Action falls back to
kworb (below) when no Spotify credentials are set. To also try the
official-API path, add two repo secrets (optional, see "How the data
works").

## How the data works

Two paths, tried in order by the daily Action:

1. **Official Spotify API (tried first, when secrets exist).**
   `fetch_charts_api.py` reads each country's **"Top 50 - {country}"**
   playlist — the daily chart, not the weekly "Top Songs" playlists — via
   the Spotify Web API (`/v1/playlists/{id}/items`), using the
   Client Credentials flow. The 71 playlist IDs in
   `top50_playlists.json` were each verified live (official title + the
   top 5 matching the kworb daily chart). Kazakhstan has no official
   Top 50 playlist, so the API path covers 71 countries; its last
   kworb chart is carried over for up to 7 days, then it drops off
   until a kworb run restores it.
2. **kworb.net (fallback).** [kworb.net](https://kworb.net/spotify/)
   mirrors the Spotify Charts daily Top 200 per country as plain public
   HTML — no credentials needed. `fetch_charts.py` scrapes it (72
   countries, including Kazakhstan). Album art comes from Spotify's
   public oEmbed endpoint (no auth). Each track link on kworb carries
   the Spotify track ID, so "Listen on Spotify" links need no API.

**Honest status: the API path is unproven for a new app.** Docs and
community reports say new Development Mode Spotify apps get 403/404 on
Spotify-owned playlists — but that has never been tested with a real new
app. The first run will tell. If the API step fails for any reason, the
workflow runs the kworb fetch instead and the map stays fresh, so
nothing breaks either way. The API script itself never writes a partial
file: any auth failure, 403/404, or playlist with fewer than 5 tracks
makes it exit non-zero with no write.

### Adding the Spotify secrets (optional)

1. Go to [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard),
   log in, and create an app (any name/description — the redirect URI
   field can be `http://localhost` since the Client Credentials flow
   never redirects). This is a free developer account; no payment.
2. In the app's settings, copy the **Client ID** and **Client Secret**.
3. In the GitHub repo, go to **Settings → Secrets and variables →
   Actions → New repository secret** and add two secrets:
   `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`.
4. The next daily run (or a manual "Run workflow" from the Actions tab)
   will try the API first. Check the run log: "Token OK" + "Fetched 71
   countries" means it worked; a failure there means the fallback ran
   instead — look at which step produced `charts.json`.

### Test the API script locally

```sh
set SPOTIFY_CLIENT_ID=your-client-id
set SPOTIFY_CLIENT_SECRET=your-client-secret
python fetch_charts_api.py   # rewrites charts.json in place
```

(On macOS/Linux use `export` instead of `set`.) With no variables set,
the script fails cleanly with an error message and writes nothing.
Never put the secret in a file or commit it — environment variables
only.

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
- The official-API path may never work: if a new Spotify app can't read
  Spotify-owned playlists (403/404), the workflow silently uses kworb
  every day and the map is identical — the only sign is in the Action
  run log.
- The map needs internet at view time: Leaflet from a CDN, map tiles from
  Esri, album art from Spotify's image CDN.

## Run the fetch locally (optional)

```sh
python fetch_charts.py   # kworb path — rewrites charts.json in place
```

Or the official-API path (needs the two env vars — see above):

```sh
python fetch_charts_api.py   # rewrites charts.json in place
```

Stdlib only — works on plain Python 3 on Windows, macOS, or Linux.
