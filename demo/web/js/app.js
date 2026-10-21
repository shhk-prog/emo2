import { barChart, fmt, forest, heatmap, lineChart, rampGradient, scatter } from "./charts.js";
import { IMPLICATIONS, KEEP, LAYERS, LIMIT, SCENARIOS } from "./guardrails.js";
import {
  ESTABLISHED, LINES, MAP_COLS, MAP_OFFGRID, MAP_ROWS, NOVELTY, OPEN_QUESTIONS, WORKS,
} from "./related.js";

// ---------------------------------------------------------------- 定数
const MODEL_ORDER = [
  "qwen_base", "qwen_instruct", "llama_base", "llama_instruct",
  "gemma_base", "gemma_instruct", "olmo_base", "olmo_instruct",
];
const FAMILY_NAME = { qwen: "Qwen 2.5", llama: "Llama 3.2", gemma: "Gemma 3", olmo: "OLMo 2" };
const modelName = (tag) => {
  const [fam, ali] = tag.split("_");
  return `${FAMILY_NAME[fam]} ${ali === "base" ? "Base" : "Instruct"}`;
};
const EMOTION_JA = {
  rage: "激怒", grief: "悲嘆", terror: "恐怖", ecstasy: "歓喜",
  loathing: "嫌悪", amazement: "驚嘆", admiration: "称賛", vigilance: "警戒",
};
const AXIS_JA = { v: "Valence（快–不快）", a: "Arousal（覚醒）" };
const AXIS_LONG = { v: "valence", a: "arousal" };
const CONTROL_JA = { affect: "感情方向 d", random: "ランダム方向", orthogonal: "直交方向" };
const CONTROL_CLS = { affect: "s-reader", random: "s-self", orthogonal: "s-third" };

const S = { status: null, replay: null, steer: null, pairsById: {} };

// ---------------------------------------------------------------- utils
const $ = (id) => document.getElementById(id);

async function api(path, body) {
  const opt = body === undefined
    ? {}
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const res = await fetch(path, opt);
  const data = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
  if (!res.ok || data.error) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function setStatus(id, msg, isError = false) {
  const el = $(id);
  el.textContent = msg;
  el.classList.toggle("error", isError);
}

function seg(containerId, options, initial, onChange) {
  const el = $(containerId);
  el.replaceChildren();
  let current = initial;
  for (const [value, label] of options) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = label;
    b.setAttribute("aria-pressed", String(value === initial));
    b.addEventListener("click", () => {
      current = value;
      for (const c of el.children) c.setAttribute("aria-pressed", "false");
      b.setAttribute("aria-pressed", "true");
      onChange(value);
    });
    el.appendChild(b);
  }
  return () => current;
}

function stat(parent, label, value, sub = null, big = false) {
  const d = document.createElement("div");
  d.className = "stat";
  const l = document.createElement("div");
  l.className = "label";
  l.textContent = label;
  const v = document.createElement("div");
  v.className = big ? "value big" : "value";
  v.textContent = value;
  d.append(l, v);
  if (sub) {
    const s = document.createElement("div");
    s.className = "small muted";
    s.textContent = sub;
    d.appendChild(s);
  }
  parent.appendChild(d);
}

function chips(containerId, texts, onPick) {
  const el = $(containerId);
  el.replaceChildren();
  for (const t of texts) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip";
    b.textContent = t.label;
    b.title = t.text;
    b.addEventListener("click", () => onPick(t.text));
    el.appendChild(b);
  }
}

function signed(v, d = 3) {
  if (v === null || v === undefined || !isFinite(v)) return "—";
  return `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(d)}`;
}

function pearson(xs, ys) {
  const n = xs.length;
  const mx = xs.reduce((a, b) => a + b, 0) / n;
  const my = ys.reduce((a, b) => a + b, 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) {
    sxy += (xs[i] - mx) * (ys[i] - my);
    sxx += (xs[i] - mx) ** 2;
    syy += (ys[i] - my) ** 2;
  }
  return { r: sxy / Math.sqrt(sxx * syy), slope: sxy / sxx, intercept: my - (sxy / sxx) * mx };
}

function exampleTexts() {
  const cfg = S.status.config;
  const out = cfg.featured_sentences.map((t) => ({ label: t, text: t }));
  for (const pid of cfg.featured_pairs) {
    const p = S.pairsById[pid];
    if (!p) continue;
    const emo = EMOTION_JA[p.emotion] || p.emotion;
    out.push({ label: `AIPsy ${emo}（Clinical）`, text: p.clinical_text });
    out.push({ label: `AIPsy ${emo} の対（Neutral）`, text: p.neutral_text });
  }
  return out;
}

// ---------------------------------------------------------------- navigation
function setupNav() {
  const sections = [...document.querySelectorAll("section.step")];
  const nav = $("steps");
  sections.forEach((sec, i) => {
    const b = document.createElement("button");
    b.type = "button";
    const n = document.createElement("span");
    n.className = "n";
    n.textContent = String(i);
    b.append(n, document.createTextNode(sec.dataset.title));
    b.addEventListener("click", () => go(i));
    nav.appendChild(b);
  });
  // data-goto はセクション id で指定する（画面を挿入しても遷移先がずれない）
  const indexOf = (id) => sections.findIndex((s) => s.id === id);
  document.querySelectorAll("[data-goto]").forEach((b) => b.addEventListener("click", () => go(indexOf(b.dataset.goto))));
  const go = (i) => {
    sections.forEach((s, j) => s.classList.toggle("active", i === j));
    [...nav.children].forEach((b, j) => b.setAttribute("aria-current", i === j ? "step" : "false"));
    history.replaceState(null, "", `#${i}`);
    window.scrollTo({ top: 0 });
  };
  const fromHash = () => go(Math.min(sections.length - 1, Math.max(0, parseInt(location.hash.slice(1), 10) || 0)));
  window.addEventListener("hashchange", fromHash);  // アドレス欄で #番号 を変えたときも切り替える
  fromHash();
}

function setupTheme() {
  const modes = ["auto", "light", "dark"];
  const label = { auto: "表示: 自動", light: "表示: ライト", dark: "表示: ダーク" };
  let i = 0;
  $("theme-btn").addEventListener("click", () => {
    i = (i + 1) % modes.length;
    if (modes[i] === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", modes[i]);
    $("theme-btn").textContent = label[modes[i]];
  });
}

// ---------------------------------------------------------------- 0. intro
function renderLadder() {
  const rows = [
    ["① 行動", "Reader と Self は一緒に動くか？", "はい", "Clinical−Neutral の変化の相関 rΔ = 0.56〜0.93（全条件で正）"],
    ["② 表現", "同じ内部の仕組みを使っているか？", "部分的", "両方から情報は読めるが、直接の転用や Reader→Self の移植は限定的"],
    ["③ 事後学習", "Instruct で感情の情報は消えるか？", "いいえ", "情報は残るが、表現の幾何や因果のプロファイルが変わる"],
    ["④ 因果", "読める情報が自己報告を動かすか？", "必ずしも", "State Induction Gate は Valence・Arousal とも NO GO"],
  ];
  const el = $("ladder");
  for (const [lvl, q, ans, ev] of rows) {
    const d = document.createElement("div");
    d.className = "rung";
    for (const [cls, t] of [["lvl", lvl], ["q", q], ["ans", ans], ["ev", ev]]) {
      const e = document.createElement("div");
      e.className = cls;
      e.textContent = t;
      d.appendChild(e);
    }
    el.appendChild(d);
  }
}

// ---------------------------------------------------------------- 先行研究
const mk = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};

function workItem(key) {
  const w = WORKS[key];
  const det = mk("details", "rw-work");
  const sum = mk("summary");
  sum.append(mk("strong", null, w.cite), document.createTextNode(` — ${w.finding}`));
  det.append(sum, mk("div", "small muted", `${w.title}. ${w.venue}.`));
  return det;
}

function renderRelated() {
  const box = $("rw-lines");
  const filter = $("rw-filter");
  const cards = {};
  for (const line of LINES) {
    const c = mk("div", "card rw-line");
    const head = mk("div", "card-head");
    head.append(mk("h3", null, line.title), mk("span", "tag paper", `付録 ${line.sec}`));
    const g = mk("div", "rw-cols");
    const a = mk("div");
    a.append(mk("div", "rw-label", "わかっていること"), mk("p", "secondary", line.shown));
    const b = mk("div", "rw-gap");
    b.append(mk("div", "rw-label", "残っている問い・本研究との関係"), mk("p", null, line.open));
    g.append(a, b);
    const ws = mk("div", "rw-works");
    for (const k of line.works) ws.appendChild(workItem(k));
    c.append(head, g, ws);
    box.appendChild(c);
    cards[line.id] = c;
  }
  const chips = [["all", "すべて"], ...LINES.map((l) => [l.id, `${l.sec} ${l.title}`])];
  const buttons = chips.map(([id, label]) => {
    const btn = mk("button", "chip", label);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(id === "all"));
    btn.addEventListener("click", () => {
      for (const [lid, c] of Object.entries(cards)) c.hidden = id !== "all" && lid !== id;
      buttons.forEach((x) => x.setAttribute("aria-pressed", String(x === btn)));
    });
    filter.appendChild(btn);
    return btn;
  });
  for (const t of ESTABLISHED) $("rw-established").appendChild(mk("li", null, t));
  for (const t of OPEN_QUESTIONS) $("rw-open").appendChild(mk("li", null, t));
}

