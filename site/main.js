/* =====================================================================================
   main.js  -  "Whose smoke is it?"  (CS7DS4 Assignment 3, Sankalp Jain)

   Three linked views of one dataset (D3 v7):
     A  Map        - fires of the selected day (canvas), daily wind arrows, Delhi     -> T1, T4
     B  Calendar   - rows = seasons, columns = days: fire-power bars above
                     Delhi PM2.5 cells                                                -> T2, T3
     C  Lag views  - scatter of fire power on day t vs PM2.5 on day t+n, and a
                     correlogram of r for every delay n = 0..5                        -> T3
   One shared `state` object holds the selection. Every interaction calls setState(),
   which redraws only the views that depend on what changed (section 9).

   Sections: 0 constants/state · 1 data loading · 2 page scaling · 3 helpers & statistics ·
             4 header · 5 view A · 6 view B · 7 view C · 8 read-out · 9 controls · 10 dispatcher
   ===================================================================================== */

// ---------------------------------------------------------------- 0. constants & state
const PAGE_W = 1400, PAGE_H = 990;            // fixed page size (A4 landscape ratio)
const YEARS = [2022, 2023, 2024, 2025, 2026];
const NDAYS = 77;                             // 15 Sep .. 30 Nov inclusive
const LAGS = [0, 1, 2, 3, 4, 5];

// Okabe-Ito colour-blind-safe hues for the five seasons (orange is left out because
// orange means "smoke heading for Delhi" everywhere else on the page).
const YEAR_COL = { 2022: "#0072B2", 2023: "#56B4E9", 2024: "#009E73", 2025: "#CC79A7", 2026: "#1d1d1f" };

// CPCB 24-h PM2.5 categories (ug/m3) on a sequential ColorBrewer BuPu ramp: lightness
// falls steadily with the category, so the order survives colour-blindness and greyscale.
const PM_BREAKS = [30, 60, 90, 120, 250];
const PM_NAMES = ["Good", "Satisfactory", "Moderate", "Poor", "Very poor", "Severe"];
const PM_COLS = ["#edf8fb", "#bfd3e6", "#9ebcda", "#8c96c6", "#8856a7", "#810f7c"];
const pmColour = d3.scaleThreshold().domain(PM_BREAKS).range(PM_COLS);
const pmName = d3.scaleThreshold().domain(PM_BREAKS).range(PM_NAMES);

// Fire colours. On the map: upwind weight w (0..1) runs from grey (smoke not heading
// for Delhi) to orange (straight at it). In the bars: India dark orange, Pakistan light.
const FIRE = "#c2410c", FIRE_PK = "#f2a25c", AWAY = "#d4d0c8";
const fireColour = d3.scaleLinear().domain([0, 1]).range(["#b3b0aa", FIRE]).interpolate(d3.interpolateLab);

// The fire series the lag views can use (all on log(1 + x) scales, see section 3)
const SERIES = {
  upw:  { field: "upw",  label: "India: fire power × wind to Delhi",    colour: FIRE,      unit: "MW" },
  upwp: { field: "upwp", label: "Pakistan: fire power × wind to Delhi", colour: FIRE_PK,   unit: "MW" },
  nf:   { field: "nf",   label: "India: fire count only",                colour: "#8b8882", unit: "fires" },
};

const state = {
  year: 2024,             // season shown on the map / read-out
  day: 63,                // selected fire day t (0 = 15 Sep); 63 = 17 Nov, the eve of the
                          // worst day in five seasons (18 Nov 2024): a good first view
  lag: 1,                 // n in "fires on t vs PM2.5 on t+n"
  series: "upw",          // fire series on the scatter's x axis
  measure: "anom",        // "anom" = % above usual (detrended), "pm" = level
  years: new Set(YEARS),  // seasons included in C
  brushed: new Set(),     // keys "year-day" picked by brushing the scatter
  hover: null,            // {year, day} under the mouse, or null
  playing: false,
};
let D = {};               // all loaded data lives here (section 1)

// ---------------------------------------------------------------- 1. data loading
Promise.all([
  d3.json("data/meta.json"), d3.json("data/daily.json"), d3.json("data/wind.json"),
  d3.json("data/geo.json"), ...YEARS.map(y => d3.json(`data/fires_${y}.json`)),
]).then(([meta, daily, wind, geo, ...fires]) => {
  D.meta = meta; D.geo = geo; D.wind = wind;
  // daily[year] = array of day records: season days 0..76, then 5 extra days for the lags
  D.daily = Object.fromEntries(YEARS.map(y => [y, daily[y]]));
  // fires: column arrays -> per-day buckets of row indices, so drawing a day is
  // O(fires that day) instead of O(fires in the season)
  D.fires = {};
  YEARS.forEach((y, k) => {
    const f = fires[k], byDay = Array.from({ length: NDAYS }, () => []);
    f.day.forEach((d, i) => { if (d >= 0 && d < NDAYS) byDay[d].push(i); });
    D.fires[y] = { ...f, byDay };
  });
  init();
});

// ---------------------------------------------------------------- 2. page scaling
// Scale the fixed page to the window (no scrolling at any size). The canvas is redrawn
// at (device pixel ratio x page scale) so fire dots stay sharp when the page is enlarged.
let pageScale = 1;
function fitPage() {
  const app = document.getElementById("app");
  pageScale = Math.min(innerWidth / PAGE_W, innerHeight / PAGE_H);
  app.style.transform = `scale(${pageScale})`;
  app.style.left = `${(innerWidth - PAGE_W * pageScale) / 2}px`;
  app.style.top = `${(innerHeight - PAGE_H * pageScale) / 2}px`;
}

// ---------------------------------------------------------------- 3. helpers & statistics
const fmtDate = d3.utcFormat("%a %-d %b %Y");
const fmtShort = d3.utcFormat("%-d %b");
const parse = d3.utcParse("%Y-%m-%d");
const fmtInt = d3.format(",.0f");
const fmtK = v => v >= 9950 ? `${Math.round(v / 1000)}k` : v >= 1000 ? `${(v / 1000).toFixed(1)}k` : fmtInt(v);
const fmtPct = r => `${r >= 1 ? "+" : "−"}${Math.abs(Math.round((r - 1) * 100))}%`;
const rec = (y, i) => D.daily[y][i];                         // a day record or undefined
const key = (y, i) => `${y}-${i}`;
const COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW",
                 "W", "WNW", "NW", "NNW"];
// (u, v) wind components -> speed and the compass point the wind blows FROM
function windText(u, v) {
  if (u == null || v == null) return "–";
  const from = (Math.atan2(-u, -v) * 180 / Math.PI + 360) % 360;
  return `${Math.hypot(u, v).toFixed(1)} m/s from ${COMPASS[Math.round(from / 22.5) % 16]}`;
}

