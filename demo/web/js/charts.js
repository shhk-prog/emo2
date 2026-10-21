// 依存なしの小さな SVG チャート群。色は CSS クラス（style.css のロール変数）で付ける。
// ラベル・ツールチップは textContent のみで挿入する（データ由来の文字列を HTML として解釈しない）。

const NS = "http://www.w3.org/2000/svg";

export function svgEl(tag, attrs = {}, parent = null) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== undefined && v !== null) e.setAttribute(k, v);
  }
  if (parent) parent.appendChild(e);
  return e;
}

function text(parent, x, y, str, attrs = {}) {
  const t = svgEl("text", { x, y, ...attrs }, parent);
  t.textContent = str;
  return t;
}

export function linear(d0, d1, r0, r1) {
  const f = (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);
  f.domain = [d0, d1];
  f.invert = (p) => d0 + ((p - r0) / (r1 - r0 || 1)) * (d1 - d0);
  return f;
}

export function niceTicks(lo, hi, count = 5) {
  if (!isFinite(lo) || !isFinite(hi)) return [];
  if (lo === hi) { lo -= 1; hi += 1; }
  const span = hi - lo;
  const step0 = span / count;
  const mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const err = step0 / mag;
  const step = (err >= 7.5 ? 10 : err >= 3.5 ? 5 : err >= 1.5 ? 2 : 1) * mag;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(+v.toFixed(12));
  return out;
}

export function fmt(v, digits = 3) {
  if (v === null || v === undefined || !isFinite(v)) return "—";
  const a = Math.abs(v);
  if (a !== 0 && (a < 1e-3 || a >= 1e5)) return v.toExponential(2);
  return v.toFixed(digits);
}

function tickFmt(ticks) {
  const step = ticks.length > 1 ? Math.abs(ticks[1] - ticks[0]) : 1;
  if (step !== 0 && step < 1e-3) return (v) => v.toExponential(1);
  const d = Math.max(0, Math.min(4, -Math.floor(Math.log10(step || 1))));
  return (v) => v.toFixed(d);
}

// ---------------------------------------------------------------- tooltip
const tip = () => document.getElementById("tooltip");

export function showTip(evt, rows, title = null) {
  const t = tip();
  t.replaceChildren();
  if (title) {
    const h = document.createElement("div");
    h.className = "tl";
    h.textContent = title;
    t.appendChild(h);
  }
  for (const r of rows) {
    const row = document.createElement("div");
    row.className = "trow";
    if (r.cls) {
      const k = document.createElement("span");
      k.className = `key ${r.cls}`;
      row.appendChild(k);
    }
    const v = document.createElement("span");
    v.className = "tv";
    v.textContent = r.value;
    row.appendChild(v);
    if (r.label) {
      const l = document.createElement("span");
      l.className = "tl";
      l.textContent = r.label;
      row.appendChild(l);
    }
    t.appendChild(row);
  }
  t.style.display = "block";
  const pad = 14;
  let x = evt.clientX + pad;
  let y = evt.clientY + pad;
  const w = t.offsetWidth;
  const h = t.offsetHeight;
  if (x + w > window.innerWidth - 8) x = evt.clientX - w - pad;
  if (y + h > window.innerHeight - 8) y = evt.clientY - h - pad;
  t.style.left = `${x}px`;
  t.style.top = `${y}px`;
}
export function hideTip() {
  tip().style.display = "none";
}

// ---------------------------------------------------------------- frame
function frame(container, { width = 560, height = 300, margin = {} } = {}) {
  const m = { top: 14, right: 18, bottom: 42, left: 56, ...margin };
  container.replaceChildren();
  container.classList.add("chart");
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, role: "img" }, container);
  // 横に引き伸ばされて文字が大きくなりすぎないよう、拡大は 1.25 倍まで
  svg.style.maxWidth = `${Math.round(width * 1.25)}px`;
  return { svg, m, w: width - m.left - m.right, h: height - m.top - m.bottom, width, height };
}