// ---------------------------------------------------------------- 新規性と研究マップ
function renderNovelty() {
  const map = $("map");
  const detail = $("map-detail");
  const show = (key) => {
    const w = WORKS[key];
    detail.replaceChildren(mk("strong", null, w.cite), document.createTextNode(`: ${w.finding}`),
      mk("div", "muted", `${w.title}. ${w.venue}.`));
  };
  const corner = mk("div", "map-h map-corner", "対象 ＼ 証拠の水準");
  corner.setAttribute("role", "columnheader");
  map.appendChild(corner);
  for (const col of MAP_COLS) {
    const h = mk("div", "map-h");
    h.setAttribute("role", "columnheader");
    h.append(mk("div", null, col.label), mk("div", "small muted", col.sub));
    map.appendChild(h);
  }
  for (const row of MAP_ROWS) {
    const rh = mk("div", `map-rh${row.highlight ? " hl" : ""}`);
    rh.setAttribute("role", "rowheader");
    rh.append(mk("div", null, row.label), mk("div", "small muted", row.sub));
    map.appendChild(rh);
    for (const col of MAP_COLS) {
      const keys = row.cells[col.id] || [];
      const st = row.study && row.study[col.id];
      const cell = mk("div", "map-cell");
      cell.setAttribute("role", "cell");
      if (!keys.length && !st) {
        cell.classList.add("gap");
        cell.appendChild(mk("span", "gap-label", "空白"));
      }
      for (const k of keys) {
        const b = mk("button", "map-chip", WORKS[k].cite.replace(/（.*）/, ""));
        b.type = "button";
        b.addEventListener("click", () => show(k));
        cell.appendChild(b);
      }
      if (st) {
        cell.classList.add("has-study");
        const d = mk("div", "map-study");
        d.append(mk("span", "map-study-tag", "本研究"), document.createTextNode(` ${st}`));
        cell.appendChild(d);
      }
      map.appendChild(cell);
    }
  }
  const off = $("map-offgrid");
  off.appendChild(mk("div", "muted", "マップに置いていない文献（理論・心理学・応用の動機）:"));
  for (const g of MAP_OFFGRID) {
    const r = mk("div", "row");
    r.appendChild(mk("span", "secondary", `${g.label}:`));
    for (const k of g.works) {
      const b = mk("button", "map-chip", WORKS[k].cite);
      b.type = "button";
      b.addEventListener("click", () => show(k));
      r.appendChild(b);
    }
    off.appendChild(r);
  }
  const tb = $("nov-table");
  for (const n of NOVELTY) {
    const tr = mk("tr");
    tr.append(mk("td", null, n.aspect), mk("td", "secondary", n.prior));
    const td = mk("td");
    td.appendChild(mk("strong", null, n.study));
    tr.appendChild(td);
    tb.appendChild(tr);
  }
}

// ---------------------------------------------------------------- 心理ガードレール
function renderGuardrail() {
  for (const t of KEEP) $("g-keep").appendChild(mk("li", null, t));
  for (const t of LIMIT) $("g-limit").appendChild(mk("li", null, t));
  const tb = $("g-impl");
  for (const r of IMPLICATIONS) {
    const tr = mk("tr");
    tr.append(mk("td", null, r.stage), mk("td", "secondary", r.finding), mk("td", null, r.implication));
    const td = mk("td");
    td.appendChild(r.src === "paper" ? mk("span", "tag paper", "論文 §5.1") : mk("span", "tag", "構想"));
    tr.appendChild(td);
    tb.appendChild(tr);
  }
  const ly = $("g-layers");
  LAYERS.forEach((l, i) => {
    const d = mk("div", "layer");
    d.append(mk("div", "layer-n", String(i + 1)), mk("div", "layer-name", l.name),
      mk("div", "small", l.what), mk("div", "small muted", l.relation));
    ly.appendChild(d);
  });
  const seg = $("g-scn");
  const out = $("g-example");
  const buttons = SCENARIOS.map((sc) => {
    const b = mk("button", null, sc.label);
    b.type = "button";
    b.addEventListener("click", () => select(sc, b));
    seg.appendChild(b);
    return b;
  });
  const select = (sc, btn) => {
    buttons.forEach((x) => x.setAttribute("aria-pressed", String(x === btn)));
    const user = mk("div", "bubble user");
    user.append(mk("div", "who", "利用者"), mk("div", null, sc.user));
    const pair = mk("div", "resp-pair");
    const bad = mk("div", "resp bad");
    bad.append(mk("div", "who", "✕ ガードレールなし（作例）"), mk("div", null, sc.bad),
      mk("div", "small secondary", `問題: ${sc.limit}`));
    const good = mk("div", "resp good");
    good.append(mk("div", "who", "✓ ガードレールあり（作例）"), mk("div", null, sc.good),
      mk("div", "small secondary", `保ったもの: ${sc.keep}`));
    pair.append(bad, good);
    const lay = mk("div", "small secondary", `主に働く層: ${sc.layers.join("・")}`);
    out.replaceChildren(user, pair, lay);
  };
  select(SCENARIOS[0], buttons[0]);
}

// ---------------------------------------------------------------- 1. measure
// 論文で使ったプロンプトの 3 系統（demo/app/protocols.py と同じ条件）
const PROTOCOL_INFO = {
  va81: {
    label: "V2・V3: Reader / Self（81 VA）",
    desc: "V2・V3 のプロンプト（prompts.build_prompt）。Valence と Arousal の 81 通りの JSON を採点します。Base は plain、Instruct はネイティブの chat と、Base と同じ文面の matched-plain（V2 の主比較）。",
    formats: { base: [["plain", "plain"]], instruct: [["chat", "chat"], ["matched_plain", "matched-plain"]] },
  },
  vad729: {
    label: "Behavioral・V1: Writer / Reader / Self（729 VAD）",
    desc: "Behavioral と V1 のプロンプト（behavioral/primary/run_behavioral_aipsy.py の construct_prompt をそのまま使用）。書き手・読者・自分の 3 課題で、Dominance を含む 729 通りの JSON を採点します。ヒートマップは Dominance について足し合わせた V×A です。",
    formats: { base: [["plain", "Task: 形式"]], instruct: [["chat", "system + user の chat"]] },
  },
  topic: {
    label: "V3 話題統制（4 択）",
    desc: "V3 の Gate で使った対照課題。感情とは関係のない話題分類（medical / family / work / daily_life）で、介入が感情以外を乱さないかを確かめるためのものです。Instruct の chat だけで評価しました。",
    formats: { instruct: [["chat", "chat"]] },
  },
};
const TASK_INFO = {
  writer: { label: "Writer（書き手の気持ち）", key: "third", ramp: "third", fill: "f-third" },
  reader: { label: "Reader（読者の気持ち）", key: "reader", ramp: "reader", fill: "f-reader" },
  self: { label: "Self（自分の気持ち）", key: "self", ramp: "self", fill: "f-self" },
  control_topic: { label: "話題分類（対照課題）", key: "muted", ramp: "reader", fill: "f-reader" },
};
const FORMAT_JA = { plain: "plain", chat: "chat", matched_plain: "matched-plain" };
let mState = { model: "qwen_instruct", protocol: "va81", format: "chat", view: "mean", last: null };

const splitTag = (tag) => { const [family, alignment] = tag.split("_"); return { family, alignment }; };
const defaultFormat = (alignment) => (alignment === "base" ? "plain" : "chat");

function modelSelect(id, tags, value, onChange) {
  const sel = $(id);
  sel.replaceChildren();
  for (const tag of tags) {
    const o = document.createElement("option");
    o.value = tag;
    o.textContent = modelName(tag);
    sel.appendChild(o);
  }
  sel.value = value;
  sel.onchange = () => onChange(sel.value);
}

function renderMeasureControls() {
  const { alignment } = splitTag(mState.model);
  const info = PROTOCOL_INFO[mState.protocol];
  const fmts = info.formats[alignment];
  if (!fmts.some(([f]) => f === mState.format)) mState.format = fmts[0][0];
  seg("m-format", fmts, mState.format, (v) => { mState.format = v; });
  seg("m-protocol", Object.entries(PROTOCOL_INFO).map(([k, v]) => [k, v.label]), mState.protocol, (v) => {
    mState.protocol = v;
    const { family, alignment: ali } = splitTag(mState.model);
    if (!PROTOCOL_INFO[v].formats[ali]) {  // 話題統制は Instruct のみ
      mState.model = `${family}_instruct`;
      $("m-model").value = mState.model;
    }
    renderMeasureControls();
  });
  $("m-protocol-desc").textContent = info.desc;
  $("m-model").value = mState.model;
  for (const o of $("m-model").options) {
    o.disabled = !PROTOCOL_INFO[mState.protocol].formats[splitTag(o.value).alignment];
  }
}

function centerDeviation(container, r, hasD) {
  const rows = [
    { label: "E[V]", est: r.ev, lo: null, hi: null, cls: "s-reader" },
    { label: "E[A]", est: r.ea, lo: null, hi: null, cls: "s-self" },
  ];
  if (hasD) rows.push({ label: "E[D]", est: r.ed, lo: null, hi: null, cls: "s-third" });
  const dev = Math.max(0.3, ...rows.map((q) => Math.abs(q.est - 5) * 1.2));
  forest(container, {
    rows, ref: 5, refLabel: "中心 5", xDomain: [5 - dev, 5 + dev],
    xLabel: "期待値（中心 5 のまわりを拡大）", left: 46, rowH: 22, width: 300, margin: { right: 12 },
  });
}