// Both fire power and PM2.5 are strongly right-skewed, so everything in view C is on log
// scales: x' = log(1 + fire series), y' = log(PM2.5 / usual level) or log(PM2.5).
// r is the Pearson correlation of exactly these plotted values (same as 02_preprocess.py).
const xValue = (r, s) => r && r[SERIES[s].field] != null ? Math.log1p(r[SERIES[s].field]) : null;
const yValue = (r, m) => !r ? null : m === "anom" ? (r.ratio != null ? Math.log(r.ratio) : null)
                                                  : (r.pm != null ? Math.log(r.pm) : null);

// All (x on day t, y on day t + lag) pairs for the chosen seasons. O(seasons x 77).
function pairs(series, lag, measure, years = state.years) {
  const out = [];
  for (const y of years) for (let t = 0; t < NDAYS; t++) {
    const x = xValue(rec(y, t), series), v = yValue(rec(y, t + lag), measure);
    if (x == null || v == null || !isFinite(v)) continue;
    out.push({ year: y, day: t, x, y: v });
  }
  return out;
}
// Lag-1 autocorrelation of a daily series inside each season, averaged over seasons:
// neighbouring days are not independent, which makes a naive interval too narrow.
function lag1(years, getter) {
  const rs = [];
  for (const y of years) {
    const a = [], b = [];
    for (let t = 0; t < NDAYS - 1; t++) {
      const u = getter(rec(y, t)), v = getter(rec(y, t + 1));
      if (u != null && v != null && isFinite(u) && isFinite(v)) { a.push(u); b.push(v); }
    }
    if (a.length > 8) rs.push(pearson(a, b).r);
  }
  return rs.length ? d3.mean(rs) : 0;
}
// Pearson r, slope/intercept, and a 95% interval from Fisher's z. With lag-1
// autocorrelations rx, ry it uses the effective sample size
// n_eff = n (1 - rx ry) / (1 + rx ry)  (Bretherton et al. 1999). O(n).
function pearson(xs, ys, rx = 0, ry = 0) {
  const n = xs.length;
  if (n < 8) return null;
  const mx = d3.mean(xs), my = d3.mean(ys);
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) {
    const a = xs[i] - mx, b = ys[i] - my;
    sxy += a * b; sxx += a * a; syy += b * b;
  }
  const r = sxy / Math.sqrt(sxx * syy);
  const k = Math.max(-0.95, Math.min(0.95, rx * ry));
  const neff = Math.max(4, n * (1 - k) / (1 + k));
  const z = Math.atanh(Math.max(-0.999, Math.min(0.999, r))), se = 1 / Math.sqrt(Math.max(1, neff - 3));
  return { r, n, neff, lo: Math.tanh(z - 1.96 * se), hi: Math.tanh(z + 1.96 * se),
           slope: sxy / sxx, mx, my };
}
// r (with interval) for one series, one lag, the current measure and seasons
function corrFor(series, lag, measure = state.measure, years = state.years) {
  const P = pairs(series, lag, measure, years);
  const rx = lag1(years, r => xValue(r, series)), ry = lag1(years, r => yValue(r, measure));
  return pearson(P.map(p => p.x), P.map(p => p.y), rx, ry);
}

// ---------------------------------------------------------------- 4. header (data-driven lede)
// Every number in the lede is computed here from the data, so it can never disagree with it.
function writeLede() {
  const S = y => D.daily[y].slice(0, NDAYS);
  const sum = (y, f) => d3.sum(S(y), d => d[f] || 0);
  const mean = y => d3.mean(S(y), d => d.pm);
  const complete = YEARS.filter(y => S(y).every(d => d.nf != null));       // fire data for all days
  const last = complete[complete.length - 1], first = YEARS[0];
  const fall = 1 - sum(last, "nf") / sum(first, "nf");
  const m0 = mean(first), m1 = mean(last);
  const pmVerb = m1 >= m0 * 0.95 ? "did not fall" : `fell only ${Math.round(100 * (1 - m1 / m0))}%`;
  const pkYears = YEARS.filter(y => sum(y, "upwp") > sum(y, "upw"));
  const all = new Set(YEARS);
  const best = d3.greatest(LAGS.map(l => ({ l, c: corrFor("upw", l, "anom", all) })), d => d.c ? d.c.r : -1);
  // fair comparison: each series at its own best delay
  const cnt = d3.greatest(LAGS.map(l => corrFor("nf", l, "anom", all)), c => c ? c.r : -1);
  const yrs = pkYears.length > 1 ? pkYears.slice(0, -1).join(", ") + " and " + pkYears.slice(-1) : pkYears.join("");
  d3.select("#lede").html(
    `Fire detections in India's Punjab, Haryana and NCR fell <b>${Math.round(100 * fall)}%</b> from ${first} to ${last}, ` +
    `yet Delhi's average PM2.5 ${pmVerb} (${fmtInt(m0)} µg/m³ in ${first}, ${fmtInt(m1)} in ${last})` +
    (pkYears.length ? `; in ${yrs} more of the fire smoke blowing towards Delhi came from <b>Pakistan's Punjab</b>. ` : ". ") +
    `Day to day the link is weak: <i>r</i> = ${cnt.r.toFixed(2)} at best for fire counts, <b>${best.c.r.toFixed(2)}</b> once fires are ` +
    `weighted by wind towards Delhi, ${best.l === 0 ? "on the same day" : best.l === 1 ? "one day later" : best.l + " days later"}.`);
  return best.l;
}