function axes(f, x, y, { xLabel, yLabel, xTicks, yTicks, xFmt, yFmt, zeroY = false, zeroX = false }) {
  const g = svgEl("g", { class: "grid" }, f.svg);
  const yt = yTicks || niceTicks(y.domain[0], y.domain[1], 5);
  const xt = xTicks || niceTicks(x.domain[0], x.domain[1], 6);
  const yf = yFmt || tickFmt(yt);
  const xf = xFmt || tickFmt(xt);
  for (const v of yt) {
    const py = f.m.top + y(v);
    svgEl("line", { x1: f.m.left, x2: f.m.left + f.w, y1: py, y2: py }, g);
    text(f.svg, f.m.left - 6, py + 3.5, yf(v), { "text-anchor": "end" });
  }
  for (const v of xt) {
    const px = f.m.left + x(v);
    text(f.svg, px, f.m.top + f.h + 15, xf(v), { "text-anchor": "middle" });
  }
  svgEl("line", { class: "baseline", x1: f.m.left, x2: f.m.left + f.w, y1: f.m.top + f.h, y2: f.m.top + f.h }, f.svg);
  if (zeroY && y.domain[0] < 0 && y.domain[1] > 0) {
    svgEl("line", { class: "zero", x1: f.m.left, x2: f.m.left + f.w, y1: f.m.top + y(0), y2: f.m.top + y(0) }, f.svg);
  }
  if (zeroX && x.domain[0] < 0 && x.domain[1] > 0) {
    svgEl("line", { class: "zero", x1: f.m.left + x(0), x2: f.m.left + x(0), y1: f.m.top, y2: f.m.top + f.h }, f.svg);
  }
  if (xLabel) text(f.svg, f.m.left + f.w / 2, f.height - 6, xLabel, { class: "axis-title", "text-anchor": "middle" });
  if (yLabel) {
    text(f.svg, 14, f.m.top + f.h / 2, yLabel, {
      class: "axis-title",
      "text-anchor": "middle",
      transform: `rotate(-90 14 ${f.m.top + f.h / 2})`,
    });
  }
}

function extent(values, pad = 0.06, include = []) {
  const vs = values.filter((v) => v !== null && v !== undefined && isFinite(v)).concat(include);
  let lo = Math.min(...vs);
  let hi = Math.max(...vs);
  if (!isFinite(lo)) return [0, 1];
  if (lo === hi) { lo -= Math.abs(lo) * 0.1 || 1; hi += Math.abs(hi) * 0.1 || 1; }
  const p = (hi - lo) * pad;
  return [lo - p, hi + p];
}

// ---------------------------------------------------------------- line chart
// series: [{name, cls, points: [[x, y], ...]}]; band: [x0, x1] の背景帯; vmarks: [{x, label}]
export function lineChart(container, opts) {
  const f = frame(container, opts);
  const xs = opts.series.flatMap((s) => s.points.map((p) => p[0]));
  const ys = opts.series.flatMap((s) => s.points.map((p) => p[1]));
  const xd = opts.xDomain || extent(xs, 0);
  const yd = opts.yDomain || extent(ys, 0.08, opts.zeroY ? [0] : []);
  const x = linear(xd[0], xd[1], 0, f.w);
  const y = linear(yd[0], yd[1], f.h, 0);
  if (opts.band) {
    const b0 = Math.max(opts.band[0], xd[0]);
    const b1 = Math.min(opts.band[1], xd[1]);
    svgEl("rect", { class: "band", x: f.m.left + x(b0), y: f.m.top, width: x(b1) - x(b0), height: f.h }, f.svg);
    if (opts.bandLabel) {
      text(f.svg, f.m.left + x((b0 + b1) / 2), f.m.top + 11, opts.bandLabel, { "text-anchor": "middle" });
    }
  }
  axes(f, x, y, opts);
  for (const vm of opts.vmarks || []) {
    const px = f.m.left + x(vm.x);
    svgEl("line", { class: `line ${vm.cls || "s-muted"}`, x1: px, x2: px, y1: f.m.top, y2: f.m.top + f.h, "stroke-width": 1 }, f.svg);
    if (vm.label) text(f.svg, px + 4, f.m.top + 12 + (vm.dy || 0), vm.label, { class: "label-strong" });
  }
  for (const s of opts.series) {
    const pts = s.points.filter((p) => p[1] !== null && isFinite(p[1]));
    if (!pts.length) continue;
    const d = pts.map((p, i) => `${i ? "L" : "M"}${f.m.left + x(p[0])},${f.m.top + y(p[1])}`).join("");
    svgEl("path", { class: `line ${s.cls}`, d }, f.svg);
    if (s.dots) {
      for (const p of pts) svgEl("circle", { class: `dot ${s.cls.replace("s-", "f-")}`, cx: f.m.left + x(p[0]), cy: f.m.top + y(p[1]), r: 4 }, f.svg);
    }
  }
  // crosshair + 全系列ツールチップ
  const cross = svgEl("line", { class: "crosshair", y1: f.m.top, y2: f.m.top + f.h, visibility: "hidden" }, f.svg);
  const hit = svgEl("rect", { x: f.m.left, y: f.m.top, width: f.w, height: f.h, fill: "transparent" }, f.svg);
  const allX = [...new Set(xs)].sort((a, b) => a - b);
  hit.addEventListener("pointermove", (evt) => {
    const box = f.svg.getBoundingClientRect();
    const px = ((evt.clientX - box.left) / box.width) * f.width - f.m.left;
    const xv = x.invert(px);
    let best = allX[0];
    for (const v of allX) if (Math.abs(v - xv) < Math.abs(best - xv)) best = v;
    cross.setAttribute("x1", f.m.left + x(best));
    cross.setAttribute("x2", f.m.left + x(best));
    cross.setAttribute("visibility", "visible");
    const rows = opts.series.map((s) => {
      const p = s.points.find((q) => q[0] === best);
      return { cls: s.cls.replace("s-", ""), value: p ? fmt(p[1], opts.tipDigits ?? 3) : "—", label: s.name };
    });
    showTip(evt, rows, `${opts.xTipLabel || opts.xLabel || "x"} = ${fmt(best, 3)}`);
  });
  hit.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
  return f;
}