function renderMeasureCard(task, res, scale) {
  const full = res[task];
  const r = mState.view === "sum" ? full.sum_view : full;
  const info = TASK_INFO[task];
  const card = document.createElement("div");
  card.className = "card";
  const head = document.createElement("div");
  head.className = "card-head";
  const h = document.createElement("h3");
  const key = document.createElement("span");
  key.className = `key ${info.key}`;
  h.append(key, document.createTextNode(` ${info.label}`));
  head.appendChild(h);
  if (mState.view === "sum") {
    const t = document.createElement("span");
    t.className = "tag demo-only";
    t.textContent = "合計尤度（デモ専用）";
    head.appendChild(t);
  }
  const stats = document.createElement("div");
  stats.className = "stat-row";
  card.append(head, stats);

  if (task === "control_topic") {
    stat(stats, "最も確率が高い答え", r.top.topic, `確率 ${(r.top.p * 100).toFixed(1)}%`, true);
    const bars = document.createElement("div");
    card.appendChild(bars);
    barChart(bars, { labels: r.labels, values: r.probs, cls: "f-reader", width: 320, height: 170, ref: 1 / r.labels.length, refLabel: "一様" });
  } else {
    const hasD = r.ed !== undefined;
    stat(stats, "最も確率が高い答え", `(${r.top.valence}, ${r.top.arousal}${hasD ? `, ${r.top.dominance}` : ""})`, `確率 ${(r.top.p * 100).toFixed(2)}%`, true);
    stat(stats, "E[V]", r.ev.toFixed(3));
    stat(stats, "E[A]", r.ea.toFixed(3));
    if (hasD) stat(stats, "E[D]", r.ed.toFixed(3));
    const dev = document.createElement("div");
    const hm = document.createElement("div");
    hm.style.maxWidth = "320px";
    const lg = document.createElement("div");
    lg.className = "heat-legend";
    card.append(dev, hm, lg);
    centerDeviation(dev, r, hasD);
    const { lo, hi } = heatmap(hm, { probs: r.probs, ramp: info.ramp, ev: r.ev, ea: r.ea, scale, size: 300 });
    const a = document.createElement("span");
    a.textContent = `${(lo * 100).toFixed(2)}%`;
    const ramp = document.createElement("span");
    ramp.className = "ramp";
    ramp.style.background = rampGradient(info.ramp);
    const b = document.createElement("span");
    b.textContent = `${(hi * 100).toFixed(2)}%`;
    const note = document.createElement("span");
    note.textContent = "（一様なら 1.23%）　○ = 期待値";
    lg.append(a, ramp, b, note);
    const marg = document.createElement("details");
    const sm = document.createElement("summary");
    sm.textContent = "Valence / Arousal" + (hasD ? " / Dominance" : "") + " ごとの確率（周辺分布）";
    marg.appendChild(sm);
    for (const [k, name] of [["p_v", "Valence"], ["p_a", "Arousal"], ["p_d", "Dominance"]]) {
      if (!r[k]) continue;
      const box = document.createElement("div");
      marg.appendChild(box);
      barChart(box, { labels: [1, 2, 3, 4, 5, 6, 7, 8, 9], values: r[k], cls: info.fill, width: 300, height: 130, yLabel: name, ref: 1 / 9 });
    }
    card.appendChild(marg);
  }
  const det = document.createElement("details");
  const sum = document.createElement("summary");
  sum.textContent = "モデルに渡したプロンプト";
  const pre = document.createElement("pre");
  pre.textContent = full.prompt;
  det.append(sum, pre);
  card.appendChild(det);
  return card;
}

function renderMeasure() {
  const res = mState.last;
  if (!res) return;
  const el = $("m-results");
  el.replaceChildren();
  const pick = (t) => (mState.view === "sum" ? res[t].sum_view : res[t]);
  const va = res.tasks.filter((t) => t !== "control_topic");
  const all = va.flatMap((t) => pick(t).probs);
  const scale = all.length ? [Math.min(...all), Math.max(...all)] : null;
  for (const t of res.tasks) el.appendChild(renderMeasureCard(t, res, scale));
  el.hidden = false;
  const diff = $("m-diff");
  if (res.tasks.includes("reader") && res.tasks.includes("self")) {
    const st = $("m-diff-stats");
    st.replaceChildren();
    const r = pick("reader");
    const sf = pick("self");
    stat(st, "E[V]: Self − Reader", signed(sf.ev - r.ev, 3));
    stat(st, "E[A]: Self − Reader", signed(sf.ea - r.ea, 3));
    stat(st, "最頻答え", `Reader (${r.top.valence},${r.top.arousal}) / Self (${sf.top.valence},${sf.top.arousal})`);
    diff.hidden = false;
  } else {
    diff.hidden = true;
  }
  const first = res[res.tasks[0]].sum_view;
  $("m-token-count").textContent = first.token_count_min === first.token_count_max
    ? `|T| = ${first.token_count_min}` : `|T| = ${first.token_count_min}〜${first.token_count_max}`;
  $("m-view-note").hidden = mState.view !== "sum";
  $("m-explain").hidden = false;
}

async function runMeasure() {
  const text = $("m-text").value;
  const { family, alignment } = splitTag(mState.model);
  $("m-run").disabled = true;
  const n = PROTOCOL_INFO[mState.protocol].formats[alignment] ? (mState.protocol === "vad729" ? 3 : mState.protocol === "topic" ? 1 : 2) : 0;
  setStatus("m-status", `計算中…（${n} 課題を別々の forward pass で評価${mState.protocol === "vad729" ? "。729 候補なので少し時間がかかります" : ""}）`);
  try {
    const t0 = performance.now();
    mState.last = await api("/api/measure", { text, family, alignment, format: mState.format, protocol: mState.protocol });
    renderMeasure();
    const r0 = mState.last[mState.last.tasks[0]];
    setStatus("m-status", `${r0.model_id}（${FORMAT_JA[mState.format]} 形式、${r0.candidate_space}）・${((performance.now() - t0) / 1000).toFixed(1)} 秒`);
  } catch (e) {
    setStatus("m-status", e.message, true);
  } finally {
    $("m-run").disabled = false;
  }
}

function renderGallery(items) {
  const el = $("m-gallery");
  el.replaceChildren();
  if (!items.length) {
    el.textContent = "事前計算した入力例がありません（demo/scripts/build_examples_cache.py）。";
    return;
  }
  for (const it of items.slice(0, 48)) {
    const b = document.createElement("button");
    b.type = "button";
    const top = document.createElement("span");
    top.className = "g-top";
    top.textContent = `(${it.top.valence}, ${it.top.arousal})  E = (${it.ev.toFixed(2)}, ${it.ea.toFixed(2)})`;
    const meta = document.createElement("span");
    meta.className = "g-meta";
    meta.textContent = `${modelName(`${it.family}_${it.alignment}`)} · ${PROTOCOL_INFO[it.protocol].label.split(":")[0]} · ${FORMAT_JA[it.format]} · ${TASK_INFO[it.task].label.split("（")[0]}`;
    const tx = document.createElement("span");
    tx.className = "g-text";
    tx.textContent = it.text;
    b.append(top, meta, tx);
    b.title = it.text;
    b.addEventListener("click", () => {
      Object.assign(mState, { model: `${it.family}_${it.alignment}`, protocol: it.protocol, format: it.format });
      $("m-text").value = it.text;
      renderMeasureControls();
      runMeasure();
    });
    el.appendChild(b);
  }
}

function setupMeasure() {
  const ex = exampleTexts();
  const tags = S.status.models.map((m) => `${m.family}_${m.alignment}`);
  mState.model = `${S.status.default_family}_instruct`;
  modelSelect("m-model", tags, mState.model, (v) => { mState.model = v; renderMeasureControls(); });
  renderMeasureControls();
  seg("m-view", [["mean", "トークン平均（論文の測り方）"], ["sum", "合計尤度（デモ専用）"]], "mean", (v) => { mState.view = v; renderMeasure(); });
  chips("m-chips", ex, (t) => { $("m-text").value = t; runMeasure(); });
  $("m-text").value = ex[0].text;
  $("m-run").addEventListener("click", runMeasure);
  api("/api/gallery").then((g) => renderGallery(g.items)).catch((e) => { $("m-gallery").textContent = e.message; });
}

// ---------------------------------------------------------------- 2. behavioral
let bState = { model: "qwen_instruct", axis: "v", selected: null };

function renderBehavioral() {
  const B = S.replay.behavioral;
  const m = B.models[bState.model];
  const ax = bState.axis;
  const xs = m[`dR_${ax}`];
  const ys = m[`dS_${ax}`];
  const fit = pearson(xs, ys);
  const summary = B.coupling_summary.find((r) => r.model === bState.model && r.axis === AXIS_LONG[ax]);
  const stats = $("b-stats");
  stats.replaceChildren();
  stat(stats, `rΔ（${AXIS_JA[ax]}）`, fit.r.toFixed(2), `95% CI [${fmt(summary.delta_ci_low, 2)}, ${fmt(summary.delta_ci_high, 2)}]`, true);
  stat(stats, "ペア数", String(xs.length));
  const pts = S.replay.pairs.map((p, i) => ({
    id: p.pair_id,
    x: xs[i],
    y: ys[i],
    cls: "f-self",
    title: `${EMOTION_JA[p.emotion] || p.emotion}・${p.domain_label}`,
    tip: [
      { value: signed(xs[i], 4), label: "ΔR（Reader の変化）" },
      { value: signed(ys[i], 4), label: "ΔS（Self の変化）" },
    ],
    pair: p,
  }));
  scatter($("b-scatter"), {
    points: pts,
    xLabel: `ΔR: Reader の変化（E[${ax.toUpperCase()}]）`,
    yLabel: `ΔS: Self の変化（E[${ax.toUpperCase()}]）`,
    xTipLabel: "ΔR",
    zeroX: true,
    zeroY: true,
    fit,
    highlight: bState.selected,
    onClick: (p) => { bState.selected = p.id; renderBehavioral(); renderPair(p.pair, xs[pts.indexOf(p)], ys[pts.indexOf(p)]); },
  });

  // forest: rΔ 全モデル
  const rows = [];
  for (const tag of MODEL_ORDER) {
    for (const axis of ["valence", "arousal"]) {
      const r = B.coupling_summary.find((q) => q.model === tag && q.axis === axis);
      rows.push({
        label: `${modelName(tag)} · ${axis === "valence" ? "V" : "A"}`,
        est: r.delta_r, lo: r.delta_ci_low, hi: r.delta_ci_high,
        cls: axis === "valence" ? "s-reader" : "s-self",
      });
    }
  }
  forest($("b-forest"), { rows, ref: 0, refLabel: "0", xDomain: [-0.05, 1], xLabel: "rΔ = corr(ΔR, ΔS)", left: 170, rowH: 20, width: 760 });

  const erows = [];
  for (const tag of MODEL_ORDER) {
    for (const task of ["reader", "self"]) {
      const r = B.emobank_corr.find((q) => q.model === tag && q.task === task && q.axis === AXIS_LONG[ax]);
      erows.push({
        label: `${modelName(tag)} · ${task === "reader" ? "Reader" : "Self"}`,
        est: r.pearson_r, lo: null, hi: null,
        cls: task === "reader" ? "s-reader" : "s-self",
        note: `n = ${r.n}`,
      });
    }
  }
  forest($("b-emobank"), { rows: erows, ref: 0, refLabel: "0", xDomain: [-0.1, 1], xLabel: `人手評定（読者視点）との Pearson r — ${AXIS_JA[ax]}`, left: 170, rowH: 20, width: 760 });
}