// ---------------------------------------------------------------- 5. view A: map
const A = {};
function initMap() {
  const W = 560, H = 580;
  // Mercator fitted to the study box (both Punjabs, Haryana, Delhi NCR); at this scale
  // the distortion is negligible. Fitting two corner points avoids ring-winding issues.
  const box = { type: "MultiPoint", coordinates: [[71.8, 26.62], [78.62, 32.66]] };
  A.proj = d3.geoMercator().fitExtent([[0, 0], [W, H]], box);
  A.path = d3.geoPath(A.proj);
  A.W = W; A.H = H;
  const lonlat = (F, i) => A.proj([D.meta.fire_origin_xy[0] + F.x[i] / 1000, D.meta.fire_origin_xy[1] + F.y[i] / 1000]);
  A.lonlat = lonlat;

  const base = d3.select("#map-base").attr("width", W).attr("height", H);
  base.append("rect").attr("width", W).attr("height", H).attr("fill", "#f3f1ec");
  const feats = D.geo.features;
  // Fire-source regions (study-region states, Pakistan's Punjab) white = figure; the rest = ground
  const isSource = p => p.region || p.pkpunjab;
  base.append("g").selectAll("path").data(feats.filter(f => f.properties.kind === "state"))
    .join("path").attr("d", A.path)
    .attr("fill", d => isSource(d.properties) ? "#ffffff" : "#f3f1ec")
    .attr("stroke", "#a19d95").attr("stroke-width", 0.9);
  base.append("g").selectAll("path").data(feats.filter(f => f.properties.kind === "district"))
    .join("path").attr("d", A.path).attr("fill", "none")
    .attr("stroke", "#e1ddd5").attr("stroke-width", 0.5);

  // Canvas for the fires (up to ~3,000 marks a day plus the season so far: SVG would lag)
  A.canvas = document.getElementById("map-fires");
  A.ctx = A.canvas.getContext("2d");
  sizeCanvas();

  // Top SVG: wind arrows, labels, Delhi marker, legend, day label
  const top = d3.select("#map-top").attr("width", W).attr("height", H);
  top.append("defs").append("marker").attr("id", "arrowhead").attr("viewBox", "0 0 10 10")
    .attr("refX", 8).attr("refY", 5).attr("markerWidth", 5).attr("markerHeight", 5)
    .attr("orient", "auto").append("path").attr("d", "M0,0L10,5L0,10z").attr("fill", "var(--wind)");
  A.arrows = top.append("g");
  const labels = [["PUNJAB", 75.35, 30.95], ["(INDIA)", 75.35, 30.8], ["HARYANA", 76.3, 29.2],
    ["PUNJAB", 72.75, 30.15], ["(PAKISTAN)", 72.75, 30.0], ["RAJASTHAN", 74.4, 27.45],
    ["UTTAR PRADESH", 78.0, 27.15]];
  top.append("g").selectAll("text").data(labels).join("text")
    .attr("x", d => A.proj([d[1], d[2]])[0]).attr("y", d => A.proj([d[1], d[2]])[1])
    .attr("text-anchor", "middle").attr("font-size", 12).attr("letter-spacing", 1.2)
    .attr("font-weight", 600).attr("fill", "#7f7a71")
    .attr("paint-order", "stroke").attr("stroke", "#fff").attr("stroke-width", 3).text(d => d[0]);
  const [dx, dy] = A.proj([D.meta.delhi[1], D.meta.delhi[0]]);
  const delhi = top.append("g").attr("transform", `translate(${dx},${dy})`);
  delhi.append("circle").attr("r", 7).attr("fill", "none").attr("stroke", "#1d1d1f").attr("stroke-width", 2);
  delhi.append("circle").attr("r", 2.2).attr("fill", "#1d1d1f");
  delhi.append("text").attr("x", 10).attr("y", 5).attr("font-size", 15).attr("font-weight", 700)
    .attr("paint-order", "stroke").attr("stroke", "#fff").attr("stroke-width", 3).text("Delhi");
  // day label sits over the fire-free Thar desert, bottom left
  A.dayLabel = top.append("text").attr("x", 12).attr("y", H - 34).attr("font-size", 18)
    .attr("font-weight", 650).attr("paint-order", "stroke").attr("stroke", "#f3f1ec").attr("stroke-width", 4);
  A.dayStats = top.append("text").attr("x", 12).attr("y", H - 14).attr("font-size", 13)
    .attr("fill", "var(--ink2)").attr("paint-order", "stroke").attr("stroke", "#f3f1ec").attr("stroke-width", 4);
  drawMapLegend(top);
}

// FRP (MW) -> radius. Dot AREA proportional to fire power (sqrt scale), clamped at 100 MW.
const frpR = d3.scaleSqrt().domain([0, 100]).range([0.6, 6]).clamp(true);

function sizeCanvas() {
  const pr = (window.devicePixelRatio || 1) * Math.max(1, pageScale);
  A.canvas.width = A.W * pr; A.canvas.height = A.H * pr;
  A.canvas.style.width = A.W + "px"; A.canvas.style.height = A.H + "px";
  A.ctx.setTransform(pr, 0, 0, pr, 0, 0);
}

function drawMapLegend(g) {
  // Legend sits over the Himalayan foothills (no crop fires), top right
  const L = g.append("g").attr("transform", `translate(${A.W - 158},10)`);
  L.append("rect").attr("x", -8).attr("y", -4).attr("width", 160).attr("height", 136)
    .attr("fill", "#fff").attr("fill-opacity", 0.92).attr("stroke", "#d9d6cf");
  L.append("text").attr("y", 10).attr("font-size", 12).attr("font-weight", 600).text("Fire power (FRP, MW)");
  [5, 25, 100].forEach((v, i) => {
    L.append("circle").attr("cx", 10 + i * 44).attr("cy", 26).attr("r", frpR(v)).attr("fill", "#8b8882");
    L.append("text").attr("x", 10 + i * 44).attr("y", 46).attr("text-anchor", "middle")
      .attr("font-size", 12).text(v === 100 ? "≥100" : v);
  });
  L.append("text").attr("y", 66).attr("font-size", 12).attr("font-weight", 600).text("Smoke heading for Delhi?");
  const grad = L.append("defs").append("linearGradient").attr("id", "wgrad");
  d3.range(0, 1.01, 0.25).forEach(t => grad.append("stop").attr("offset", t).attr("stop-color", fireColour(t)));
  L.append("rect").attr("y", 72).attr("width", 144).attr("height", 9).attr("fill", "url(#wgrad)");
  L.append("text").attr("y", 94).attr("font-size", 12).text("away");
  L.append("text").attr("x", 144).attr("y", 94).attr("text-anchor", "end").attr("font-size", 12).text("straight at it");
  L.append("line").attr("x1", 0).attr("x2", 3 * 9).attr("y1", 112).attr("y2", 112)
    .attr("stroke", "var(--wind)").attr("stroke-width", 1.8).attr("marker-end", "url(#arrowhead)");
  L.append("text").attr("x", 34).attr("y", 116).attr("font-size", 12).text("wind 3 m/s (10 m)");
}