// ---------------------------------------------------------------- scatter
// points: [{x, y, cls, tip: [rows], title, id}]
export function scatter(container, opts) {
  const f = frame(container, { height: 340, ...opts });
  const xd = opts.xDomain || extent(opts.points.map((p) => p.x), 0.08, opts.zeroX ? [0] : []);
  const yd = opts.yDomain || extent(opts.points.map((p) => p.y), 0.08, opts.zeroY ? [0] : []);
  const x = linear(xd[0], xd[1], 0, f.w);
  const y = linear(yd[0], yd[1], f.h, 0);
  axes(f, x, y, opts);
  if (opts.fit) {
    const { slope, intercept } = opts.fit;
    svgEl("line", {
      class: "line s-muted",
      x1: f.m.left + x(xd[0]), y1: f.m.top + y(intercept + slope * xd[0]),
      x2: f.m.left + x(xd[1]), y2: f.m.top + y(intercept + slope * xd[1]),
      "stroke-width": 1.5,
    }, f.svg);
  }
  const g = svgEl("g", {}, f.svg);
  for (const p of opts.points) {
    const cx = f.m.left + x(p.x);
    const cy = f.m.top + y(p.y);
    const isHl = opts.highlight && opts.highlight === p.id;
    svgEl("circle", { class: `dot ${p.cls}${isHl ? " hl" : ""}${p.dim ? " dim" : ""}`, cx, cy, r: isHl ? 6 : 4.5 }, g);
    const h = svgEl("circle", { class: "hit", cx, cy, r: 9 }, g);
    h.addEventListener("pointermove", (evt) => showTip(evt, p.tip || [], p.title));
    h.addEventListener("pointerleave", hideTip);
    if (opts.onClick) h.addEventListener("click", () => opts.onClick(p));
  }
  for (const m of opts.markers || []) {
    const cx = f.m.left + x(m.x);
    const cy = f.m.top + y(m.y ?? (yd[0] + yd[1]) / 2);
    svgEl("circle", { class: "ev-mark", cx, cy, r: 7 }, f.svg);
    if (m.label) text(f.svg, cx + 10, cy + 4, m.label, { class: "label-strong" });
  }
  return f;
}

