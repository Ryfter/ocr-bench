"""Self-contained offline HTML report."""

from __future__ import annotations

import json
from typing import Any, Dict


def embed_json(data: Dict[str, Any]) -> str:
    """JSON for a script tag. `<` is escaped so a value cannot close the tag."""
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_interactive_html(data: Dict[str, Any]) -> str:
    return _HEAD + embed_json(data) + _TAIL


_HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ocr-bench</title>
<style>
:root { color-scheme: light; }
body { margin: 0; background: #f4f0e6; color: #1c1915;
  font: 15px/1.45 system-ui, sans-serif; }
header, main { max-width: 1100px; margin: 0 auto; padding: 20px 16px; }
h1 { font-size: 1.5rem; margin: 0 0 4px; letter-spacing: -0.02em; }
h2 { font-size: 1.05rem; margin: 22px 0 8px; }
p.note { margin: 0; color: #5c564c; }
.row { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0; }
button { font: inherit; color: inherit; background: #fff; border: 1px solid #cfc6b8;
  border-radius: 999px; padding: 4px 10px; cursor: pointer; }
button.on { background: #9a3412; color: #fff; border-color: #9a3412; }
#scatter { width: 100%; height: auto; background: #fff; border: 1px solid #ddd4c6; }
table { width: 100%; border-collapse: collapse; background: #fff; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #eee6da; vertical-align: top; }
th button { border: 0; border-radius: 0; background: transparent; padding: 0; font-weight: 650; }
tr.sel { background: #f3e6d4; }
tr { cursor: pointer; }
.cards { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
section { background: #fff; border: 1px solid #ddd4c6; padding: 12px; }
dl { display: grid; grid-template-columns: 9rem 1fr; gap: 2px 8px; margin: 8px 0; }
dt { color: #5c564c; }
@media (max-width: 800px) { .cards { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
<h1>ocr-bench</h1>
<p class="note">Offline report. Nothing is loaded from the network. Speed ratio is warm seconds per page of the first target id divided by the second.</p>
</header>
<main>
<div id="filters" class="row"></div>
<div id="tabs" class="row"></div>
<svg id="scatter" viewBox="0 0 720 380" role="img"></svg>
<div id="legend" class="row"></div>
<table><thead id="thead"></thead><tbody id="tbody"></tbody></table>
<div class="cards">
<section id="drill"><h2>Engine</h2></section>
<section id="compare"><h2>Targets</h2></section>
</div>
</main>
<script type="application/json" id="report-data">"""

_TAIL = """</script>
<script>
(function () {
  var DATA = JSON.parse(document.getElementById("report-data").textContent);
  var COLORS = ["#9a3412", "#1e4d7b", "#3f6212", "#7c4a12"];
  var state = { target: "both", tab: "math", sortKey: "", sortDir: -1, selected: "" };
  var svg = document.getElementById("scatter");
  var NS = svg.namespaceURI;
  var W = 720, H = 380, L = 52, R = 16, T = 16, B = 40;

  function el(tag, parent, text) {
    var node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (parent) parent.appendChild(node);
    return node;
  }
  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }
  function svgEl(name) {
    return document.createElementNS(NS, name);
  }
  function isNum(v) {
    return typeof v === "number" && isFinite(v);
  }
  function num(v, digits) {
    return isNum(v) ? v.toFixed(digits) : "\\u2014";
  }
  function formatTotalWall(sec) {
    if (!isNum(sec) || sec < 0) return "\\u2014";
    var total = Math.round(sec);
    if (total >= 3600) {
      var hours = Math.floor(total / 3600);
      var minutes = Math.floor((total % 3600) / 60);
      return minutes ? hours + "h " + minutes + "m" : hours + "h";
    }
    if (total >= 60) {
      var mins = Math.floor(total / 60);
      var secs = total % 60;
      return mins + "m " + secs + "s";
    }
    return total + "s";
  }
  function colorFor(targetId) {
    var index = 0;
    (DATA.targets || []).forEach(function (t, i) {
      if (t.hardware_target === targetId) index = i;
    });
    return COLORS[index % COLORS.length];
  }
  function metric(row) {
    if (state.tab === "degraded") return row.degraded ? row.degraded.degradation_delta : null;
    if (state.tab === "refs") return row.refs ? row.refs.ref_score : null;
    var scores = row.specialty_scores || {};
    return scores[state.tab] == null ? null : scores[state.tab];
  }
  function metricLabel() {
    if (state.tab === "degraded") return "Degradation";
    if (state.tab === "refs") return "Ref score";
    return state.tab;
  }
  function metricText(value) {
    if (!isNum(value)) return num(value, 1);
    if (state.tab === "degraded") return (value * 100).toFixed(1) + " pts";
    if (state.tab === "refs") return (value * 100).toFixed(1) + "%";
    return num(value, 1);
  }
  function overallText(row) {
    if (row.not_run) return "not run";
    if (row.references_only) return "ref-only";
    return num(row.overall_score, 1);
  }
  function engineText(row) {
    var name = row.display || row.engine_id;
    if (row.not_run) return name + " (not run)";
    if (row.references_only) return name + " (ref-only)";
    return name;
  }
  function pct(v) {
    return isNum(v) ? (v * 100).toFixed(1) + "%" : num(v, 1);
  }
  function memText(row) {
    if (isNum(row.peak_vram_delta_mb)) return "+" + Math.round(row.peak_vram_delta_mb) + " MB";
    if (row.mem_kind === "unified-rss" && isNum(row.peak_mem_delta_mb)) {
      return "+" + Math.round(row.peak_mem_delta_mb) + " MB (RSS)";
    }
    return "\\u2014";
  }
  function shownRows() {
    return (DATA.rows || []).filter(function (row) {
      return state.target === "both" || row.hardware_target === state.target;
    });
  }
  function rowKey(row) {
    return row.engine_id + "\\n" + row.hardware_target;
  }
  function sortValue(row, key) {
    if (key === "target") return row.label || "";
    if (key === "engine") return row.display || "";
    if (key === "metric") return metric(row);
    if (key === "overall") return row.overall_score;
    if (key === "warm") return row.warm_s_per_page;
    if (key === "total_wall") return row.total_wall_sec;
    if (key === "fail") return row.fail_empty_rate;
    if (key === "mem") {
      if (isNum(row.peak_vram_delta_mb)) return row.peak_vram_delta_mb;
      if (row.mem_kind === "unified-rss" && isNum(row.peak_mem_delta_mb)) return row.peak_mem_delta_mb;
    }
    return null;
  }
  function drawFilters() {
    var host = document.getElementById("filters");
    clear(host);
    function add(value, label) {
      var button = el("button", host, label);
      button.type = "button";
      if (state.target === value) button.className = "on";
      button.addEventListener("click", function () { state.target = value; draw(); });
    }
    add("both", "Both");
    (DATA.targets || []).forEach(function (t) { add(t.hardware_target, t.label || t.hardware_target); });
  }
  function drawTabs() {
    var host = document.getElementById("tabs");
    clear(host);
    (DATA.specialties || []).forEach(function (name) {
      var button = el("button", host, name);
      button.type = "button";
      if (state.tab === name) button.className = "on";
      button.addEventListener("click", function () { state.tab = name; draw(); });
    });
  }
  function drawScatter(rows) {
    clear(svg);
    var points = rows.filter(function (row) {
      return isNum(row.overall_score) && isNum(row.warm_s_per_page) && row.warm_s_per_page > 0;
    });
    var caption = svgEl("text");
    caption.setAttribute("x", L);
    caption.setAttribute("y", 14);
    caption.textContent = "Warm s/page (log) vs overall score";
    svg.appendChild(caption);
    if (!points.length) {
      var empty = svgEl("text");
      empty.setAttribute("x", L);
      empty.setAttribute("y", 80);
      empty.textContent = "No warm timings to plot.";
      svg.appendChild(empty);
      return;
    }
    var logs = points.map(function (row) { return Math.log(row.warm_s_per_page) / Math.LN10; });
    var lo = Math.min.apply(null, logs);
    var hi = Math.max.apply(null, logs);
    if (lo === hi) { lo -= 0.5; hi += 0.5; }
    var pad = (hi - lo) * 0.08;
    lo -= pad; hi += pad;
    function xOf(warm) {
      var lx = Math.log(warm) / Math.LN10;
      return L + (lx - lo) / (hi - lo) * (W - L - R);
    }
    function yOf(score) {
      var s = Math.max(0, Math.min(100, score));
      return T + 20 + (1 - s / 100) * (H - T - B - 20);
    }
    var axis = svgEl("line");
    axis.setAttribute("x1", L); axis.setAttribute("y1", H - B);
    axis.setAttribute("x2", W - R); axis.setAttribute("y2", H - B);
    axis.setAttribute("stroke", "#1c1915");
    svg.appendChild(axis);
    var yaxis = svgEl("line");
    yaxis.setAttribute("x1", L); yaxis.setAttribute("y1", T + 20);
    yaxis.setAttribute("x2", L); yaxis.setAttribute("y2", H - B);
    yaxis.setAttribute("stroke", "#1c1915");
    svg.appendChild(yaxis);
    [0, 50, 100].forEach(function (tick) {
      var label = svgEl("text");
      label.setAttribute("x", 8);
      label.setAttribute("y", yOf(tick) + 4);
      label.textContent = String(tick);
      svg.appendChild(label);
    });
    points.forEach(function (row) {
      var circle = svgEl("circle");
      circle.setAttribute("cx", xOf(row.warm_s_per_page).toFixed(2));
      circle.setAttribute("cy", yOf(row.overall_score).toFixed(2));
      circle.setAttribute("r", "5");
      circle.setAttribute("fill", colorFor(row.hardware_target));
      var title = svgEl("title");
      title.textContent = (row.display || row.engine_id) + " (" + (row.label || row.hardware_target) + ")";
      circle.appendChild(title);
      circle.addEventListener("click", function () {
        state.selected = rowKey(row);
        draw();
      });
      svg.appendChild(circle);
    });
  }
  function drawLegend() {
    var host = document.getElementById("legend");
    clear(host);
    (DATA.targets || []).forEach(function (t) {
      var swatch = el("span", host, "\\u25cf " + (t.label || t.hardware_target));
      swatch.style.color = colorFor(t.hardware_target);
    });
  }
  function drawTable(rows) {
    var head = document.getElementById("thead");
    var body = document.getElementById("tbody");
    clear(head);
    clear(body);
    var columns = [
      ["target", "Target"],
      ["engine", "Engine"],
      ["metric", metricLabel()],
      ["overall", "Overall"],
      ["warm", "Warm s/p"],
      ["total_wall", "Total Wall"],
      ["fail", "Fail/Empty"],
      ["mem", "Mem"]
    ];
    var tr = el("tr", head);
    columns.forEach(function (col) {
      var th = el("th", tr);
      var button = el("button", th, col[1]);
      button.type = "button";
      button.addEventListener("click", function () {
        if (state.sortKey === col[0]) state.sortDir *= -1;
        else {
          state.sortKey = col[0];
          state.sortDir = (col[0] === "target" || col[0] === "engine") ? 1 : -1;
        }
        draw();
      });
    });
    var ordered = rows.slice();
    if (state.sortKey) {
      ordered.sort(function (a, b) {
        var av = sortValue(a, state.sortKey);
        var bv = sortValue(b, state.sortKey);
        var aMissing = av === null || av === undefined || av === "";
        var bMissing = bv === null || bv === undefined || bv === "";
        if (aMissing && bMissing) return 0;
        if (aMissing) return 1;
        if (bMissing) return -1;
        if (typeof av === "string" || typeof bv === "string") {
          return String(av).localeCompare(String(bv)) * state.sortDir;
        }
        return (av - bv) * state.sortDir;
      });
    }
    ordered.forEach(function (row) {
      var key = rowKey(row);
      var line = el("tr", body);
      if (state.selected === key) line.className = "sel";
      el("td", line, row.label || row.hardware_target);
      el("td", line, engineText(row));
      el("td", line, metricText(metric(row)));
      el("td", line, overallText(row));
      el("td", line, num(row.warm_s_per_page, 2));
      el("td", line, formatTotalWall(row.total_wall_sec));
      el("td", line, isNum(row.fail_empty_rate) ? (row.fail_empty_rate * 100).toFixed(1) + "%" : "\\u2014");
      el("td", line, memText(row));
      line.addEventListener("click", function () { state.selected = key; draw(); });
    });
  }
  function drawDrill(rows) {
    var host = document.getElementById("drill");
    clear(host);
    el("h2", host, "Engine");
    var row = null;
    rows.forEach(function (candidate) {
      if (rowKey(candidate) === state.selected) row = candidate;
    });
    if (!row && rows.length) row = rows[0];
    if (!row) {
      el("p", host, "No engines in this filter.");
      return;
    }
    state.selected = rowKey(row);
    el("p", host, engineText(row) + " on " + (row.label || row.hardware_target));
    var dl = el("dl", host);
    function pair(name, value) {
      el("dt", dl, name);
      el("dd", dl, value);
    }
    pair("Overall", overallText(row));
    pair("Warm s/p", num(row.warm_s_per_page, 2));
    pair("Total Wall", formatTotalWall(row.total_wall_sec));
    pair("Mem", memText(row));
    pair("Check scope", row.check_scope || "\\u2014");
    var comps = row.components || {};
    Object.keys(comps).sort().forEach(function (name) { pair(name, pct(comps[name])); });
    if (row.notes) el("p", host, row.notes);
    var comp = null;
    (DATA.comparisons || []).forEach(function (item) {
      if (item.engine_id === row.engine_id) comp = item;
    });
    if (comp) {
      el("h2", host, "Side by side");
      (comp.targets || []).forEach(function (t) {
        el("p", host, (t.label || t.hardware_target) + ": score " + num(t.overall_score, 1)
          + ", warm " + num(t.warm_s_per_page, 2) + " s/p, wall " + formatTotalWall(t.total_wall_sec));
      });
      var ratio = comp.speed_ratio == null ? "\\u2014" : num(comp.speed_ratio, 4);
      el("p", host, "Speed ratio " + ratio + (comp.speed_ratio_of ? " (" + comp.speed_ratio_of + ")" : ""));
    }
    el("h2", host, "Documents");
    var docs = (row.docs || []).filter(function (doc) {
      if (state.tab === "degraded") return !!doc.is_synthetic;
      if (doc.is_synthetic) return false;
      if (state.tab === "refs") return doc.specialty === "science" && isNum(doc.ref_score);
      return doc.specialty === state.tab;
    });
    if (!docs.length) {
      el("p", host, "No documents in this tab.");
      return;
    }
    var table = el("table", host);
    var body = el("tbody", table);
    docs.forEach(function (doc) {
      var line = el("tr", body);
      var slug = doc.slug || "";
      if (doc.failed_or_empty) slug += " (fail/empty)";
      else if (doc.is_synthetic && doc.synthetic_dpi) slug += " (" + doc.synthetic_dpi + " dpi)";
      el("td", line, slug);
      el("td", line, doc.specialty || "");
      el("td", line, pct(doc.text_sim));
      el("td", line, pct(doc.check_pass_rate));
      el("td", line, pct(doc.math_score));
      el("td", line, pct(doc.ref_score));
    });
  }
  function drawCompare() {
    var host = document.getElementById("compare");
    clear(host);
    el("h2", host, "Targets");
    var items = DATA.comparisons || [];
    if (!items.length) {
      el("p", host, "Register two hardware targets to compare speed.");
      return;
    }
    var table = el("table", host);
    var head = el("thead", table);
    var hr = el("tr", head);
    el("th", hr, "Engine");
    (DATA.targets || []).forEach(function (t) { el("th", hr, t.label || t.hardware_target); });
    var ratioName = items[0].speed_ratio_of ? "Speed ratio (" + items[0].speed_ratio_of + ")" : "Speed ratio";
    el("th", hr, ratioName);
    var body = el("tbody", table);
    items.forEach(function (item) {
      var line = el("tr", body);
      el("td", line, item.display || item.engine_id);
      var byId = {};
      (item.targets || []).forEach(function (t) { byId[t.hardware_target] = t; });
      (DATA.targets || []).forEach(function (t) {
        var cell = byId[t.hardware_target];
        var text = cell ? num(cell.overall_score, 1) + " / " + num(cell.warm_s_per_page, 2) + " s / "
          + formatTotalWall(cell.total_wall_sec) : "\\u2014";
        el("td", line, text);
      });
      el("td", line, item.speed_ratio == null ? "\\u2014" : num(item.speed_ratio, 4));
    });
  }
  function draw() {
    var rows = shownRows();
    var stillVisible = false;
    rows.forEach(function (row) {
      if (rowKey(row) === state.selected) stillVisible = true;
    });
    if (!stillVisible) {
      state.selected = rows.length ? rowKey(rows[0]) : "";
    }
    drawFilters();
    drawTabs();
    drawLegend();
    drawScatter(rows);
    drawTable(rows);
    drawDrill(rows);
    drawCompare();
  }
  draw();
})();
</script>
"""
