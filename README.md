# #1 Song in Every Country — Spotify Charts

To view map, open using this link: https://aribshapiro.github.io/spotify-top-songs-map/

Every country with a Spotify daily chart, on one map. Each country is colored by its #1 song, so countries sharing a #1 share a color. Click one to see its top 5, with album art, daily streams, and a link to listen on Spotify.

I made this because I wanted to see what the whole world is listening to at a glance. It updates once a day, so it's always the latest chart.

## How it works

There's no server. The page is a static site, and a GitHub Action rebuilds the chart data once a day (noon UTC).

The data comes from kworb.net, which mirrors Spotify's daily Top 200 charts per country. No API keys, no logins. Unfortunately, Spotify does not allow API calls to its chart playlists. Album art comes from Spotify's public pages, and the stream counts come straight from kworb's chart tables.

One honest note: kworb is a third-party mirror, not Spotify itself. If it ever changes its page layout, the daily update fails loudly instead of publishing bad data, and the map just keeps showing the last good chart.

## Files

- `index.html` — the map page
- `charts.json` — the chart data (72 countries, top 5 each)
- `countries.geojson` — the country shapes
- `fetch_charts.py` — the script that pulls the daily charts from kworb
- `build_index.py` — the source for `index.html`
- `.github/workflows/update-charts.yml` — the daily auto-refresh

## A few things worth knowing

- Spotify isn't available in every country, so not every country on the map has a chart.
- GitHub pauses scheduled workflows after 60 days with no repo activity. I'll do my best to stay on top of it so that doesn't happen.