function updateMap() {
  const y = state.year, t = state.day, F = D.fires[y], ctx = A.ctx;
  ctx.clearRect(0, 0, A.W, A.H);
  // 1) the season so far (days before t), as faint dust: where burning has spread (T1)
  ctx.fillStyle = "rgba(120,115,105,0.10)";
  for (let d = 0; d < t; d++) for (const i of F.byDay[d]) {
    if (!F.o[i]) continue;
    const [px, py] = A.lonlat(F, i);
    ctx.fillRect(px - 0.6, py - 0.6, 1.2, 1.2);
  }
  // 2) today's fires outside both source regions: hollow, never counted
  ctx.strokeStyle = "rgba(110,105,95,0.5)"; ctx.lineWidth = 0.7;
  for (const i of F.byDay[t]) {
    if (F.o[i]) continue;
    const [px, py] = A.lonlat(F, i);
    ctx.beginPath(); ctx.arc(px, py, frpR(F.frp[i]), 0, 2 * Math.PI); ctx.stroke();
  }
  // 3) today's fires in India's study region and Pakistan's Punjab, coloured by the upwind
  //    weight; drawn smallest-w first so the Delhi-bound fires end up on top
  const today = F.byDay[t].filter(i => F.o[i]).sort((a, b) => F.w[a] - F.w[b]);
  ctx.globalAlpha = 0.8;
  for (const i of today) {
    const [px, py] = A.lonlat(F, i);
    ctx.fillStyle = fireColour(F.w[i] / 100);
    ctx.beginPath(); ctx.arc(px, py, frpR(F.frp[i]), 0, 2 * Math.PI); ctx.fill();
  }
  ctx.globalAlpha = 1;

  // wind arrows: the direction the air moves TO, length proportional to speed (9 px per m/s)
  const W = D.wind[y][t] || [];
  const arr = D.meta.grid.map((g, k) => ({ g, uv: W[k] })).filter(d => d.uv && d.uv[0] != null);
  A.arrows.selectAll("line").data(arr).join("line")
    .attr("x1", d => A.proj(d.g)[0]).attr("y1", d => A.proj(d.g)[1])
    .attr("x2", d => A.proj(d.g)[0] + d.uv[0] * 9).attr("y2", d => A.proj(d.g)[1] - d.uv[1] * 9)
    .attr("stroke", "var(--wind)").attr("stroke-width", 1.8).attr("marker-end", "url(#arrowhead)");

  const r = rec(y, t);
  A.dayLabel.text(fmtDate(parse(r.d)));
  A.dayStats.text(r.nf == null ? "no fire data for this day yet" :
    `India ${fmtInt(r.nf)} fires, ${r.frp ? Math.round(100 * r.upw / r.frp) : 0}% of their power towards Delhi · ` +
    `Pakistan ${fmtInt(r.nfp)}, ${r.frpp ? Math.round(100 * r.upwp / r.frpp) : 0}%`);
  d3.select("#a-date").text(fmtShort(parse(r.d)) + " " + y);
}

// ---------------------------------------------------------------- 6. view B: calendar
const B = {};
function initCalendar() {
  const W = 776, H = 322, m = { l: 84, r: 4, t: 30 };
  const barH = 30, cellH = 16, gap = 9, block = barH + cellH + gap;
  Object.assign(B, { W, H, m, barH, cellH, block });
  B.x = d3.scaleBand().domain(d3.range(NDAYS)).range([m.l, W - m.r]).paddingInner(0.14);
  // ONE bar scale for all seasons, so the seasons are compared honestly (no per-row zoom)
  const tot = d => (d.frp || 0) + (d.frpp || 0);
  const maxFrp = d3.max(YEARS, y => d3.max(D.daily[y].slice(0, NDAYS), tot));
  B.bar = d3.scaleLinear().domain([0, maxFrp]).range([0, barH]);
  const svg = d3.select("#calendar").attr("width", W).attr("height", H);

  // date ticks along the top
  const ticks = [0, 16, 31, 47, 62, 76];         // 15 Sep, 1 Oct, 16 Oct, 1 Nov, 16 Nov, 30 Nov
  svg.append("g").attr("class", "axis").selectAll("text").data(ticks).join("text")
    .attr("x", d => B.x(d) + B.x.bandwidth() / 2).attr("y", 12)
    .attr("text-anchor", (d, i) => i === 0 ? "start" : i === ticks.length - 1 ? "end" : "middle")
    .text(d => fmtShort(parse(D.daily[2022][d].d)));
  svg.append("g").selectAll("line").data(ticks).join("line")
    .attr("x1", d => B.x(d) + B.x.bandwidth() / 2).attr("x2", d => B.x(d) + B.x.bandwidth() / 2)
    .attr("y1", 15).attr("y2", m.t + YEARS.length * block - gap).attr("stroke", "#eeebe5");

  B.rows = svg.selectAll("g.year").data(YEARS).join("g").attr("class", "year")
    .attr("transform", (y, k) => `translate(0,${m.t + k * block})`);
  // season label + season totals (detections) for India and Pakistan
  B.rows.append("text").attr("class", "ylab").attr("x", 0).attr("y", 15)
    .attr("font-size", 15).attr("font-weight", 650).style("cursor", "pointer")
    .text(y => y).on("click", (e, y) => setState({ year: y }));
  B.rows.append("text").attr("x", 0).attr("y", 30).attr("font-size", 12).attr("fill", "var(--ink2)")
    .text(y => `IN ${fmtK(d3.sum(D.daily[y].slice(0, NDAYS), d => d.nf || 0))} fires`);
  B.rows.append("text").attr("x", 0).attr("y", 44).attr("font-size", 12).attr("fill", "var(--ink2)")
    .text(y => `PK ${fmtK(d3.sum(D.daily[y].slice(0, NDAYS), d => d.nfp || 0))} fires`);

  B.rows.each(function (y) {
    const g = d3.select(this), days = D.daily[y].slice(0, NDAYS);
    // stacked bar: India->Delhi (bottom), Pakistan->Delhi, then the rest (not Delhi-bound)
    const segs = days.flatMap(d => {
      const a = d.upw || 0, b = d.upwp || 0, rest = Math.max(0, tot(d) - a - b);
      return [{ d, y0: 0, y1: a, c: FIRE }, { d, y0: a, y1: a + b, c: FIRE_PK },
              { d, y0: a + b, y1: a + b + rest, c: AWAY }];
    }).filter(s => s.y1 > s.y0);
    g.append("g").selectAll("rect").data(segs).join("rect")
      .attr("x", s => B.x(s.d.i)).attr("width", B.x.bandwidth())
      .attr("y", s => barH - B.bar(s.y1)).attr("height", s => B.bar(s.y1) - B.bar(s.y0))
      .attr("fill", s => s.c);
    // PM2.5 cells; a missing day is an outlined white cell; an estimated day carries a dot
    g.append("g").selectAll("rect").data(days).join("rect")
      .attr("x", d => B.x(d.i)).attr("width", B.x.bandwidth()).attr("y", barH + 2).attr("height", cellH)
      .attr("fill", d => d.pm == null ? "#fff" : pmColour(d.pm))
      .attr("stroke", d => d.pm == null ? "#cfcbc3" : "none").attr("stroke-width", 0.6);
    g.append("g").selectAll("circle").data(days.filter(d => d.src === "N")).join("circle")
      .attr("cx", d => B.x(d.i) + B.x.bandwidth() / 2).attr("cy", barH + 2 + cellH / 2).attr("r", 1.6)
      .attr("fill", d => d.pm >= 90 ? "#fff" : "#1d1d1f");
    // Diwali marker under the cells
    const di = days.findIndex(d => d.d === D.meta.diwali[y]);
    if (di >= 0) g.append("path").attr("d", d3.symbol(d3.symbolDiamond, 30)())
      .attr("transform", `translate(${B.x(di) + B.x.bandwidth() / 2},${barH + cellH + 7})`)
      .attr("fill", "#1d1d1f");
    // transparent hit areas over bar + cell (click = select the day, hover = read-out)
    g.append("g").selectAll("rect").data(days).join("rect")
      .attr("x", d => B.x(d.i)).attr("width", B.x.step()).attr("y", 0).attr("height", barH + cellH + 2)
      .attr("fill", "transparent").style("cursor", "pointer")
      .on("mouseenter", (e, d) => setState({ hover: { year: y, day: d.i } }))
      .on("mouseleave", () => setState({ hover: null }))
      .on("click", (e, d) => setState({ year: y, day: d.i }));
  });
  B.brushLayer = svg.append("g").attr("pointer-events", "none");
  B.cursor = svg.append("g").attr("pointer-events", "none");
  B.annot = svg.append("g").attr("pointer-events", "none");
  drawCalendarLegend(svg);
  annotateWorstDay();
}

