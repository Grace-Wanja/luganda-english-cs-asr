// Page routing, the pages that work without a server (Overview, Errors, Results), and the check box on Try it.
// They read web/data/showcase.json, built from the saved result files by scripts/build_showcase.py.

const VIEWS = ["overview", "try", "errors", "results", "about"];
const TITLES = { overview: "Overview", try: "Try it", errors: "Errors", results: "Results", about: "About" };
const PAGE = 20;
const REDUCED = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const $ = (id) => document.getElementById(id);
function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}
const pct = (x) => `${(x * 100).toFixed(1)}%`;
const pct2 = (x) => `${(x * 100).toFixed(2)}%`; // CER is small, so keep two decimals

// ---------- routing ----------

function route() {
  const name = location.hash.replace(/^#\/?/, "").split("?")[0];
  const view = VIEWS.includes(name) ? name : "overview";
  for (const s of document.querySelectorAll("[data-view]")) s.hidden = s.dataset.view !== view;
  for (const a of document.querySelectorAll("[data-nav]")) {
    if (a.dataset.nav === view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  document.title = view === "overview" ? "Luganda-English Speech Check" : `${TITLES[view]} | Luganda-English Speech Check`;
  window.scrollTo(0, 0);
  if (view === "try") window.dispatchEvent(new Event("resize")); // the waveform needs a width once it is visible
}

// ---------- marked transcripts ----------

// Reference line: words that were wrong or missed are underlined; an optional phrase is highlighted.
function refLine(ops, phrase) {
  const words = [];
  for (const op of ops) for (const w of op.r.split(" ").filter(Boolean)) words.push({ w, bad: op.t !== "=" });
  let from = -1, to = -1;
  if (phrase) {
    const p = phrase.split(" ");
    for (let i = 0; i + p.length <= words.length; i++) {
      if (p.every((w, k) => words[i + k].w === w)) { from = i; to = i + p.length; break; }
    }
  }
  const out = el("dd");
  words.forEach((x, i) => {
    let node = el("span", x.bad ? "w ref-miss" : "", x.w);
    if (i >= from && i < to) { const m = el("mark", "en"); m.append(node); node = m; }
    out.append(node, " ");
  });
  return out;
}

// Model line: wrong words get a squiggle, missed words a dashed ghost, extra words a strike-through.
function hypLine(ops, err) {
  const out = el("dd");
  for (const op of ops) {
    if (op.t === "=") out.append(op.h, " ");
    else if (op.t === "s") { const s = el("span", "w wrong", op.h); s.title = `Reference: ${op.r}`; out.append(s, " "); }
    else if (op.t === "i") { const s = el("span", "w extra", op.h); s.title = "Not in the reference"; out.append(s, " "); }
    else { const s = el("span", "w missed", op.r); s.title = "Left out by the model"; out.append(s, " "); }
  }
  const score = el("span", "score", err === 0 ? "all words right" : `${pct(err)} wrong`);
  out.append(score);
  return out;
}

function proofLines(clip, phrase) {
  const dl = el("dl", "lines");
  dl.append(el("dt", "", "Reference"), refLine(clip.mms.ops, phrase));
  dl.append(el("dt", "", "MMS-1B-All"), hypLine(clip.mms.ops, clip.mms.err));
  dl.append(el("dt", "", "Sunbird Whisper"), hypLine(clip.whisper.ops, clip.whisper.err));
  return dl;
}

// ---------- pages ----------

function renderHero(data) {
  const box = $("hero-proof");
  const clip = data.clips.find((c) => c.id === data.featured.id);
  if (!clip) { box.replaceChildren(el("p", "proof-loading", "The example clip is not in the saved data.")); return; }
  const cap = el("figcaption");
  cap.append(`A real clip from the SALT test set (speaker ${clip.speaker}). With the marks on, the highlighted words are English. ${data.featured.note} `);
  const more = el("a", "", "See more errors");
  more.href = "#/errors";
  cap.append(more, ".");
  box.replaceChildren(proofLines(clip, data.featured.english), cap);
}

// A row of bars, drawn once, that suggests a recording. Purely decorative.
function drawHeroArt() {
  const box = $("hero-art");
  if (!box) return;
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 480 240");
  svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
  for (const r of [46, 86, 126, 166, 206]) { // soft rings, like sound spreading out
    const c = document.createElementNS(ns, "circle");
    c.setAttribute("cx", "240"); c.setAttribute("cy", "120"); c.setAttribute("r", String(r));
    svg.append(c);
  }
  for (let i = 0; i < 40; i++) {
    const h = 14 + Math.abs(Math.sin(i * 0.52) * 78 + Math.sin(i * 1.31) * 46 + Math.cos(i * 0.17) * 20);
    const r = document.createElementNS(ns, "rect");
    r.setAttribute("x", String(4 + i * 12)); r.setAttribute("width", "6"); r.setAttribute("rx", "3");
    r.setAttribute("y", String(120 - h / 2)); r.setAttribute("height", String(h));
    r.setAttribute("style", `--i:${i}`);
    if (i >= 22 && i <= 25) r.setAttribute("class", i % 2 ? "hi" : "gold"); // a short stretch stands for the switch
    svg.append(r);
  }
  box.replaceChildren(svg);
}

function renderGlance(data) {
  const byKey = Object.fromEntries(data.runs.map((r) => [r.key, r]));
  const words = byKey.mms_salt.words;
  const items = [
    [pct(byKey.mms_salt.wer), "MMS words wrong on SALT"],
    [pct(byKey.whisper_salt.wer), "Sunbird Whisper words wrong on SALT"],
    [words.toLocaleString("en"), `words in ${data.clips.length} clips, compared one by one`],
  ];
  $("glance").replaceChildren(...items.map(([fig, label]) => {
    const d = el("div", "fig");
    d.append(el("dt", "", label), el("dd", "", fig));
    return d;
  }));
  countUpWhenSeen($("glance"));
}

// The three numbers count up once, the first time they scroll into view. The final text is always the real value.
function countUpWhenSeen(box) {
  if (REDUCED || !("IntersectionObserver" in window)) return;
  const io = new IntersectionObserver((entries) => {
    if (!entries.some((e) => e.isIntersecting)) return;
    io.disconnect();
    for (const dd of box.querySelectorAll("dd")) animateCount(dd);
  }, { threshold: 0.6 });
  io.observe(box);
}

function animateCount(dd) {
  const final = dd.textContent;
  const m = final.match(/^([\d,.]+)(.*)$/);
  if (!m) return;
  const target = parseFloat(m[1].replace(/,/g, ""));
  const decimals = (m[1].split(".")[1] || "").length;
  const fmt = (v) => v.toLocaleString("en", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + m[2];
  const start = performance.now(), ms = 900;
  const tick = (now) => {
    const t = Math.min(1, (now - start) / ms);
    dd.textContent = t < 1 ? fmt(target * (1 - Math.pow(1 - t, 3))) : final;
    if (t < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function wrongKinds(c) { return { mms: c.mms.err > 0, whisper: c.whisper.err > 0 }; }
const FILTERS = {
  any: (k) => k.mms || k.whisper,
  all: () => true,
  mms: (k) => k.mms,
  whisper: (k) => k.whisper,
  "mms-only": (k) => k.mms && !k.whisper,
  "whisper-only": (k) => k.whisper && !k.mms,
  clean: (k) => !k.mms && !k.whisper,
};

function setupErrors(data) {
  let shown = PAGE, matches = [];
  const list = $("errors-list"), more = $("errors-more"), count = $("errors-count");

  function refresh(reset) {
    if (reset) shown = PAGE;
    matches = data.clips.filter((c) => FILTERS[$("errors-filter").value](wrongKinds(c)));
    if ($("errors-sort").value === "worst") {
      matches.sort((a, b) => (b.mms.err + b.whisper.err) - (a.mms.err + a.whisper.err) || a.id - b.id);
    } else {
      matches.sort((a, b) => a.id - b.id || a.speaker - b.speaker);
    }
    const slice = matches.slice(0, shown);
    list.replaceChildren(...slice.map((c) => {
      const art = el("article", "clip");
      art.append(el("h3", "", `Clip ${c.id}, speaker ${c.speaker}`), proofLines(c));
      return art;
    }));
    count.textContent = matches.length
      ? `Showing ${slice.length} of ${matches.length} clips.`
      : "No clips match this filter.";
    more.hidden = slice.length >= matches.length;
  }
  $("errors-filter").addEventListener("change", () => refresh(true));
  $("errors-sort").addEventListener("change", () => refresh(true));
  more.addEventListener("click", () => { shown += PAGE; refresh(false); });
  refresh(true);
}

function setupResults(data) {
  const max = Math.max(...data.runs.map((r) => r.wer)) * 1.15;
  const bars = $("results-bars");
  bars.replaceChildren(...data.runs.map((r, i) => {
    const row = el("div", "row-bar");
    const label = el("div", "label");
    label.append(el("strong", "", r.model), el("span", "", `${r.dataset}, ${r.clips} clips`));
    const track = el("div", "track");
    const fill = el("div", i === 2 ? "fill alt" : "fill");
    fill.style.width = `${(r.wer / max) * 100}%`;
    const value = el("span", "value", pct(r.wer));
    track.append(fill, value);
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", `${r.model} on ${r.dataset}: ${pct(r.wer)} of words wrong`);
    row.append(label, track);
    return row;
  }));
  const wrong = (key) => data.clips.filter((c) => c[key].err > 0).length;
  $("results-clips").textContent =
    `On the ${data.clips.length} SALT clips, at least one word is wrong in ${wrong("mms")} clips for MMS and ${wrong("whisper")} for Sunbird Whisper.`;
  $("results-table").tBodies[0].replaceChildren(...data.runs.map((r) => {
    const tr = el("tr");
    for (const v of [r.model, r.dataset, r.clips, r.words.toLocaleString("en"), pct(r.wer), pct2(r.cer)]) tr.append(el("td", "", String(v)));
    return tr;
  }));
}

async function loadData() {
  try {
    const res = await fetch("data/showcase.json");
    if (!res.ok) throw new Error(res.status);
    const data = await res.json();
    renderHero(data); renderGlance(data); setupErrors(data); setupResults(data);
  } catch (_) {
    const msg = "The saved results could not be loaded. Check your connection and reload the page.";
    $("hero-proof").replaceChildren(el("p", "proof-loading", msg));
    $("errors-list").replaceChildren(el("p", "error", msg));
    $("results-bars").replaceChildren(el("p", "error", msg));
  }
}

// ---------- check a live transcript against what the person said ----------

// Same rules as cs_asr.evaluate.normalize: lower case, no punctuation, apostrophes and the letter n-with-tail kept.
function words(text) {
  return String(text).toLowerCase()
    .replace(/[\u2019\u2018\u02bc`]/g, "'")
    .replace(/[^\p{L}\p{N}_\s'\u014b]/gu, " ")
    .split(/\s+/).filter(Boolean);
}

// Word-level edit alignment. Returns one op per word: "=" same, "s" wrong, "d" missed (in the reference only), "i" extra (in the model only).
function align(ref, hyp) {
  const n = ref.length, m = hyp.length;
  const d = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = 0; i <= n; i++) d[i][0] = i;
  for (let j = 0; j <= m; j++) d[0][j] = j;
  for (let i = 1; i <= n; i++) {
    for (let j = 1; j <= m; j++) {
      d[i][j] = Math.min(d[i - 1][j - 1] + (ref[i - 1] === hyp[j - 1] ? 0 : 1), d[i - 1][j] + 1, d[i][j - 1] + 1);
    }
  }
  const ops = [];
  let i = n, j = m;
  while (i > 0 || j > 0) {
    if (i > 0 && j > 0 && d[i][j] === d[i - 1][j - 1] + (ref[i - 1] === hyp[j - 1] ? 0 : 1)) {
      ops.push(ref[i - 1] === hyp[j - 1] ? { t: "=", r: ref[i - 1], h: hyp[j - 1] } : { t: "s", r: ref[i - 1], h: hyp[j - 1] });
      i--; j--;
    } else if (i > 0 && d[i][j] === d[i - 1][j] + 1) { ops.push({ t: "d", r: ref[i - 1], h: "" }); i--; }
    else { ops.push({ t: "i", r: "", h: hyp[j - 1] }); j--; }
  }
  return ops.reverse();
}

function setupCheck() {
  const box = $("check");
  if (!box) return;
  const heard = new Map(); // model name -> what it wrote, for the current clip
  const out = $("check-out");

  window.addEventListener("csasr:new-clip", () => { heard.clear(); out.replaceChildren(); box.hidden = true; });
  window.addEventListener("csasr:transcript", (e) => { heard.set(e.detail.label, e.detail.text); box.hidden = false; });

  $("check-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const ref = words($("check-text").value);
    if (!ref.length) { out.replaceChildren(el("p", "note", "Type the sentence you said, then press the button.")); return; }
    const runs = [...heard].map(([label, text]) => ({ label, ops: align(ref, words(text)) }));
    // A reference word is underlined if any model got it wrong, so the top line is the same for every model.
    const bad = ref.map((_, k) => runs.some((r) => {
      let idx = -1;
      for (const op of r.ops) { if (op.r) idx++; if (idx === k && op.t !== "=") return true; }
      return false;
    }));
    const refOps = ref.map((w, k) => ({ t: bad[k] ? "s" : "=", r: w, h: w }));
    const dl = el("dl", "lines");
    dl.append(el("dt", "", "You said"), refLine(refOps));
    for (const r of runs) {
      const wrong = r.ops.filter((o) => o.t !== "=").length;
      dl.append(el("dt", "", r.label), hypLine(r.ops, wrong / ref.length));
    }
    const legend = el("ul", "legend inline");
    legend.setAttribute("aria-label", "How to read the marks");
    for (const [cls, word, text] of [["wrong", "wrong", "heard differently"], ["missed", "missed", "left out"], ["extra", "extra", "not said"]]) {
      const li = el("li"); li.append(el("span", `w ${cls}`, word), ` ${text}`); legend.append(li);
    }
    out.replaceChildren(dl, legend);
  });
}

// ---------- the guided tour on the Overview ----------

function setupTour() {
  // Links to a chapter scroll the page. They must not change the address, because the address picks the page.
  for (const a of document.querySelectorAll("[data-scroll]")) {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      const target = $(a.getAttribute("href").slice(1));
      if (target) target.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "start" });
    });
  }

  const chapters = [...document.querySelectorAll(".chapter")];
  if (!("IntersectionObserver" in window)) { chapters.forEach((c) => c.classList.add("in")); return; }
  const reveal = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add("in"); reveal.unobserve(e.target); }
  }, { threshold: 0.12 });
  chapters.forEach((c) => reveal.observe(c));

  const dots = [...document.querySelectorAll("[data-dot]")];
  const here = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      for (const d of dots) d.classList.toggle("on", d.dataset.dot === e.target.id);
    }
  }, { rootMargin: "-40% 0px -50% 0px" });
  chapters.forEach((c) => here.observe(c));
}

function setupMarks() {
  const btn = $("marks-toggle"), box = $("hero-proof");
  btn.addEventListener("click", () => {
    const on = box.dataset.marks !== "on";
    box.dataset.marks = on ? "on" : "off";
    btn.setAttribute("aria-pressed", String(on));
    btn.textContent = on ? "Hide the marks" : "Mark the mistakes";
  });
}

function setupTabs() {
  const tabs = [...document.querySelectorAll('.tabs [role="tab"]')];
  const select = (tab, focus) => {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      $(t.getAttribute("aria-controls")).hidden = !on;
    }
    if (focus) tab.focus();
  };
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => select(t));
    t.addEventListener("keydown", (e) => {
      const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      select(tabs[(to + tabs.length) % tabs.length], true);
    });
  });
  for (const b of document.querySelectorAll("[data-tab-next]")) {
    b.addEventListener("click", () => select($(`tab-${b.dataset.tabNext}`), true));
  }
}

drawHeroArt();
setupTour(); setupMarks(); setupTabs(); setupCheck();
window.addEventListener("hashchange", route);
route();
loadData();