// ---------------------------------------------------------------- forest (dot + CI)
// rows: [{label, est, lo, hi, cls, note}]; ref: 参照線の値; refLabel
export function forest(container, opts) {
  const rowH = opts.rowH || 24;
  const height = 36 + rowH * opts.rows.length + 30;
  const f = frame(container, { height, margin: { left: opts.left || 150, top: 8, bottom: 40 }, ...opts });
  const vals = opts.rows.flatMap((r) => [r.est, r.lo, r.hi]).concat(opts.ref !== undefined ? [opts.ref] : []);
  const xd = opts.xDomain || extent(vals, 0.08);
  const x = linear(xd[0], xd[1], 0, f.w);
  const yAt = (i) => f.m.top + 10 + i * rowH;
  const g = svgEl("g", { class: "grid" }, f.svg);
  const xt = niceTicks(xd[0], xd[1], 5);
  const xf = tickFmt(xt);
  for (const v of xt) {
    svgEl("line", { x1: f.m.left + x(v), x2: f.m.left + x(v), y1: f.m.top, y2: f.m.top + f.h }, g);
    text(f.svg, f.m.left + x(v), f.m.top + f.h + 15, xf(v), { "text-anchor": "middle" });
  }
  if (opts.ref !== undefined) {
    const px = f.m.left + x(opts.ref);
    svgEl("line", { class: "zero", x1: px, x2: px, y1: f.m.top, y2: f.m.top + f.h, "stroke-width": 1.5 }, f.svg);
    if (opts.refLabel) text(f.svg, px + 4, f.m.top + f.h - 4, opts.refLabel, { class: "label-strong" });
  }
  if (opts.xLabel) text(f.svg, f.m.left + f.w / 2, f.height - 6, opts.xLabel, { class: "axis-title", "text-anchor": "middle" });
  opts.rows.forEach((r, i) => {
    const cy = yAt(i);
    text(f.svg, f.m.left - 8, cy + 4, r.label, { "text-anchor": "end" });
    if (r.lo !== null && r.hi !== null && r.lo !== undefined && isFinite(r.lo)) {
      svgEl("line", { class: `ci ${r.cls}`, x1: f.m.left + x(r.lo), x2: f.m.left + x(r.hi), y1: cy, y2: cy }, f.svg);
    }
    if (r.est !== null && isFinite(r.est)) {
      svgEl("circle", { class: `dot ${r.cls.replace("s-", "f-")}`, cx: f.m.left + x(r.est), cy, r: 5 }, f.svg);
    }
    const hit = svgEl("rect", { class: "hit", x: 0, y: cy - rowH / 2, width: f.width, height: rowH }, f.svg);
    hit.addEventListener("pointermove", (evt) =>
      showTip(evt, [
        { value: fmt(r.est, 3), label: "推定値" },
        ...(r.lo !== null && r.lo !== undefined ? [{ value: `[${fmt(r.lo, 3)}, ${fmt(r.hi, 3)}]`, label: "95% CI" }] : []),
        ...(r.note ? [{ value: r.note, label: "" }] : []),
      ], r.label),
    );
    hit.addEventListener("pointerleave", hideTip);
  });
  return f;
}