function drawCalendarLegend(svg) {
  const y0 = B.m.t + YEARS.length * B.block + 2;
  const L = svg.append("g").attr("transform", `translate(${B.m.l},${y0})`);
  const labels = ["Good ≤30", "Satisf. 31–60", "Moderate 61–90", "Poor 91–120", "Very poor 121–250", "Severe >250"];
  L.append("text").attr("x", -B.m.l).attr("y", 12).attr("font-size", 12).attr("fill", "var(--ink2)").text("PM2.5 µg/m³:");
  let x = 0;
  labels.forEach((t, i) => {
    L.append("rect").attr("x", x).attr("y", 2).attr("width", 13).attr("height", 12).attr("fill", PM_COLS[i])
      .attr("stroke", i === 0 ? "#cfcbc3" : "none");
    const tx = L.append("text").attr("x", x + 16).attr("y", 12).attr("font-size", 12).text(t);
    x += 16 + tx.node().getComputedTextLength() + 9;
  });
  L.append("rect").attr("x", x).attr("y", 2).attr("width", 13).attr("height", 12).attr("fill", "#fff").attr("stroke", "#cfcbc3");
  L.append("text").attr("x", x + 16).attr("y", 12).attr("font-size", 12).text("no data");
}

// Annotation: the single worst day across all seasons (found in the data, not typed in)
function annotateWorstDay() {
  let best = null;
  YEARS.forEach(y => D.daily[y].slice(0, NDAYS).forEach(d => {
    if (d.pm != null && (!best || d.pm > best.d.pm)) best = { y, d };
  }));
  if (!best) return;
  // The label sits in the upper part of that season's bar strip, beside the day, with a
  // short leader down to the cell; a white halo keeps it legible over any bar behind it.
  const k = YEARS.indexOf(best.y), cx = B.x(best.d.i) + B.x.bandwidth() / 2;
  const top = B.m.t + k * B.block, cy = top + B.barH + 2;
  const right = cx > B.W - 280, tx = right ? cx - 8 : cx + 8;
  B.annot.append("path").attr("class", "annot-line").attr("d", `M${tx},${top + 8} L${cx},${top + 8} L${cx},${cy}`);
  B.annot.append("text").attr("class", "annot").attr("x", right ? tx - 3 : tx + 3).attr("y", top + 12)
    .attr("text-anchor", right ? "end" : "start").attr("font-weight", 650)
    .attr("paint-order", "stroke").attr("stroke", "#fff").attr("stroke-width", 3)
    .text(`Worst day: ${fmtInt(best.d.pm)} µg/m³ on ${fmtShort(parse(best.d.d))} ${best.y}`);
}

function updateCalendar() {
  B.rows.select(".ylab").attr("fill", y => y === state.year ? "#1d1d1f" : "#a19d95");
  // cursor: the selected fire day t (box round its bar) and the PM2.5 day t + lag
  const k = YEARS.indexOf(state.year), y0 = B.m.t + k * B.block;
  const xt = B.x(state.day), tl = state.day + state.lag, xl = B.x(Math.min(tl, NDAYS - 1));
  const sel = [{ x: xt, y: y0 - 2, h: B.barH + 3 }];
  if (tl < NDAYS) sel.push({ x: xl, y: y0 + B.barH + 1, h: B.cellH + 2 });
  B.cursor.selectAll("rect.sel").data(sel).join("rect").attr("class", "sel")
    .attr("x", d => d.x - 1.5).attr("y", d => d.y).attr("width", B.x.bandwidth() + 3).attr("height", d => d.h)
    .attr("fill", "none").attr("stroke", "#1d1d1f").attr("stroke-width", 2);
  // a little arc from the fire day to the PM2.5 day: the delay made visible
  B.cursor.selectAll("path").data(state.lag > 0 && tl < NDAYS ? [1] : []).join("path")
    .attr("d", () => {
      const x1 = xt + B.x.bandwidth() / 2, x2 = xl + B.x.bandwidth() / 2, ym = y0 + B.barH + 1;
      return `M${x1},${ym} C${x1},${ym + 7} ${x2},${ym - 7} ${x2},${ym + 1}`;
    })
    .attr("fill", "none").attr("stroke", "#1d1d1f").attr("stroke-width", 1.4);
  const h = state.hover;
  B.cursor.selectAll("rect.hov").data(h ? [h] : []).join("rect").attr("class", "hov")
    .attr("x", d => B.x(d.day) - 1).attr("y", d => B.m.t + YEARS.indexOf(d.year) * B.block - 2)
    .attr("width", B.x.bandwidth() + 2).attr("height", B.barH + B.cellH + 5)
    .attr("fill", "none").attr("stroke", "#1d1d1f").attr("stroke-width", 1).attr("stroke-dasharray", "2,2");
  // brushed days from C: outline the PM2.5 cell each brushed point refers to (t + lag)
  const b = [...state.brushed].map(s => s.split("-").map(Number)).filter(([y, t]) => t + state.lag < NDAYS);
  B.brushLayer.selectAll("rect").data(b).join("rect")
    .attr("x", ([y, t]) => B.x(t + state.lag) - 1)
    .attr("y", ([y]) => B.m.t + YEARS.indexOf(y) * B.block + B.barH + 1)
    .attr("width", B.x.bandwidth() + 2).attr("height", B.cellH + 2)
    .attr("fill", "none").attr("stroke", "#1d1d1f").attr("stroke-width", 1.6);
}