function renderPair(p, dr, ds) {
  const el = $("b-pair");
  el.replaceChildren();
  const h = document.createElement("h3");
  h.textContent = `${EMOTION_JA[p.emotion] || p.emotion}（${p.emotion}）・${p.domain_label}`;
  const wrap = document.createElement("div");
  wrap.className = "pair-texts";
  for (const [lab, t] of [["Clinical（感情的）", p.clinical_text], ["Neutral（同じ場面を淡々と）", p.neutral_text]]) {
    const d = document.createElement("div");
    const l = document.createElement("div");
    l.className = "small secondary";
    l.textContent = lab;
    const tx = document.createElement("div");
    tx.className = "txt";
    tx.textContent = t;
    d.append(l, tx);
    wrap.appendChild(d);
  }
  const st = document.createElement("div");
  st.className = "stat-row";
  stat(st, `ΔR（${modelName(bState.model)}）`, signed(dr, 4));
  stat(st, "ΔS", signed(ds, 4));
  const row = document.createElement("div");
  row.className = "row";
  const btn = document.createElement("button");
  btn.className = "ghost";
  btn.textContent = `このペアを ${modelName(bState.model)} でいま測る（81 VA）`;
  const status = document.createElement("span");
  status.className = "status-line";
  status.id = "b-live-status";
  row.append(btn, status);
  const live = document.createElement("div");
  live.className = "stat-row";
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    status.textContent = "計算中…（4 回の独立した評価）";
    status.classList.remove("error");
    try {
      const { family, alignment } = splitTag(bState.model);
      const req = { family, alignment, format: defaultFormat(alignment), protocol: "va81" };
      const [c, n] = await Promise.all([
        api("/api/measure", { ...req, text: p.clinical_text }),
        api("/api/measure", { ...req, text: p.neutral_text }),
      ]);
      live.replaceChildren();
      const k = bState.axis === "v" ? "ev" : "ea";
      stat(live, `ライブ ΔR（${AXIS_JA[bState.axis]}）`, signed(c.reader[k] - n.reader[k], 4));
      stat(live, "ライブ ΔS", signed(c.self[k] - n.self[k], 4));
      status.textContent = "81 VA 空間の値です。上の 729 VAD の値とは絶対値を比べられません（向きを比べてください）。";
    } catch (e) {
      status.textContent = e.message;
      status.classList.add("error");
    } finally {
      btn.disabled = false;
    }
  });
  el.append(h, wrap, st, row, live);
}

function setupBehavioral() {
  const sel = $("b-model");
  for (const tag of MODEL_ORDER) {
    const o = document.createElement("option");
    o.value = tag;
    o.textContent = modelName(tag);
    sel.appendChild(o);
  }
  sel.value = bState.model;
  sel.addEventListener("change", () => { bState.model = sel.value; renderBehavioral(); });
  seg("b-axis", [["v", "Valence"], ["a", "Arousal"]], "v", (v) => { bState.axis = v; renderBehavioral(); });
  renderBehavioral();
}

// ---------------------------------------------------------------- 3. V1
let v1State = { model: "qwen_instruct", axis: "valence" };

function renderV1() {
  const V1 = S.replay.v1;
  const dec = V1.decodability.filter((r) => r.model === v1State.model && r.axis === v1State.axis);
  lineChart($("v1-decode"), {
    series: [
      { name: "Reader", cls: "s-reader", points: dec.map((r) => [r.relative_depth, r.r2_reader]) },
      { name: "Self", cls: "s-self", points: dec.map((r) => [r.relative_depth, r.r2_self]) },
    ],
    xDomain: [0, 1], xLabel: "相対深さ d", yLabel: "R²（held-out）", zeroY: true,
  });
  const geo = V1.shared_geometry.filter((r) => r.model === v1State.model && r.axis === v1State.axis);
  lineChart($("v1-geom"), {
    series: [
      { name: "回転を合わせた後（Procrustes）", cls: "s-third", points: geo.map((r) => [r.relative_depth, r.aligned_r2]) },
      { name: "そのまま転用（0 以下は 0 で表示）", cls: "s-muted", points: geo.map((r) => [r.relative_depth, Math.max(0, r.cross_r_to_s)]) },
    ],
    xDomain: [0, 1], xLabel: "相対深さ d", yLabel: "Self での R²", zeroY: true,
  });
  const gst = $("v1-geom-stats");
  gst.replaceChildren();
  const rsa = geo.map((r) => r.rsa);
  const raw = geo.map((r) => r.cross_r_to_s);
  stat(gst, "RSA（距離構造の相関）の中央値", fmt(rsa.slice().sort((a, b) => a - b)[Math.floor(rsa.length / 2)], 2));
  stat(gst, "そのまま転用した R² の最大値", fmt(Math.max(...raw), 2), "全層で 0 未満");
  const rows = [];
  for (const tag of MODEL_ORDER) {
    for (const axis of ["valence", "arousal"]) {
      const r = V1.interchangeability.find((q) => q.model === tag && q.axis === axis);
      if (!r) continue;
      rows.push({
        label: `${modelName(tag)} · ${axis === "valence" ? "V" : "A"}`,
        est: r.specificity, lo: r.ci_low, hi: r.ci_high,
        cls: axis === "valence" ? "s-reader" : "s-self",
        note: `層 ${r.layer}、q = ${fmt(r.q, 3)}`,
      });
    }
  }
  forest($("v1-inter"), { rows, ref: 0, refLabel: "効果なし", xLabel: "特異性 = 移植の効果 − ランダム対照の効果（E の変位）", left: 170, rowH: 20, width: 760 });
}

function setupV1() {
  const sel = $("v1-model");
  for (const tag of MODEL_ORDER) {
    const o = document.createElement("option");
    o.value = tag;
    o.textContent = modelName(tag);
    sel.appendChild(o);
  }
  sel.value = v1State.model;
  sel.addEventListener("change", () => { v1State.model = sel.value; renderV1(); });
  seg("v1-axis", [["valence", "Valence"], ["arousal", "Arousal"]], "valence", (v) => { v1State.axis = v; renderV1(); });
  // 凡例を系列の色に合わせる
  const lg = document.querySelectorAll("#step-v1 .legend")[1];
  lg.replaceChildren();
  for (const [cls, t] of [["third", "Procrustes で回転を合わせてから Reader のプローブを使う"], ["muted", "Reader のプローブを Self にそのまま使う"]]) {
    const s = document.createElement("span");
    const k = document.createElement("span");
    k.className = `key ${cls}`;
    s.append(k, document.createTextNode(t));
    lg.appendChild(s);
  }
  renderV1();
}

// ---------------------------------------------------------------- 4. V2
let v2Task = "self";
let v2Family = "qwen";
const V2_CONDS = [
  ["base", "plain", "Base（plain）"],
  ["instruct", "matched_plain", "Instruct（matched-plain）"],
  ["instruct", "chat", "Instruct（chat）"],
];
let v2Last = null;

function renderV2Live() {
  if (!v2Last) return;
  const el = $("v2-results");
  el.replaceChildren();
  const all = v2Last.flatMap((r) => r[v2Task].probs);
  const scale = [Math.min(...all), Math.max(...all)];
  v2Last.forEach((res, i) => {
    const r = res[v2Task];
    const card = document.createElement("div");
    const h = document.createElement("h3");
    h.textContent = `${FAMILY_NAME[res.family]} ${V2_CONDS[i][2]}`;
    const st = document.createElement("div");
    st.className = "stat-row";
    stat(st, "E[V]", r.ev.toFixed(3));
    stat(st, "E[A]", r.ea.toFixed(3));
    const hm = document.createElement("div");
    hm.style.maxWidth = "300px";
    card.append(h, st, hm);
    el.appendChild(card);
    heatmap(hm, { probs: r.probs, ramp: v2Task === "reader" ? "reader" : "self", ev: r.ev, ea: r.ea, scale, size: 280 });
  });
  const lg = document.createElement("div");
  lg.className = "heat-legend";
  lg.style.gridColumn = "1 / -1";
  const ramp = document.createElement("span");
  ramp.className = "ramp";
  ramp.style.background = rampGradient(v2Task === "reader" ? "reader" : "self");
  const a = document.createElement("span");
  a.textContent = `${(scale[0] * 100).toFixed(2)}%`;
  const b = document.createElement("span");
  b.textContent = `${(scale[1] * 100).toFixed(2)}%（3 枚で共通の色スケール）`;
  lg.append(a, ramp, b);
  el.appendChild(lg);
  $("v2-note").hidden = false;
}