// ---------------------------------------------------------------- 9x9 heatmap
const RAMPS = {
  reader: ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"],
  self: ["#fde3d6", "#f9bfa3", "#f39a72", "#eb6834", "#c9521f", "#9e3f15", "#73300f"],
  third: ["#d2f1e5", "#a3e2cb", "#6fcfac", "#1baf7a", "#16915f", "#10714a", "#0a5034"],
};
function hexToRgb(h) {
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
export function rampColor(name, t) {
  const r = RAMPS[name];
  const u = Math.max(0, Math.min(1, t)) * (r.length - 1);
  const i = Math.min(r.length - 2, Math.floor(u));
  const a = hexToRgb(r[i]);
  const b = hexToRgb(r[i + 1]);
  const k = u - i;
  return `rgb(${a.map((v, j) => Math.round(v + (b[j] - v) * k)).join(",")})`;
}
export function rampGradient(name) {
  return `linear-gradient(90deg, ${RAMPS[name].join(",")})`;
}

// probs: 81 要素（valence 1..9 の外側ループ、arousal 1..9 の内側ループ。likelihood.build_va_candidates と同順）
export function heatmap(container, { probs, ramp, ev, ea, size = 300, scale = null, compareEv = null }) {
  const m = { top: 8, right: 8, bottom: 40, left: 44 };
  const f = frame(container, { width: size, height: size, margin: m });
  const cw = f.w / 9;
  const ch = f.h / 9;
  const lo = scale ? scale[0] : Math.min(...probs);
  const hi = scale ? scale[1] : Math.max(...probs);
  for (let v = 1; v <= 9; v++) {
    for (let a = 1; a <= 9; a++) {
      const p = probs[(v - 1) * 9 + (a - 1)];
      const cell = svgEl("rect", {
        class: "cell",
        x: m.left + (v - 1) * cw,
        y: m.top + (9 - a) * ch,
        width: cw,
        height: ch,
        rx: 2,
        fill: rampColor(ramp, (p - lo) / (hi - lo || 1)),
      }, f.svg);
      cell.addEventListener("pointermove", (evt) =>
        showTip(evt, [{ value: `${(p * 100).toFixed(2)}%`, label: "確率" }], `{"valence":${v},"arousal":${a}}`),
      );
      cell.addEventListener("pointerleave", hideTip);
    }
  }
  for (let i = 1; i <= 9; i++) {
    text(f.svg, m.left + (i - 0.5) * cw, m.top + f.h + 14, String(i), { "text-anchor": "middle" });
    text(f.svg, m.left - 6, m.top + (9 - i + 0.5) * ch + 4, String(i), { "text-anchor": "end" });
  }
  text(f.svg, m.left + f.w / 2, size - 6, "Valence（1 = 不快 … 9 = 快）", { class: "axis-title", "text-anchor": "middle" });
  text(f.svg, 12, m.top + f.h / 2, "Arousal", {
    class: "axis-title",
    "text-anchor": "middle",
    transform: `rotate(-90 12 ${m.top + f.h / 2})`,
  });
  const px = (val) => m.left + (val - 0.5) * cw;
  const py = (val) => m.top + (9.5 - val) * ch;
  if (compareEv) {
    svgEl("circle", { class: "ev-mark", cx: px(compareEv[0]), cy: py(compareEv[1]), r: 4, "stroke-dasharray": "2 2" }, f.svg);
  }
  if (ev !== undefined) svgEl("circle", { class: "ev-mark", cx: px(ev), cy: py(ea), r: 6 }, f.svg);
  return { lo, hi };
}

// ---------------------------------------------------------------- bars
// labels: x の目盛り; values: 高さ; cls: 塗りの系列クラス（f-reader など）; ref: 水平の参照線（例: 一様分布）
export function barChart(container, { labels, values, cls = "f-reader", width = 300, height = 150, yLabel = "", ref = null, refLabel = "", pct = true }) {
  const f = frame(container, { width, height, margin: { left: 44, bottom: 34, top: 10, right: 8 } });
  const hi = Math.max(...values, ref ?? 0) * 1.1 || 1;
  const x = (i) => f.m.left + (i + 0.15) * (f.w / labels.length);
  const bw = (f.w / labels.length) * 0.7;
  const y = linear(0, hi, f.h, 0);
  const ticks = niceTicks(0, hi, 3);
  const g = svgEl("g", { class: "grid" }, f.svg);
  for (const v of ticks) {
    const py = f.m.top + y(v);
    svgEl("line", { x1: f.m.left, x2: f.m.left + f.w, y1: py, y2: py }, g);
    text(f.svg, f.m.left - 6, py + 3.5, pct ? `${(v * 100).toFixed(0)}%` : fmt(v, 2), { "text-anchor": "end" });
  }
  labels.forEach((lab, i) => {
    const v = values[i];
    const r = svgEl("rect", { class: cls, x: x(i), y: f.m.top + y(v), width: bw, height: f.h - y(v), rx: 2 }, f.svg);
    r.addEventListener("pointermove", (evt) => showTip(evt, [{ value: pct ? `${(v * 100).toFixed(2)}%` : fmt(v, 3), label: "確率" }], String(lab)));
    r.addEventListener("pointerleave", hideTip);
    text(f.svg, x(i) + bw / 2, f.m.top + f.h + 14, String(lab), { "text-anchor": "middle" });
  });
  if (ref !== null) {
    const py = f.m.top + y(ref);
    svgEl("line", { class: "zero", x1: f.m.left, x2: f.m.left + f.w, y1: py, y2: py, "stroke-dasharray": "3 3" }, f.svg);
    if (refLabel) text(f.svg, f.m.left + f.w - 2, py - 4, refLabel, { "text-anchor": "end" });
  }
  if (yLabel) text(f.svg, f.m.left + f.w / 2, f.height - 4, yLabel, { class: "axis-title", "text-anchor": "middle" });
  return f;
}