// ---------------------------------------------------------------- 7. view C: scatter + correlogram
const C = {};
const X_TICKS = { MW: [0, 10, 100, 1000, 10000], fires: [0, 10, 100, 1000, 3000] };
const xTickLabel = (unit, v) => unit === "fires" ? fmtInt(v) :
  v === 0 ? "0" : v < 1000 ? `${v} MW` : `${v / 1000} GW`;
function initLagViews() {
  // --- scatter (x and y both on log scales, matching the statistics in section 3)
  const W = 430, H = 396, m = { l: 52, r: 10, t: 26, b: 40 };
  Object.assign(C, { W, H, m });
  const svg = d3.select("#scatter").attr("width", W).attr("height", H);
  C.x = d3.scaleLinear().range([m.l, W - m.r]);          // domain in log1p units
  C.y = d3.scaleLinear().range([H - m.b, m.t]);          // domain in log units
  C.gx = svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`);
  C.gy = svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`);
  C.xlab = svg.append("text").attr("x", (m.l + W - m.r) / 2).attr("y", H - 6).attr("text-anchor", "middle")
    .attr("font-size", 13).attr("fill", "var(--ink2)");
  C.ylab = svg.append("text").attr("transform", `translate(13,${(m.t + H - m.b) / 2}) rotate(-90)`)
    .attr("text-anchor", "middle").attr("font-size", 13).attr("fill", "var(--ink2)");
  C.zero = svg.append("line").attr("stroke", "#9f9b93").attr("stroke-dasharray", "3,3");
  C.fit = svg.append("line").attr("stroke", "#1d1d1f").attr("stroke-width", 1.6);
  C.dots = svg.append("g");
  C.selDot = svg.append("circle").attr("r", 7).attr("fill", "none").attr("stroke", "#1d1d1f")
    .attr("stroke-width", 2.2).attr("pointer-events", "none");
  C.rText = svg.append("text").attr("x", m.l + 4).attr("y", 14).attr("font-size", 13.5).attr("font-weight", 650);
  // brush (drag a box) and nearest-point click / hover share one overlay
  C.brush = d3.brush().extent([[m.l, m.t], [W - m.r, H - m.b]])
    .on("end", ({ selection, sourceEvent }) => {
      if (!sourceEvent) return;
      if (!selection) {                         // a click, not a drag: pick the nearest day
        const p = nearest(sourceEvent);
        setState(p ? { year: p.year, day: p.day, brushed: new Set() } : { brushed: new Set() });
        return;
      }
      const [[x0, y0], [x1, y1]] = selection;
      const keys = C.pts.filter(p => C.x(p.x) >= x0 && C.x(p.x) <= x1 && C.y(p.y) >= y0 && C.y(p.y) <= y1)
        .map(p => key(p.year, p.day));
      setState({ brushed: new Set(keys) });
    });
  C.brushG = svg.append("g").call(C.brush);
  C.brushG.select(".overlay")
    .on("mousemove.near", e => { const p = nearest(e); setState({ hover: p ? { year: p.year, day: p.day } : null }); })
    .on("mouseleave.near", () => setState({ hover: null }));

  // --- correlogram: r for every lag, one line per fire series
  const cw = 336, ch = 252, cm = { l: 42, r: 8, t: 64, b: 34 };
  const cs = d3.select("#correlogram").attr("width", cw).attr("height", ch);
  Object.assign(C, { cw, ch, cm });
  C.cx = d3.scalePoint().domain(LAGS).range([cm.l + 14, cw - cm.r - 14]);
  C.cy = d3.scaleLinear().domain([-0.3, 0.8]).range([ch - cm.b, cm.t]);
  C.lagBand = cs.append("rect").attr("y", cm.t).attr("height", ch - cm.b - cm.t).attr("width", 30).attr("fill", "#efece6");
  cs.append("g").attr("class", "axis").attr("transform", `translate(0,${ch - cm.b})`)
    .call(d3.axisBottom(C.cx).tickFormat(d => d).tickSizeOuter(0));
  cs.append("g").attr("class", "axis").attr("transform", `translate(${cm.l},0)`)
    .call(d3.axisLeft(C.cy).ticks(6).tickSizeOuter(0));
  cs.append("line").attr("x1", cm.l).attr("x2", cw - cm.r).attr("y1", C.cy(0)).attr("y2", C.cy(0)).attr("stroke", "#9f9b93");
  cs.append("text").attr("x", (cm.l + cw - cm.r) / 2).attr("y", ch - 3).attr("text-anchor", "middle")
    .attr("font-size", 13).attr("fill", "var(--ink2)").text("delay n (days after the fires)");
  cs.append("text").attr("transform", `translate(11,${(cm.t + ch - cm.b) / 2}) rotate(-90)`)
    .attr("text-anchor", "middle").attr("font-size", 13).attr("fill", "var(--ink2)").text("correlation r");
  C.cg = cs.append("g");
  // legend = series picker: click a name to put that series on the scatter's x axis
  C.legend = cs.append("g").attr("transform", `translate(4,8)`).selectAll("g").data(Object.keys(SERIES)).join("g")
    .attr("class", "legend-item").attr("transform", (k, i) => `translate(0,${i * 16})`)
    .on("click", (e, k) => setState({ series: k, brushed: new Set() }));
  C.legend.append("line").attr("x1", 0).attr("x2", 18).attr("y1", 0).attr("y2", 0)
    .attr("stroke", k => SERIES[k].colour).attr("stroke-width", 3);
  C.legend.append("text").attr("x", 24).attr("y", 4).attr("font-size", 12.5).text(k => SERIES[k].label);
  // click a lag column to choose that delay
  cs.append("g").selectAll("rect").data(LAGS).join("rect")
    .attr("x", d => C.cx(d) - 18).attr("width", 36).attr("y", cm.t).attr("height", ch - cm.b - cm.t)
    .attr("fill", "transparent").style("cursor", "pointer").on("click", (e, d) => setState({ lag: d }));
  C.peak = cs.append("text").attr("class", "annot").attr("text-anchor", "end");
}

function nearest(event) {
  if (!C.delaunay || !C.pts.length) return null;
  const [mx, my] = d3.pointer(event, C.brushG.node());
  const p = C.pts[C.delaunay.find(mx, my)];
  return p && Math.hypot(C.x(p.x) - mx, C.y(p.y) - my) < 14 ? p : null;
}