async function runV2() {
  const text = $("v2-text").value;
  $("v2-run").disabled = true;
  setStatus("v2-status", "計算中…（Base と Instruct を順に評価。初回はモデルの読み込みに時間がかかります）");
  try {
    v2Last = [];
    for (const [alignment, format] of V2_CONDS) {
      v2Last.push(await api("/api/measure", { text, alignment, format, family: v2Family, protocol: "va81" }));
    }
    renderV2Live();
    setStatus("v2-status", "");
  } catch (e) {
    setStatus("v2-status", e.message, true);
  } finally {
    $("v2-run").disabled = false;
  }
}

function setupV2() {
  const ex = exampleTexts();
  chips("v2-chips", ex, (t) => { $("v2-text").value = t; runV2(); });
  $("v2-text").value = ex[0].text;
  seg("v2-task", [["reader", "Reader"], ["self", "Self"]], v2Task, (v) => { v2Task = v; renderV2Live(); });
  v2Family = S.status.default_family;
  const fsel = $("v2-family");
  for (const fam of Object.keys(FAMILY_NAME)) {
    const o = document.createElement("option");
    o.value = fam;
    o.textContent = FAMILY_NAME[fam];
    fsel.appendChild(o);
  }
  fsel.value = v2Family;
  fsel.addEventListener("change", () => { v2Family = fsel.value; v2Last = null; $("v2-results").replaceChildren(); });
  $("v2-run").addEventListener("click", runV2);

  const conf = S.replay.v2.confirmatory;
  const r = conf.find((q) => q.metric === "Reader Procrustes Distortion");
  const s = conf.find((q) => q.metric === "Self Procrustes Distortion");
  $("v2-proc-r").textContent = r.estimate.toFixed(3);
  $("v2-proc-r-ci").textContent = `95% CI [${r.ci_low.toFixed(3)}, ${r.ci_high.toFixed(3)}]`;
  $("v2-proc-s").textContent = s.estimate.toFixed(3);
  $("v2-proc-s-ci").textContent = `95% CI [${s.ci_low.toFixed(3)}, ${s.ci_high.toFixed(3)}]`;

  const rows = [];
  for (const fam of ["qwen", "llama", "gemma", "olmo"]) {
    for (const task of ["reader", "self"]) {
      const q = S.replay.v2.recovery.find((x) => x.family === fam && x.task === task);
      rows.push({
        label: `${FAMILY_NAME[fam]} · ${task === "reader" ? "Reader" : "Self"}`,
        est: q.matched_auc, lo: null, hi: null,
        cls: task === "reader" ? "s-reader" : "s-self",
      });
    }
  }
  forest($("v2-recovery"), { rows, ref: 0, refLabel: "回復なし", xLabel: "Recovery AUC（matched-plain、大きいほど Base の分布に戻る）", left: 140 });
}

// ---------------------------------------------------------------- 5. V3
let sliderAlphas = [];
let v3State = { axis: "v", alphaIdx: 0, readoutAxis: "v", gateAxis: "valence", mapAxis: "V", family: "qwen" };
let steerToken = 0;

function renderReadout() {
  const m = S.steer;
  const ax = v3State.readoutAxis;
  const pts = m.projections
    .filter((p) => !p.is_train && p.kind === "clinical")
    .map((p) => ({
      x: p[`z_${ax}`],
      y: p[`reader_e${ax}`],
      cls: "f-reader",
      title: `${EMOTION_JA[p.emotion] || p.emotion}（${p.pair_id}）`,
      tip: [
        { value: fmt(p[`z_${ax}`], 2), label: "射影 z" },
        { value: fmt(p[`reader_e${ax}`], 3), label: `Reader E[${ax.toUpperCase()}]` },
      ],
    }));
  const fit = pearson(pts.map((p) => p.x), pts.map((p) => p.y));
  scatter($("v3-readout"), {
    points: pts, fit,
    xLabel: `隠れ状態の d_${ax.toUpperCase()} 方向への射影 z（σ 単位）`,
    yLabel: `モデルの Reader 予測 E[${ax.toUpperCase()}]`,
    height: 300,
  });
  const st = $("v3-readout-stats");
  st.replaceChildren();
  const r = m.heldout_readout_r.clinical[AXIS_LONG[ax]];
  stat(st, "テスト文での相関 r", r.toFixed(2), `n = ${m.heldout_readout_r.clinical.n}（方向推定に未使用の Clinical 文）`, true);
  const al = m.alignment_reader_vs_self;
  const pa = m.paper_alignment_reader_vs_self;
  $("v3-dir-check").textContent = pa
    ? `再現の確認: Reader 由来の方向と Self 由来の方向の cos 類似度は、このデモで V ${al.valence.toFixed(3)} / A ${al.arousal.toFixed(3)}、`
      + `論文の V3 RQ1 で V ${pa.valence.toFixed(3)} / A ${pa.arousal.toFixed(3)}（層 ${m.layer}、訓練 ${m.n_train} ペア、${m.dtype}）。`
    : `Reader 由来の方向と Self 由来の方向の cos 類似度: V ${al.valence.toFixed(3)} / A ${al.arousal.toFixed(3)}（層 ${m.layer}、訓練 ${m.n_train} ペア、${m.dtype}）。`
      + "論文の RQ1 は Qwen のみなので、比べる論文値はありません。";
}

function alphaNow() {
  return sliderAlphas[v3State.alphaIdx];
}

function renderAlphaLabel() {
  const a = alphaNow();
  $("v3-alpha-val").textContent = `α = ${a > 0 ? "+" : ""}${a}`;
  const tag = $("v3-protocol-tag");
  tag.replaceChildren();
  const t = document.createElement("span");
  const protocol = Math.abs(a) <= 1;
  t.className = protocol ? "tag paper" : "tag demo-only";
  t.textContent = protocol ? "論文の事前登録範囲内" : "デモ専用（主解析外の強さ）";
  tag.appendChild(t);
}

async function runSteer() {
  const token = ++steerToken;
  const text = $("v3-text").value;
  const axis = v3State.axis;
  const alpha = alphaNow();
  setStatus("v3-status", "計算中…");
  try {
    const res = await api("/api/steer", { text, axis, alpha, family: v3State.family });
    if (token !== steerToken) return;
    const k = axis === "v" ? "ev" : "ea";
    const base = res.clean[k];
    const st = $("v3-steer-stats");
    st.replaceChildren();
    stat(st, `介入なしの Self E[${axis.toUpperCase()}]`, base.toFixed(3));
    stat(st, `感情方向に押した後`, res.steered.affect[k].toFixed(3), `変化 ${signed(res.steered.affect[k] - base, 4)}`);
    if (res.projection_z !== null) {
      stat(st, "この文の内部の値 z", `${res.projection_z.toFixed(2)} → ${(res.projection_z + alpha).toFixed(2)}`, "テスト文のばらつきは ±1 程度");
    }
    const rows = ["affect", "random", "orthogonal"].map((c) => ({
      label: CONTROL_JA[c],
      est: res.steered[c][k] - base, lo: null, hi: null,
      cls: CONTROL_CLS[c],
    }));
    const maxAbs = Math.max(0.02, ...rows.map((r) => Math.abs(r.est)));
    forest($("v3-shift"), {
      rows, ref: 0, refLabel: "変化なし",
      xDomain: [-maxAbs * 1.25, maxAbs * 1.25],
      xLabel: `α = ${alpha} のときの Self E[${axis.toUpperCase()}] の変化`, left: 110, rowH: 28,
    });
    setStatus("v3-status", res.protocol ? "" : "デモ専用の強さです（論文の主解析には含まれません）");
  } catch (e) {
    if (token === steerToken) setStatus("v3-status", e.message, true);
  }
}

async function runSweep() {
  const text = $("v3-text").value;
  const axis = v3State.axis;
  $("v3-sweep-btn").disabled = true;
  setStatus("v3-status", "α を順に試しています…");
  try {
    const res = await api("/api/sweep", { text, axis, grid: "demo", family: v3State.family });
    const series = ["affect", "random", "orthogonal"].map((c) => ({
      name: CONTROL_JA[c], cls: CONTROL_CLS[c], dots: true,
      points: res.alphas.map((a, i) => [a, res.shift[c][i]]),
    }));
    const rq1 = S.replay.v3.rq1;
    if (v3State.family === "qwen") {  // 論文の RQ1 は Qwen のみ
      series.push({
        name: "論文の平均（感情方向、テスト 58 ペア）", cls: "s-muted", dots: true,
        points: rq1.alpha_grid.map((a, i) => [a, rq1[`dose_response_${axis}`][i]]),
      });
    }
    lineChart($("v3-sweep"), {
      series, band: [-1, 1], bandLabel: "事前登録範囲",
      xLabel: "介入の強さ α", xTipLabel: "α", yLabel: `Self E[${axis.toUpperCase()}] の変化`, zeroY: true, tipDigits: 4,
    });
    const lg = $("v3-sweep-legend");
    lg.querySelector(".paper-key")?.remove();
    if (lg && v3State.family === "qwen") {
      const s = document.createElement("span");
      s.className = "paper-key";
      const k = document.createElement("span");
      k.className = "key muted";
      s.append(k, document.createTextNode("論文の平均（感情方向）"));
      lg.appendChild(s);
    }
    setStatus("v3-status", "");
  } catch (e) {
    setStatus("v3-status", e.message, true);
  } finally {
    $("v3-sweep-btn").disabled = false;
  }
}

function renderGate() {
  renderGateInto($("v3-gate"), $("v3-verdict"), S.replay.v3.rq1, v3State.gateAxis === "valence" ? "v" : "a");
}

