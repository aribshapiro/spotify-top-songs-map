#!/usr/bin/env python3
"""Write index.html (the map page) next to this script.

Why a generator: the workspace blocks writing a downloadable .html file
directly (the file preview cannot run its scripts/tiles), so the page source
lives here as a string and this script emits it — the same pattern as the
static plan generator (build_static_plan.py -> optimal-stops-plan.html).
Run once:  python3 build_index.py   — it writes index.html in this folder.
No artifact/Space is involved; index.html is plain repo source for GitHub
Pages.
"""

import os

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>#1 Song in Every Country — Spotify Charts</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; background: #f4f4f4; color: #191414; }
  header { background: #191414; color: #fff; padding: 18px 20px 14px; }
  header h1 { margin: 0 0 4px; font-size: 26px; letter-spacing: -0.5px; }
  header h1 .green { color: #1DB954; }
  header p { margin: 2px 0; color: #b3b3b3; font-size: 14px; }
  header p b { color: #fff; font-weight: 600; }
  #main { display: flex; gap: 0; align-items: stretch; }
  #mapWrap { flex: 1 1 auto; position: relative; min-width: 0; }
  #map { height: 68vh; min-height: 420px; background: #e8e8e8; }
  #panel { flex: 0 0 360px; background: #fff; border-left: 1px solid #ddd; padding: 18px; overflow-y: auto; max-height: 68vh; }
  #panel h2 { margin: 0 0 2px; font-size: 22px; }
  #panel .sub { color: #666; font-size: 13px; margin: 0 0 14px; }
  #panel .art { width: 100%; max-width: 300px; border-radius: 8px; display: block; margin: 0 auto 14px; box-shadow: 0 2px 10px rgba(0,0,0,.25); }
  #panel .track-title { font-size: 20px; font-weight: 700; line-height: 1.25; }
  #panel .track-artist { font-size: 16px; color: #333; margin: 2px 0 10px; }
  .badge { display: inline-block; font-size: 12px; font-weight: 700; padding: 2px 8px; border-radius: 20px; margin-left: 6px; vertical-align: middle; }
  .badge.up { background: #e3f5e9; color: #0d7a33; }
  .badge.down { background: #fde8e8; color: #b91c1c; }
  .badge.same { background: #eee; color: #555; }
  .badge.new { background: #e0e7ff; color: #3730a3; }
  .listen { display: inline-block; background: #1DB954; color: #fff !important; text-decoration: none; font-weight: 700; padding: 10px 18px; border-radius: 30px; margin: 6px 0 16px; }
  .listen:hover { background: #1ed760; }
  #panel h3 { margin: 14px 0 8px; font-size: 14px; text-transform: uppercase; letter-spacing: .5px; color: #666; }
  .top5 { list-style: none; margin: 0; padding: 0; }
  .top5 li { display: flex; align-items: center; gap: 10px; padding: 7px 0; border-top: 1px solid #eee; }
  .top5 .rk { font-weight: 800; width: 20px; text-align: center; color: #888; flex: 0 0 20px; }
  .top5 img { width: 44px; height: 44px; border-radius: 4px; flex: 0 0 44px; object-fit: cover; background: #eee; }
  .top5 .tt { min-width: 0; flex: 1; }
  .top5 .tt b { display: block; font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .top5 .tt span { font-size: 13px; color: #666; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; }
  .top5 .mv { font-size: 12px; font-weight: 700; flex: 0 0 auto; }
  .top5 .mv.up { color: #0d7a33; } .top5 .mv.down { color: #b91c1c; } .top5 .mv.same { color: #888; }
  .top5 a.ext { color: #1DB954; text-decoration: none; font-weight: 700; flex: 0 0 auto; }
  .legend { position: absolute; left: 12px; bottom: 24px; z-index: 500; background: rgba(255,255,255,.94); border: 1px solid #ddd; border-radius: 6px; padding: 8px 12px; font-size: 13px; line-height: 1.7; box-shadow: 0 1px 5px rgba(0,0,0,.2); }
  .legend .sw { display: inline-block; width: 14px; height: 14px; border-radius: 3px; margin-right: 6px; vertical-align: -2px; }
  #listWrap { max-width: 1100px; margin: 0 auto; padding: 20px; }
  #listWrap h2 { margin: 0 0 4px; }
  #listWrap p { color: #555; margin: 0 0 12px; font-size: 14px; }
  #search { width: 100%; padding: 10px 12px; font-size: 15px; border: 1px solid #ccc; border-radius: 8px; margin-bottom: 12px; }
  table { width: 100%; border-collapse: collapse; background: #fff; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid #eee; font-size: 14px; }
  th { background: #191414; color: #fff; position: sticky; top: 0; }
  tbody tr { cursor: pointer; }
  tbody tr:hover { background: #eafaf0; }
  td img { width: 36px; height: 36px; border-radius: 4px; vertical-align: middle; margin-right: 8px; object-fit: cover; }
  footer { max-width: 1100px; margin: 0 auto; padding: 0 20px 28px; color: #777; font-size: 13px; line-height: 1.6; }
  footer a { color: #1DB954; }
  .err { background: #fde8e8; color: #7f1d1d; padding: 14px 18px; margin: 12px 20px; border-radius: 8px; }
  @media (max-width: 860px) {
    #main { flex-direction: column; }
    #panel { flex: none; border-left: 0; border-top: 1px solid #ddd; max-height: none; }
    #map { height: 58vh; min-height: 340px; }
    header h1 { font-size: 21px; }
  }
</style>
</head>
<body>
<header>
  <h1><span class="green">#1</span> Song in Every Country</h1>
  <p id="subtitle">Loading chart data&hellip;</p>
  <p>Spotify Charts daily Top 200 &middot; click a country to hear what&rsquo;s #1 there</p>
</header>
<div id="main">
  <div id="mapWrap">
    <div id="map"></div>
    <div class="legend">
      <div><span class="sw" style="background:#1DB954"></span>Has a Spotify daily chart</div>
      <div><span class="sw" style="background:#dcdcdc"></span>No Spotify chart for this country</div>
    </div>
  </div>
  <aside id="panel">
    <h2>Pick a country</h2>
    <p class="sub">Click any green country on the map, or find it in the list below, to see its #1 song.</p>
    <p style="color:#555;font-size:14px;line-height:1.6">Spotify publishes a daily Top 200 chart for about 70 countries. This map shows the #1 song in each of them, refreshed every day. Grey countries have no Spotify chart &mdash; the map says so rather than guessing.</p>
  </aside>
</div>
<div id="listWrap">
  <h2>All countries</h2>
  <p id="listMeta"></p>
  <input id="search" type="search" placeholder="Search a country, song, or artist&hellip;" autocomplete="off">
  <table>
    <thead><tr><th>Country</th><th>#1 song</th><th>Artist</th><th>Move</th></tr></thead>
    <tbody id="listBody"></tbody>
  </table>
</div>
<footer id="footer"></footer>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
(function () {
  "use strict";
  var map = L.map("map", { worldCopyJump: true, minZoom: 2, maxZoom: 7 }).setView([22, 10], 2);
  L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
    attribution: "Esri, HERE, Garmin, FAO, NOAA, USGS",
    maxZoom: 16
  }).addTo(map);

  var chartData = null;   // charts.json contents
  var geoLayer = null;    // Leaflet GeoJSON layer
  var selected = null;    // currently selected Leaflet layer

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function moveBadge(mv) {
    if (mv == null || mv === "") return "";
    if (mv === "=") return '<span class="badge same">=</span>';
    if (mv.charAt(0) === "+") return '<span class="badge up">&#9650; ' + esc(mv.slice(1)) + '</span>';
    if (mv.charAt(0) === "-") return '<span class="badge down">&#9660; ' + esc(mv.slice(1)) + '</span>';
    return '<span class="badge new">' + esc(mv) + '</span>';
  }
  function moveText(mv) {
    if (mv == null || mv === "") return "&ndash;";
    if (mv === "=") return "=";
    if (mv.charAt(0) === "+") return "▲" + mv.slice(1);
    if (mv.charAt(0) === "-") return "▼" + mv.slice(1);
    return mv;
  }
  function moveClass(mv) {
    if (mv == null) return "same";
    if (mv === "=") return "same";
    if (mv.charAt(0) === "+") return "up";
    if (mv.charAt(0) === "-") return "down";
    return "same";
  }

  function styleFor(feature) {
    var iso = feature.properties.iso_a2;
    var has = iso && chartData && chartData.countries[iso];
    return {
      fillColor: has ? "#1DB954" : "#dcdcdc",
      fillOpacity: has ? 0.6 : 0.7,
      color: "#ffffff",
      weight: 1
    };
  }
  function highlight(e) {
    var layer = e.target;
    layer.setStyle({ weight: 2.5, fillOpacity: 0.85 });
    if (!L.Browser.ie && !L.Browser.opera && !L.Browser.edge) layer.bringToFront();
  }
  function resetHighlight(e) {
    if (geoLayer) geoLayer.resetStyle(e.target);
    if (selected === e.target) e.target.setStyle({ weight: 3, color: "#111111" });
  }

  function showCountry(iso, name) {
    var panel = document.getElementById("panel");
    var c = chartData && chartData.countries[iso];
    if (!c) {
      panel.innerHTML =
        "<h2>" + esc(name || iso) + "</h2>" +
        '<p class="sub">No Spotify chart for this country.</p>' +
        '<p style="color:#555;font-size:14px;line-height:1.6">Spotify does not publish a daily chart here, so there is no #1 song to show. Spotify publishes charts for about 70 countries &mdash; the green ones on the map.</p>';
      return;
    }
    var t1 = c.top[0];
    var rows = c.top.map(function (t) {
      return "<li><span class=\"rk\">" + t.rank + "</span>" +
        (t.art ? '<img src="' + esc(t.art) + '" alt="" loading="lazy">' : '<img alt="">') +
        '<span class="tt"><b>' + esc(t.title) + '</b><span>' + esc(t.artist) + '</span></span>' +
        '<span class="mv ' + moveClass(t.movement) + '">' + esc(moveText(t.movement)) + '</span>' +
        '<a class="ext" href="' + esc(t.spotify_url) + '" target="_blank" rel="noopener">&#8599;</a></li>';
    }).join("");
    panel.innerHTML =
      "<h2>" + esc(c.name) + "</h2>" +
      '<p class="sub">#1 song &middot; chart date ' + esc(c.chart_date) + '</p>' +
      (t1.art ? '<img class="art" src="' + esc(t1.art) + '" alt="Album art for ' + esc(t1.title) + '">' : "") +
      '<div class="track-title">' + esc(t1.title) + moveBadge(t1.movement) + '</div>' +
      '<div class="track-artist">' + esc(t1.artist) + '</div>' +
      '<a class="listen" href="' + esc(t1.spotify_url) + '" target="_blank" rel="noopener">&#9654; Listen on Spotify</a>' +
      "<h3>Top 5 in " + esc(c.name) + "</h3>" +
      '<ul class="top5">' + rows + "</ul>";
  }

  function onEach(feature, layer) {
    var iso = feature.properties.iso_a2;
    var name = feature.properties.name;
    var c = chartData && chartData.countries[iso];
    var tip = c
      ? "<b>" + esc(name) + "</b><br>#1: " + esc(c.top[0].artist) + " &ndash; " + esc(c.top[0].title)
      : "<b>" + esc(name) + "</b><br>No Spotify chart";
    layer.bindTooltip(tip, { sticky: true });
    layer.on({
      mouseover: highlight,
      mouseout: resetHighlight,
      click: function () {
        if (selected) geoLayer.resetStyle(selected);
        selected = layer;
        layer.setStyle({ weight: 3, color: "#111111" });
        showCountry(iso, name);
      }
    });
  }

  function buildList() {
    var body = document.getElementById("listBody");
    var rows = Object.keys(chartData.countries).sort(function (a, b) {
      return chartData.countries[a].name.localeCompare(chartData.countries[b].name);
    }).map(function (iso) {
      var c = chartData.countries[iso];
      var t1 = c.top[0];
      return '<tr data-iso="' + esc(iso) + '" data-search="' +
        esc((c.name + " " + t1.title + " " + t1.artist).toLowerCase()) + '">' +
        "<td><b>" + esc(c.name) + "</b></td>" +
        "<td>" + (t1.art ? '<img src="' + esc(t1.art) + '" alt="" loading="lazy">' : "") + esc(t1.title) + "</td>" +
        "<td>" + esc(t1.artist) + "</td>" +
        '<td class="mv ' + moveClass(t1.movement) + '">' + esc(moveText(t1.movement)) + "</td></tr>";
    }).join("");
    body.innerHTML = rows;
    body.querySelectorAll("tr").forEach(function (tr) {
      tr.addEventListener("click", function () {
        var iso = tr.getAttribute("data-iso");
        showCountry(iso, chartData.countries[iso].name);
        if (geoLayer) {
          var found = null;
          geoLayer.eachLayer(function (l) { if (l.feature.properties.iso_a2 === iso) found = l; });
          if (found) {
            if (selected) geoLayer.resetStyle(selected);
            selected = found;
            found.setStyle({ weight: 3, color: "#111111" });
            map.fitBounds(found.getBounds().pad(0.6));
          }
        }
        document.getElementById("panel").scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    });
    document.getElementById("search").addEventListener("input", function (e) {
      var q = e.target.value.trim().toLowerCase();
      body.querySelectorAll("tr").forEach(function (tr) {
        tr.style.display = !q || tr.getAttribute("data-search").indexOf(q) !== -1 ? "" : "none";
      });
    });
  }

  function fail(msg) {
    var div = document.createElement("div");
    div.className = "err";
    div.textContent = msg;
    document.querySelector("header").after(div);
    document.getElementById("subtitle").textContent = "Chart data could not be loaded.";
  }

  Promise.all([
    fetch("charts.json").then(function (r) { if (!r.ok) throw new Error("charts.json " + r.status); return r.json(); }),
    fetch("countries.geojson").then(function (r) { if (!r.ok) throw new Error("countries.geojson " + r.status); return r.json(); })
  ]).then(function (res) {
    chartData = res[0];
    var geo = res[1];
    document.getElementById("subtitle").innerHTML =
      "Chart date <b>" + esc(chartData.chart_date) + "</b> &middot; <b>" +
      esc(chartData.countries_with_charts) + "</b> countries with a Spotify daily chart &middot; refreshed daily";
    document.getElementById("listMeta").textContent =
      chartData.countries_with_charts + " countries have a Spotify daily Top 200 chart (chart date " +
      chartData.chart_date + "). Click a row to see its top 5.";
    document.getElementById("footer").innerHTML =
      "Data: <a href=\"https://kworb.net/spotify/\" target=\"_blank\" rel=\"noopener\">kworb.net</a> " +
      "(mirror of the Spotify Charts daily Top 200) &middot; album art via Spotify&rsquo;s public oEmbed endpoint &middot; " +
      "data file regenerated daily by GitHub Actions (last generated " + esc(chartData.generated) + ") &middot; " +
      "not affiliated with Spotify. Countries without a Spotify chart are shown in grey.";
    geoLayer = L.geoJSON(geo, { style: styleFor, onEachFeature: onEach }).addTo(map);
    buildList();
  }).catch(function (err) {
    fail("Could not load the chart data (" + err.message + "). Check back after the next daily refresh.");
  });
})();
</script>
</body>
</html>
"""


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(HTML)
    print("Wrote %s (%d bytes)" % (out, len(HTML.encode("utf-8"))))


if __name__ == "__main__":
    main()