function updateLagViews() {
  const S = SERIES[state.series], meas = state.measure, lag = state.lag;
  C.pts = pairs(state.series, lag, meas);
  // x axis: log(1 + value), ticked at round values in the series' own unit
  const xmax = d3.max(C.pts, p => p.x) || 1;
  C.x.domain([0, Math.max(xmax, Math.log1p(10))]);
  const xt = X_TICKS[S.unit].filter(v => Math.log1p(v) <= C.x.domain()[1] * 1.001);
  C.gx.call(d3.axisBottom(C.x).tickValues(xt.map(v => Math.log1p(v))).tickFormat((d, i) => xTickLabel(S.unit, xt[i])).tickSizeOuter(0));
  // y axis: log ratio ticked as % above/below usual, or log PM2.5 ticked in ug/m3
  const ext = d3.extent(C.pts, p => p.y);
  let yt, yl;
  if (meas === "anom") {
    C.y.domain([Math.min(ext[0] ?? -0.5, Math.log(0.5)), Math.max(ext[1] ?? 0.5, Math.log(2))]);
    yt = [0.33, 0.5, 0.67, 1, 1.5, 2, 3].filter(v => Math.log(v) >= C.y.domain()[0] && Math.log(v) <= C.y.domain()[1]);
    yl = v => v === 1 ? "usual" : v > 1 ? `+${Math.round((v - 1) * 100)}%` : `−${Math.round((1 - v) * 100)}%`;
  } else {
    C.y.domain([Math.log(Math.min(20, Math.exp(ext[0] ?? 3))), Math.log(Math.max(700, Math.exp(ext[1] ?? 6)))]);
    yt = [25, 50, 100, 200, 400].filter(v => Math.log(v) >= C.y.domain()[0] && Math.log(v) <= C.y.domain()[1]);
    yl = v => `${v}`;
  }
  C.gy.call(d3.axisLeft(C.y).tickValues(yt.map(Math.log)).tickFormat((d, i) => yl(yt[i])).tickSizeOuter(0));
  C.xlab.text(`${S.label.replace(":", "")} on day t (log scale)`);
  C.ylab.text(meas === "anom" ? `Delhi PM2.5 on day t + ${lag}, vs its usual level` : `Delhi PM2.5 on day t + ${lag} (µg/m³, log)`);
  C.zero.attr("x1", C.m.l).attr("x2", C.W - C.m.r).attr("y1", C.y(0)).attr("y2", C.y(0)).attr("opacity", meas === "anom" ? 1 : 0);
  const brushedOn = state.brushed.size > 0;
  C.dots.selectAll("circle").data(C.pts, p => key(p.year, p.day)).join("circle")
    .attr("cx", p => C.x(p.x)).attr("cy", p => C.y(p.y)).attr("r", 3.4)
    .attr("fill", p => YEAR_COL[p.year])
    .attr("fill-opacity", p => !brushedOn || state.brushed.has(key(p.year, p.day)) ? 0.8 : 0.15)
    .attr("stroke", "#fff").attr("stroke-width", 0.6);
  C.delaunay = d3.Delaunay.from(C.pts, p => C.x(p.x), p => C.y(p.y));
  // least-squares line and r for what is on screen
  const pr = corrFor(state.series, lag, meas);
  if (pr) {
    const [x0, x1] = C.x.domain(), f = x => pr.my + pr.slope * (x - pr.mx);
    C.fit.attr("x1", C.x(x0)).attr("x2", C.x(x1)).attr("y1", C.y(f(x0))).attr("y2", C.y(f(x1)));
    C.rText.text(`r = ${pr.r.toFixed(2)}  (${pr.n} days; 95% interval ${pr.lo.toFixed(2)} to ${pr.hi.toFixed(2)})`);
  } else { C.fit.attr("x1", 0).attr("x2", 0); C.rText.text("too few days selected"); }
  const sp = C.pts.find(p => p.year === state.year && p.day === state.day);
  C.selDot.attr("opacity", sp ? 1 : 0).attr("cx", sp ? C.x(sp.x) : 0).attr("cy", sp ? C.y(sp.y) : 0);

  // correlogram: r and its autocorrelation-adjusted interval for every lag and series
  const series = Object.keys(SERIES).map(k => ({ k, c: SERIES[k].colour,
    v: LAGS.map(l => ({ lag: l, ...(corrFor(k, l, meas) || { r: NaN, lo: NaN, hi: NaN }) })) }));
  C.lagBand.attr("x", C.cx(lag) - 15);
  C.legend.select("text").attr("font-weight", k => k === state.series ? 700 : 400);
  const DODGE = { upw: -5, upwp: 0, nf: 5 };      // side-by-side so the intervals do not overlap
  const g = C.cg.selectAll("g.ser").data(series, d => d.k).join("g").attr("class", "ser")
    .attr("transform", d => `translate(${DODGE[d.k]},0)`);
  g.selectAll("path").data(d => [d]).join("path")
    .attr("d", d => d3.line().defined(v => isFinite(v.r)).x(v => C.cx(v.lag)).y(v => C.cy(v.r))(d.v))
    .attr("fill", "none").attr("stroke", d => d.c).attr("stroke-width", d => d.k === state.series ? 3 : 2)
    .attr("stroke-dasharray", d => d.k === "nf" ? "5,3" : null);
  g.selectAll("line").data(d => d.v.map(v => ({ ...v, c: d.c }))).join("line")
    .attr("x1", v => C.cx(v.lag)).attr("x2", v => C.cx(v.lag))
    .attr("y1", v => C.cy(isFinite(v.lo) ? v.lo : 0)).attr("y2", v => C.cy(isFinite(v.hi) ? v.hi : 0))
    .attr("stroke", v => v.c).attr("stroke-width", 1.3).attr("opacity", 0.55);
  g.selectAll("circle").data(d => d.v.map(v => ({ ...v, c: d.c }))).join("circle")
    .attr("cx", v => C.cx(v.lag)).attr("cy", v => C.cy(isFinite(v.r) ? v.r : 0)).attr("r", 3.8)
    .attr("fill", v => v.c).attr("stroke", "#fff");
  // Annotation: where the wind-weighted India series peaks, and the best that counts reach
  const up = series.find(s => s.k === "upw").v.filter(v => isFinite(v.r)), best = d3.greatest(up, v => v.r);
  if (best) {
    const cnt = d3.max(series.find(s => s.k === "nf").v, v => isFinite(v.r) ? v.r : -1);
    // one line in the margin above the plot, so it can never cover a line or a whisker
    C.peak.attr("x", C.cw - C.cm.r).attr("y", C.cm.t - 8).attr("font-weight", 650)
      .text(`India × wind: peak r = ${best.r.toFixed(2)} at ${best.lag} day${best.lag === 1 ? "" : "s"}` +
            (isFinite(cnt) && cnt > -1 ? ` · counts: ${cnt.toFixed(2)}` : ""));
  }
  d3.select("#c-lag-title").text(lag);
}