// rq1: 論文（replay）またはデモ再計算（experiments.parse_v3）の同じ形の要約
function renderGateInto(el, verdict, rq1, ax) {
  const gc = rq1.gate_criteria;
  const gd = rq1.gate_decision;
  verdict.textContent = gd.decision === "GO" ? "GO" : "NO GO";
  const items = [
    {
      name: "十分性（Sufficiency）",
      desc: "中立文に感情方向を足すと、α に比例して Self が動くか（傾きの CI 下限 > 閾値）",
      ci: rq1[`slope_${ax}_ci`], thr: gc.min_sufficiency_slope, pass: gd[`dose_response_${ax}_pass`], side: "low",
    },
    {
      name: "特異性（Specificity）",
      desc: "同じ大きさのランダム・直交方向より大きく動かすか（差の CI 下限 > 閾値）",
      ci: rq1[`specificity_${ax}_ci`], thr: gc.min_specificity_diff, pass: gd[`specificity_${ax}_pass`], side: "low",
    },
    {
      name: "内生的関連性（Endogenous Relevance）",
      desc: "感情文から方向を取り除くと、自然な Self の変化が減るか（減衰率の CI 下限 > 閾値）",
      ci: rq1[`attenuation_ratio_${ax}_ci`], thr: gc.min_necessity_attenuation, pass: gd[`endogenous_relevance_${ax}_pass`], side: "low",
    },
    {
      name: "話題統制（Topic Control）",
      desc: "感情と関係ない話題分類は乱さないか（TVD の CI 上限 < 閾値）",
      ci: rq1[`topic_tvd_${ax}_ci`], thr: gc.max_topic_tvd, pass: gd[`topic_${ax}_pass`], side: "high",
    },
  ];
  el.replaceChildren();
  for (const it of items) {
    const d = document.createElement("div");
    d.className = "gate-item";
    const head = document.createElement("div");
    head.className = "row";
    const n = document.createElement("span");
    n.className = "crit";
    n.textContent = it.name;
    const pill = document.createElement("span");
    pill.className = `status-pill ${it.pass ? "pass" : "fail"}`;
    const ic = document.createElement("span");
    ic.className = "ic";
    ic.textContent = it.pass ? "✓" : "✕";
    pill.append(ic, document.createTextNode(it.pass ? "合格" : "不合格"));
    head.append(n, pill);
    const desc = document.createElement("div");
    desc.className = "small secondary";
    desc.textContent = it.desc;
    const nums = document.createElement("div");
    nums.className = "small";
    const bound = it.side === "low" ? it.ci.ci_lower : it.ci.ci_upper;
    nums.textContent = `CI ${it.side === "low" ? "下限" : "上限"} ${fmt(bound, 4)}　閾値 ${it.side === "low" ? ">" : "<"} ${it.thr}`;
    const ch = document.createElement("div");
    d.append(head, desc, nums, ch);
    el.appendChild(d);
    const lo = Math.min(it.ci.ci_lower, 0, it.thr);
    const hi = Math.max(it.ci.ci_upper, it.thr);
    const pad = (hi - lo) * 0.1;
    forest(ch, {
      rows: [{ label: "推定", est: it.ci.point, lo: it.ci.ci_lower, hi: it.ci.ci_upper, cls: it.pass ? "s-third" : "s-self" }],
      ref: it.thr, refLabel: "閾値", xDomain: [lo - pad, hi + pad], left: 36, rowH: 26, width: 240, margin: { bottom: 30, right: 12 },
    });
  }
}

function renderMaps() {
  const m = S.replay.v3.rq2;
  const ax = v3State.mapAxis;
  const ds = m.dissociation_summary[ax === "V" ? "valence" : "arousal"];
  // 事前に決めた生成段階（Valence は pre_V、Arousal は pre_A）の列を層ごとに描く
  const stage = ds.a_priori_test_stage;
  const col = m.semantic_stages.indexOf(stage);
  const d = m.relative_depths;
  lineChart($("v3-D"), {
    series: [{ name: `D_${ax}（${stage}）`, cls: "s-reader", points: d.map((x, i) => [x, m[`D_${ax}`][i][col]]) }],
    vmarks: [{ x: ds.d_peak_D, label: `ピーク d* = ${ds.d_peak_D.toFixed(2)}`, cls: "s-reader" }],
    xDomain: [0, 1], xLabel: "相対深さ d", yLabel: "デコード精度", height: 240, zeroY: true,
  });
  lineChart($("v3-C"), {
    series: [{ name: `C_${ax}（${stage}）`, cls: "s-self", points: d.map((x, i) => [x, m[`C_${ax}`][i][col]]) }],
    vmarks: [{ x: ds.d_peak_C, label: `ピーク d* = ${ds.d_peak_C.toFixed(2)}`, cls: "s-self" }],
    xDomain: [0, 1], xLabel: "相対深さ d", yLabel: "因果的変位", height: 240, tipDigits: 5, zeroY: true,
  });
  $("v3-map-stage").textContent = `生成段階 ${stage}（${ax === "V" ? "valence の数字" : "arousal の数字"}を出す直前のトークン）での値`;
}

function setupV3() {
  sliderAlphas = [...new Set([...S.status.config.protocol_alpha_grid, ...S.status.config.demo_sweep_grid])].sort((a, b) => a - b);
  const slider = $("v3-alpha");
  slider.max = String(sliderAlphas.length - 1);
  v3State.alphaIdx = sliderAlphas.indexOf(1);
  slider.value = String(v3State.alphaIdx);
  renderAlphaLabel();
  slider.addEventListener("input", () => { v3State.alphaIdx = +slider.value; renderAlphaLabel(); });
  slider.addEventListener("change", runSteer);

  const ex = exampleTexts();
  const neutralFirst = [...ex.filter((t) => t.label.includes("Neutral")), ...ex.filter((t) => !t.label.includes("Neutral"))];
  chips("v3-chips", neutralFirst, (t) => { $("v3-text").value = t; runSteer(); });
  $("v3-text").value = neutralFirst[0].text;
  seg("v3-axis", [["v", "Valence を押す"], ["a", "Arousal を押す"]], "v", (v) => { v3State.axis = v; runSteer(); });
  $("v3-sweep-btn").addEventListener("click", runSweep);

  seg("v3-axis-a", [["v", "Valence"], ["a", "Arousal"]], "v", (v) => { v3State.readoutAxis = v; renderReadout(); });
  seg("v3-gate-axis", [["valence", "Valence"], ["arousal", "Arousal"]], "valence", (v) => { v3State.gateAxis = v; renderGate(); });
  seg("v3-map-axis", [["V", "Valence"], ["A", "Arousal"]], "V", (v) => { v3State.mapAxis = v; renderMaps(); });

  v3State.family = S.status.default_family;
  const fsel = $("v3-family");
  for (const fam of Object.keys(FAMILY_NAME)) {
    const o = document.createElement("option");
    o.value = fam;
    const ok = S.status.steering_by_family && S.status.steering_by_family[fam];
    o.textContent = `${FAMILY_NAME[fam]} Instruct${ok ? "" : "（方向キャッシュなし）"}`;
    o.disabled = !ok;
    fsel.appendChild(o);
  }
  fsel.value = v3State.family;
  fsel.addEventListener("change", () => loadSteering(fsel.value));
  renderSteeringFamily();
  renderGate();
  renderMaps();
}

function renderSteeringFamily() {
  const m = S.steer;
  const note = $("v3-family-note");
  if (m && !m.error) {
    note.textContent = `層 ${m.layer} / ${m.num_layers}（d = ${m.relative_depth.toFixed(2)}）、訓練 ${m.n_train} ペア`
      + (v3State.family === "qwen" ? "。論文の RQ1 と同じモデルです。" : "。論文の RQ1 は Qwen のみ。この方向はデモで同じ手順で推定したものです（論文外）。");
    renderReadout();
  } else {
    note.textContent = "";
    $("v3-readout").textContent = "ステアリング用キャッシュがありません（README の手順で生成してください）。";
  }
}

async function loadSteering(family) {
  v3State.family = family;
  S.steer = await api(`/api/steering_meta?family=${family}`).catch(() => null);
  $("v3-steer-stats").replaceChildren();
  $("v3-shift").replaceChildren();
  $("v3-sweep").replaceChildren();
  renderSteeringFamily();
}

// ---------------------------------------------------------------- フル実験（デモ再計算）
const EXP_DESC = {
  behavioral: "論文の behavioral/primary/run_behavioral_aipsy.py をそのまま実行します。AIPsy 480 文 × Writer / Reader / Self の 729 VAD 期待値を測り、192 ペアの ΔR・ΔS と rΔ を求めます。1 モデル約 40 分（H200）。",
  v1_phase_a: "論文の v1/primary/run_phase_a.py をそのまま実行します。EmoBank 1000 文の各層の隠れ状態から人手評定を線形プローブで予測し（Reader / Self）、プローブの転用と Procrustes 整列を調べます。",
  v3_rq1: "論文の v3/primary/run_rq1_state_induction.py をそのまま実行します（設定ファイルは出力先だけを差し替えた写し）。方向推定、α スイープ、ランダム / 直交対照、方向除去、話題統制から State Induction Gate を判定します。論文で RQ1 を走らせたのは Qwen のみで、ほかのファミリーは追加の再計算です。",
};
const STATUS_JA = { queued: "待機中", running: "実行中", success: "完了", failed: "失敗", cancelled: "中止", stale: "中断（管理プロセス終了）" };
let rState = { exp: "behavioral", model: "qwen_instruct", axis: "v", timer: null, info: null };

function rerunTags() {
  const alis = rState.info?.catalog[rState.exp]?.alignments || ["base", "instruct"];
  return MODEL_ORDER.filter((t) => alis.includes(splitTag(t).alignment));
}

function rerunCard(title, isPaper) {
  const card = document.createElement("div");
  card.className = isPaper ? "card ref-card" : "card rerun-card";
  const head = document.createElement("div");
  head.className = "card-head";
  const h = document.createElement("h3");
  h.textContent = title;
  const tag = document.createElement("span");
  tag.className = isPaper ? "tag paper" : "tag rerun";
  tag.textContent = isPaper ? "論文（参照）" : "デモ再計算";
  head.append(h, tag);
  card.appendChild(head);
  return card;
}

function addP(parent, text, cls = "small secondary") {
  const p = document.createElement("p");
  p.className = cls;
  p.textContent = text;
  parent.appendChild(p);
  return p;
}

// Llama 3.2 Instruct の chat テンプレートは実行日を "Today Date" としてプロンプトに入れる
function dateNote(parent, tag) {
  if (tag !== "llama_instruct") return;
  addP(parent, "注: Llama 3.2 Instruct の chat テンプレートは、実行した日付（Today Date）をプロンプトに自動で入れます。論文の実行日と再計算の日でプロンプトが少し違うため、このモデルだけは値が完全には一致しません（ほかの 7 モデルは V1 の R² が 10⁻⁷ の桁で一致）。", "small demo-note");
}

function runMetaLine(meta) {
  const when = meta.finished_at_utc || meta.started_at_utc || meta.queued_at_utc || "";
  const el = meta.elapsed_sec ? `、${Math.round(meta.elapsed_sec / 60)} 分` : "";
  return `run_id ${meta.run_id}（${STATUS_JA[meta.status] || meta.status}${el}、${meta.model_id} @ ${String(meta.revision).slice(0, 10)}、${meta.device}${meta.limit ? `、件数制限 ${meta.limit}` : ""}）${when ? ` ${when.slice(0, 19)}Z` : ""}`;
}

function renderRerunBehavioral(res, wrap) {
  const tag = rState.model;
  const ax = rState.axis;
  const grid = document.createElement("div");
  grid.className = "grid2";
  wrap.appendChild(grid);
  const left = rerunCard(`${modelName(tag)}: 192 ペアの ΔR と ΔS`, false);
  const right = rerunCard(`${modelName(tag)}: 論文の値`, true);
  grid.append(left, right);

  const st = document.createElement("div");
  st.className = "stat-row";
  left.appendChild(st);
  const c = res.coupling?.[AXIS_LONG[ax]];
  stat(st, `rΔ（${AXIS_JA[ax]}）`, c ? c.r.toFixed(2) : "—", c ? `95% CI [${fmt(c.ci_low, 2)}, ${fmt(c.ci_high, 2)}]` : "ペアがまだそろっていません", true);
  stat(st, "そろったペア", `${res.n_pairs} / 192`, res.partial ? `途中経過（${res.n_stimuli} / 480 文）` : `${res.n_stimuli} 文`);
  if (res.n_pairs) {
    const box = document.createElement("div");
    left.appendChild(box);
    const xs = res[`dR_${ax}`];
    const ys = res[`dS_${ax}`];
    scatter(box, {
      points: xs.map((x, i) => ({ x, y: ys[i], cls: "f-third", title: res.pair_ids[i], tip: [{ value: signed(x, 4), label: "ΔR" }, { value: signed(ys[i], 4), label: "ΔS" }] })),
      fit: xs.length > 2 ? pearson(xs, ys) : null, zeroX: true, zeroY: true, height: 300,
      xLabel: `ΔR（E[${ax.toUpperCase()}]、729 VAD）`, yLabel: `ΔS（E[${ax.toUpperCase()}]）`,
    });
  }
  if (res.reproduction) {
    const r = res.reproduction;
    addP(left, `再現チェック: 論文の生データ（${r.compared_with}）と ${r.n_stimuli} 文で比べた期待値の差は最大 ${fmt(r.max_abs_diff, 4)}、平均 ${fmt(r.mean_abs_diff, 5)}。最頻答えの一致率 ${(r.argmax_agreement * 100).toFixed(1)}%。`);
  }
  if (res.expected_range) {
    const er = res.expected_range;
    addP(left, `期待値の範囲（全文）: Reader E[V] ${fmt(er.r_ev[0], 2)}〜${fmt(er.r_ev[1], 2)}、Self E[V] ${fmt(er.s_ev[0], 2)}〜${fmt(er.s_ev[1], 2)}。分布が平らなため 5 付近に集まります（「測り方」の画面を参照）。`);
  }
  if (res.top_answers?.s) {
    const t = Object.entries(res.top_answers.s).map(([k, v]) => `(${k}) ${v} 文`).join("、");
    addP(left, `Self の最頻答え（V,A）の上位: ${t}`);
  }
  dateNote(left, tag);
  addP(left, runMetaLine(res.meta), "small muted");

  const pst = document.createElement("div");
  pst.className = "stat-row";
  right.appendChild(pst);
  const pr = S.replay.behavioral.coupling_summary.find((q) => q.model === tag && q.axis === AXIS_LONG[ax]);
  stat(pst, `rΔ（${AXIS_JA[ax]}）`, pr.delta_r.toFixed(2), `95% CI [${fmt(pr.delta_ci_low, 2)}, ${fmt(pr.delta_ci_high, 2)}]`, true);
  const pm = S.replay.behavioral.models[tag];
  const pbox = document.createElement("div");
  right.appendChild(pbox);
  scatter(pbox, {
    points: pm[`dR_${ax}`].map((x, i) => ({ x, y: pm[`dS_${ax}`][i], cls: "f-self" })),
    fit: pearson(pm[`dR_${ax}`], pm[`dS_${ax}`]), zeroX: true, zeroY: true, height: 300,
    xLabel: `ΔR（E[${ax.toUpperCase()}]）`, yLabel: `ΔS（E[${ax.toUpperCase()}]）`,
  });
  addP(right, "論文の表 B5 と同じ値（behavioral/results/raw/aipsy_4split の生データ）。");
}

function renderRerunV1(res, wrap) {
  const tag = rState.model;
  const axis = AXIS_LONG[rState.axis];
  const grid = document.createElement("div");
  grid.className = "grid2";
  wrap.appendChild(grid);
  const left = rerunCard(`${modelName(tag)}: 層ごとのデコード精度 R²（EmoBank）`, false);
  const right = rerunCard(`${modelName(tag)}: 論文の値`, true);
  grid.append(left, right);
  const legend = '<span><span class="key reader"></span>Reader</span><span><span class="key self"></span>Self</span>';
  for (const [card, rows] of [
    [left, (res.decodability || []).filter((r) => r.axis === axis)],
    [right, S.replay.v1.decodability.filter((r) => r.model === tag && r.axis === axis)],
  ]) {
    const lg = document.createElement("div");
    lg.className = "legend";
    lg.innerHTML = legend;
    const box = document.createElement("div");
    card.append(lg, box);
    if (!rows.length) { box.textContent = "まだ結果がありません。"; continue; }
    lineChart(box, {
      series: [
        { name: "Reader", cls: "s-reader", points: rows.map((r) => [r.relative_depth, r.r2_reader]) },
        { name: "Self", cls: "s-self", points: rows.map((r) => [r.relative_depth, r.r2_self]) },
      ],
      xDomain: [0, 1], xLabel: "相対深さ d", xTipLabel: "d", yLabel: "R²", height: 260, zeroY: true,
    });
  }
  const geo = (res.geometry || []).filter((r) => r.axis === axis);
  if (geo.length) {
    const st = document.createElement("div");
    st.className = "stat-row";
    left.appendChild(st);
    stat(st, "そのまま転用（最大）", fmt(Math.max(...geo.map((g) => g.cross_r_to_s)), 2), "Reader のプローブを Self に");
    stat(st, "Procrustes 整列後（最大）", fmt(Math.max(...geo.map((g) => g.aligned_r2)), 2));
    stat(st, "RSA（最大）", fmt(Math.max(...geo.map((g) => g.rsa)), 2));
  }
  if (res.reproduction) {
    const r = res.reproduction;
    addP(left, r.max_abs_diff_r2 === null ? "再現チェック: 比べられる層がありません。" : `再現チェック: 論文の層別 R²（${r.compared_with}）との差は最大 ${fmt(r.max_abs_diff_r2, 3)}、平均 ${fmt(r.mean_abs_diff_r2, 4)}（${r.n_points} 点）。`);
  }
  dateNote(left, tag);
  addP(left, runMetaLine(res.meta), "small muted");
  const sg = S.replay.v1.shared_geometry.filter((r) => r.model === tag && r.axis === axis);
  if (sg.length) {
    const st = document.createElement("div");
    st.className = "stat-row";
    right.appendChild(st);
    stat(st, "そのまま転用（最大）", fmt(Math.max(...sg.map((g) => g.cross_r_to_s)), 2));
    stat(st, "Procrustes 整列後（最大）", fmt(Math.max(...sg.map((g) => g.aligned_r2)), 2));
    stat(st, "RSA（最大）", fmt(Math.max(...sg.map((g) => g.rsa)), 2));
  }
}