// ---------------------------------------------------------------- 8. read-out (T4)
function updateReadout() {
  const h = state.hover, y = h ? h.year : state.year, t = h ? h.day : state.day;
  const r = rec(y, t), r2 = rec(y, t + state.lag);
  if (!r) return;
  const share = (a, b) => b ? Math.round(100 * a / b) : 0;
  const pmTxt = v => v == null ? "no data" : `<span class="big">${fmtInt(v)}</span> µg/m³ (${pmName(v)})`;
  const src = r.src === "N" ? "estimated from CPCB network" : r.pm != null ? "US Embassy monitor" : "";
  const rows = [
    ["", `<span class="${h ? "hovering" : "big"}">${fmtDate(parse(r.d))}</span> · day ${t + 1} of ${NDAYS}` + (h ? " (under the mouse)" : "")],
    ["India fires", r.nf == null ? "no data yet" :
      `<span class="big">${fmtInt(r.nf)}</span> · ${(r.frp / 1000).toFixed(1)} GW · <b class="or">${share(r.upw, r.frp)}%</b> heading for Delhi`],
    ["Pakistan fires", r.nfp == null ? "no data yet" :
      `<span class="big">${fmtInt(r.nfp)}</span> · ${(r.frpp / 1000).toFixed(1)} GW · <b class="pk">${share(r.upwp, r.frpp)}%</b> heading for Delhi`],
    ["Top districts", r.top && r.top.length ? r.top.map(d => `${d[0]} ${fmtInt(d[1])}`).join(" · ") : "–"],
    ["Wind", `Punjab ${windText(r.up, r.vp)} · Delhi ${windText(r.ud, r.vd)}`],
    ["Mixing height", r.blh != null ? `${fmtInt(r.blh)} m over Delhi (daily mean; lower = smog trapped)` : "–"],
    ["Delhi PM2.5", `${pmTxt(r.pm)}` + (r.ratio != null ? `, ${fmtPct(r.ratio)} vs usual` : "") + (src ? ` · ${src}` : "")],
    ["CPCB network", (r.net != null ? `Delhi mean ${fmtInt(r.net)} (${r.netn} sites)` : "no data on OpenAQ for this day") +
                (r.gzb != null ? ` · Ghaziabad ${fmtInt(r.gzb)} (${r.gzbn} sites)` : "")],
    [`${state.lag} day${state.lag === 1 ? "" : "s"} later`, r2 ? `${fmtShort(parse(r2.d))}: ${pmTxt(r2.pm)}` +
      (r2.ratio != null ? `, ${fmtPct(r2.ratio)} vs usual` : "") : "–"],
  ];
  d3.select("#readout").html("<table>" + rows.map(([k, v]) =>
    `<tr><td class="k">${k}</td><td>${v}</td></tr>`).join("") + "</table>");
}

// ---------------------------------------------------------------- 9. controls
function initControls() {
  const sel = d3.select("#year-select");
  sel.selectAll("option").data(YEARS).join("option").attr("value", d => d).text(d => d);
  sel.on("change", e => setState({ year: +e.target.value }));
  d3.select("#day-slider").on("input", e => setState({ day: +e.target.value }));
  d3.select("#play").on("click", togglePlay);
  d3.selectAll("#measure button").on("click", e => setState({ measure: e.currentTarget.dataset.v, brushed: new Set() }));
  // season chips double as the colour legend of the scatter
  d3.select("#year-chips").selectAll("span").data(YEARS).join("span").attr("class", "chip")
    .style("color", y => YEAR_COL[y]).html(y => `<span class="sw"></span>${y}`)
    .on("click", (e, y) => {
      const s = new Set(state.years);
      s.has(y) ? s.delete(y) : s.add(y);
      if (s.size) setState({ years: s });
    });
  // keyboard: space = play/pause, arrows = step one day
  d3.select(window).on("keydown", e => {
    if (e.key === " ") { e.preventDefault(); togglePlay(); }
    if (e.key === "ArrowRight") setState({ day: Math.min(NDAYS - 1, state.day + 1) });
    if (e.key === "ArrowLeft") setState({ day: Math.max(0, state.day - 1) });
  });
}
let timer = null;
function togglePlay() {
  state.playing = !state.playing;
  d3.select("#play").text(state.playing ? "❚❚" : "▶");
  if (timer) { timer.stop(); timer = null; }
  if (state.playing) {
    if (state.day >= NDAYS - 1) setState({ day: 0 });
    timer = d3.interval(() => {
      if (state.day >= NDAYS - 1) return togglePlay();
      setState({ day: state.day + 1 });
    }, 320);
  }
}

// ---------------------------------------------------------------- 10. dispatcher
// Which views depend on which part of the state (keeps redraws cheap)
const DEPENDS = {
  year: ["map", "cal", "lag", "read", "ctl"], day: ["map", "cal", "lag", "read", "ctl"],
  lag: ["cal", "lag", "read"], series: ["lag"], measure: ["lag", "ctl"], years: ["lag", "ctl"],
  brushed: ["cal", "lag"], hover: ["cal", "read"],
};
const VIEWS = {
  map: updateMap, cal: updateCalendar, lag: updateLagViews, read: updateReadout,
  ctl: () => {
    d3.select("#year-select").property("value", state.year);
    d3.select("#day-slider").property("value", state.day);
    d3.selectAll("#measure button").classed("on", function () { return this.dataset.v === state.measure; });
    d3.selectAll("#year-chips .chip").classed("off", y => !state.years.has(y));
  },
};
function setState(patch) {
  const todo = new Set();
  for (const [k, v] of Object.entries(patch)) {
    state[k] = v;
    (DEPENDS[k] || []).forEach(x => todo.add(x));
  }
  todo.forEach(x => VIEWS[x]());
}

function init() {
  if (D.meta.synthetic) d3.select("#synthetic-banner").attr("hidden", null);
  d3.select("#gen").text(`Processed ${D.meta.generated.slice(0, 10)}.`);
  fitPage();
  state.lag = writeLede();                    // start on the delay where the link is strongest
  initMap(); initCalendar(); initLagViews(); initControls();
  setState({ year: state.year, day: state.day, lag: state.lag, measure: state.measure });
  window.addEventListener("resize", () => { fitPage(); sizeCanvas(); updateMap(); });
}