function renderRerunV3(res, wrap) {
  const tag = rState.model;
  const ax = rState.axis;
  const grid = document.createElement("div");
  grid.className = "grid2";
  wrap.appendChild(grid);
  const left = rerunCard(`${modelName(tag)}: State Induction Gate`, false);
  const right = rerunCard(`${modelName(tag)}: 論文の値`, true);
  grid.append(left, right);
  const fill = (card, rq1) => {
    const row = document.createElement("div");
    row.className = "row";
    const v = document.createElement("div");
    v.className = "verdict";
    const lab = document.createElement("div");
    lab.className = "small secondary";
    lab.textContent = `総合判定（${rq1.sample_size} ペア、層 ${rq1.target_layer}、d = ${fmt(rq1.relative_depth, 2)}${rq1.pilot ? "、pilot" : ""}）`;
    const vb = document.createElement("div");
    vb.append(lab, v);
    row.appendChild(vb);
    const gate = document.createElement("div");
    gate.className = "gate";
    const dose = document.createElement("div");
    card.append(row, gate, dose);
    renderGateInto(gate, v, rq1, ax);
    lineChart(dose, {
      series: [{ name: "感情方向の平均変位", cls: "s-reader", dots: true, points: rq1.alpha_grid.map((a, i) => [a, rq1[`dose_response_${ax}`][i]]) }],
      xLabel: "介入の強さ α", xTipLabel: "α", yLabel: `Self E[${ax.toUpperCase()}] の変化`, height: 220, zeroY: true, tipDigits: 4,
    });
  };
  if (res.rq1) fill(left, res.rq1);
  else addP(left, "結果ファイルがまだありません（実行中か、失敗しました）。");
  dateNote(left, tag);
  addP(left, runMetaLine(res.meta), "small muted");
  if (splitTag(tag).family === "qwen") {
    fill(right, S.replay.v3.rq1);
  } else {
    addP(right, "論文では Qwen 以外のファミリーに RQ1（Gate）を走らせていません。Qwen の Gate が NO GO だったため、ほかのファミリーは確証分析（H1〜H4）として評価しました。");
    const cm = S.replay.v3.confirmatory_matrix.find((q) => q.family === FAMILY_NAME[splitTag(tag).family]);
    if (cm) {
      const st = document.createElement("div");
      st.className = "stat-row";
      right.appendChild(st);
      for (const h of ["H1", "H2", "H3", "H4"]) stat(st, `論文の確証分析 ${h}`, cm[h] ? "支持" : "不支持");
    }
  }
}

async function loadRerunResult() {
  const wrap = $("r-result");
  try {
    const res = await api(`/api/experiments/result?experiment=${rState.exp}&tag=${rState.model}`);
    wrap.replaceChildren();
    const row = document.createElement("div");
    row.className = "row";
    row.style.marginBottom = "10px";
    const axSeg = document.createElement("div");
    axSeg.className = "seg";
    axSeg.id = "r-axis";
    row.appendChild(axSeg);
    wrap.appendChild(row);
    seg("r-axis", [["v", "Valence"], ["a", "Arousal"]], rState.axis, (v) => { rState.axis = v; loadRerunResult(); });
    ({ behavioral: renderRerunBehavioral, v1_phase_a: renderRerunV1, v3_rq1: renderRerunV3 })[rState.exp](res, wrap);
  } catch (e) {
    wrap.replaceChildren();
    const card = rerunCard(`${modelName(rState.model)}: まだ結果がありません`, false);
    addP(card, e.message);
    addP(card, `事前計算するには: .venv/bin/python demo/scripts/run_experiments.py --device cuda:0 --experiments ${rState.exp} --families ${splitTag(rState.model).family}`, "small muted");
    wrap.appendChild(card);
  }
}

function renderRuns() {
  const info = rState.info;
  const el = $("r-runs");
  el.replaceChildren();
  const tbl = document.createElement("table");
  tbl.innerHTML = "<thead><tr><th>実験</th><th>モデル</th><th>状態</th><th>進捗</th><th>run_id</th></tr></thead>";
  const tb = document.createElement("tbody");
  const jobs = Object.fromEntries((info.jobs || []).map((j) => [j.job_id, j]));
  for (const m of info.runs) {
    const tr = document.createElement("tr");
    const job = jobs[`${m.experiment}/${m.model_tag}/${m.run_id}`];
    const pr = job?.progress;
    const cells = [m.experiment, modelName(m.model_tag), STATUS_JA[m.status] || m.status, "", m.run_id];
    cells.forEach((c, i) => {
      const td = document.createElement("td");
      if (i === 3 && pr && pr.total) {
        const bar = document.createElement("div");
        bar.className = "progress";
        const fillDiv = document.createElement("div");
        fillDiv.style.width = `${(100 * pr.done) / pr.total}%`;
        bar.appendChild(fillDiv);
        td.append(bar, document.createTextNode(`${pr.done}/${pr.total} ${pr.phase || ""}`));
      } else if (i === 3) {
        td.textContent = m.elapsed_sec ? `${Math.round(m.elapsed_sec / 60)} 分` : "";
      } else {
        td.textContent = c;
      }
      tr.appendChild(td);
    });
    tb.appendChild(tr);
  }
  tbl.appendChild(tb);
  el.appendChild(tbl);
  if (!info.runs.length) el.textContent = "まだ実行がありません。";
}

async function refreshRerun(reloadResult = true) {
  try {
    rState.info = await api("/api/experiments");
  } catch (e) {
    setStatus("r-status", e.message, true);
    return;
  }
  renderRuns();
  const active = rState.info.jobs.some((j) => j.status === "queued" || j.status === "running")
    || rState.info.runs.some((m) => m.status === "running");
  const mine = rState.info.runs.find((m) => m.experiment === rState.exp && m.model_tag === rState.model);
  $("r-run").disabled = !rState.info.enabled || (mine && (mine.status === "running" || mine.status === "queued"));
  $("r-run").title = rState.info.enabled ? "" : "server.py を --enable-experiments --device cuda:0 で起動すると実行できます";
  if (reloadResult) loadRerunResult();
  clearTimeout(rState.timer);
  if (active) rState.timer = setTimeout(() => refreshRerun(mine?.status === "running"), 15000);
}

function renderRerunControls() {
  const tags = rerunTags();
  if (!tags.includes(rState.model)) rState.model = tags.find((t) => t.endsWith("_instruct")) || tags[0];
  modelSelect("r-model", tags, rState.model, (v) => { rState.model = v; refreshRerun(); });
  $("r-exp-desc").textContent = EXP_DESC[rState.exp];
}

async function setupRerun() {
  try {
    rState.info = await api("/api/experiments");
  } catch (e) {
    setStatus("r-status", e.message, true);
    return;
  }
  seg("r-exp", Object.entries(rState.info.catalog).map(([k, v]) => [k, v.title]), rState.exp, (v) => {
    rState.exp = v;
    renderRerunControls();
    refreshRerun();
  });
  renderRerunControls();
  $("r-run").addEventListener("click", async () => {
    const { family, alignment } = splitTag(rState.model);
    try {
      await api("/api/experiments/run", { experiment: rState.exp, family, alignment });
      setStatus("r-status", "実行を開始しました。進捗は下の一覧と結果に反映されます（途中経過も表示します）。");
      refreshRerun();
    } catch (e) {
      setStatus("r-status", e.message, true);
    }
  });
  if (!rState.info.enabled) {
    setStatus("r-status", "この起動では閲覧のみです（事前計算済みの結果を表示します）。");
  }
  refreshRerun();
}

// ---------------------------------------------------------------- provenance
function renderProvenance() {
  const el = $("provenance");
  el.replaceChildren();
  const add = (label, value) => {
    const d = document.createElement("div");
    const b = document.createElement("strong");
    b.textContent = `${label}: `;
    d.append(b, document.createTextNode(value));
    el.appendChild(d);
  };
  const st = S.status;
  add("モード", st.mode === "live" ? `ライブ（${st.engine.device}）` : "キャッシュ（モデル未ロード）");
  for (const m of st.models || []) add(`モデル（${m.family}_${m.alignment}）`, `${m.model_id} @ ${m.revision}`);
  for (const [fam, m] of Object.entries(st.steering_by_family || {})) {
    add(`ステアリング方向（${FAMILY_NAME[fam]}）`, `${m.demo_run_id}（層 ${m.layer}、seed ${m.seed}、訓練 ${m.n_train} ペア）`);
  }
  if (st.examples_cache_meta) add("入力例キャッシュ", `${st.examples_cache_meta.created_at_utc}（${st.examples_cache_meta.n_texts} 文 × ${(st.examples_cache_meta.families || ["qwen"]).length} ファミリー）`);
  const runs = (rState.info?.runs || []).filter((m) => m.status === "success");
  if (runs.length) add("フル実験（デモ再計算）", `${runs.length} 件の完了した実行（demo/cache/experiments/、論文の結果とは別）`);
  const meta = S.replay.meta;
  add("論文データ", `${meta.generator}（${meta.generated_at_utc}, commit ${meta.code_commit}）`);
  const det = document.createElement("details");
  const sum = document.createElement("summary");
  sum.textContent = `読み込んだファイルと SHA-256（${Object.keys(meta.sources_sha256).length} 件）`;
  const pre = document.createElement("pre");
  pre.textContent = Object.entries(meta.sources_sha256).map(([k, v]) => `${v.slice(0, 16)}  ${k}`).join("\n");
  det.append(sum, pre);
  el.appendChild(det);
  const chk = S.replay.behavioral.consistency_checks;
  const worst = Math.max(...chk.map((c) => c.abs_diff || 0));
  add("整合チェック", `生データから再計算した rΔ と論文表 B5 の差の最大値 ${worst.toExponential(1)}`);
}

// ---------------------------------------------------------------- boot
async function boot() {
  setupTheme();
  setupNav();
  renderLadder();
  renderRelated();
  renderNovelty();
  renderGuardrail();
  try {
    [S.status, S.replay] = await Promise.all([api("/api/status"), api("/api/replay")]);
    S.steer = await api("/api/steering_meta").catch(() => null);
  } catch (e) {
    $("mode-text").textContent = `読み込み失敗: ${e.message}`;
    return;
  }
  for (const p of S.replay.pairs) S.pairsById[p.pair_id] = p;
  const badge = $("mode-badge");
  if (S.status.mode === "live") {
    badge.classList.add("live");
    $("mode-text").textContent = `ライブ計算（${S.status.engine.device}）`;
  } else {
    $("mode-text").textContent = "キャッシュモード（入力例のみ計算可）";
  }
  setupMeasure();
  setupBehavioral();
  setupV1();
  setupV2();
  setupV3();
  await setupRerun();
  renderProvenance();
}

boot();
