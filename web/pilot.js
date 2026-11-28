// The pilot results, the hero sentence that switches language, and the reading-progress bar.
// The pilot numbers are summary scores only, read from data/pilot.json. No audio and no transcripts are stored here.

const $ = (id) => document.getElementById(id);
function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}
const REDUCED = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const f1 = (v) => v.toFixed(1);
const cellText = (t) => `${f1(t[0])}% (${f1(t[1])} to ${f1(t[2])})`;

// ---------- the hero sentence ----------

const SENTENCE = [["olaba", "lug"], ["otya", "lug"], ["eno", "lug"], ["literature", "eng"], ["review", "eng"], ["yange?", "lug"]];

function drawSwitch() {
  const line = document.querySelector("#hero-switch .sw-line");
  if (!line) return;
  line.replaceChildren(...SENTENCE.map(([w, lang], i) => {
    const s = el("span", `sw-word ${lang}`, w);
    s.style.setProperty("--i", String(i));
    return s;
  }));
}

function setupSwitch() {
  const fig = $("hero-switch");
  if (!fig) return;
  drawSwitch();
  const btn = $("sw-replay");
  if (btn) btn.addEventListener("click", () => {
    fig.classList.remove("play");
    void fig.offsetWidth; // restart the animation
    fig.classList.add("play");
  });
  fig.classList.add("play");
}

// ---------- light and dark ----------

function setupTheme() {
  const bar = document.querySelector(".bar-in");
  if (!bar) return;
  const btn = el("button", "theme-toggle");
  btn.type = "button";
  const sun = el("span", "sun"); sun.setAttribute("aria-hidden", "true");
  const label = el("span");
  btn.append(sun, label);
  const apply = (mode) => {
    document.documentElement.dataset.theme = mode;
    label.textContent = mode === "dark" ? "Dark" : "Light";
    btn.setAttribute("aria-label", `Colour theme: ${mode}. Switch to ${mode === "dark" ? "light" : "dark"}.`);
    try { localStorage.setItem("csasr-theme", mode); } catch (_) { /* private mode: the choice just is not kept */ }
  };
  apply(document.documentElement.dataset.theme === "light" ? "light" : "dark");
  btn.addEventListener("click", () => apply(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  bar.append(btn);
}

// ---------- reading progress ----------

function setupProgress() {
  const bar = $("progress");
  if (!bar) return;
  const update = () => {
    const h = document.documentElement.scrollHeight - window.innerHeight;
    bar.style.transform = `scaleX(${h > 0 ? Math.min(1, window.scrollY / h) : 0})`;
  };
  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("hashchange", update);
  update();
}

// ---------- pilot results ----------

function countUp(dd) {
  const final = dd.textContent;
  const m = final.match(/^([\d,.]+)(.*)$/);
  if (!m || REDUCED) return;
  const target = parseFloat(m[1].replace(/,/g, ""));
  const decimals = (m[1].split(".")[1] || "").length;
  const fmt = (v) => v.toLocaleString("en", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + m[2];
  const start = performance.now();
  const tick = (now) => {
    const t = Math.min(1, (now - start) / 1000);
    dd.textContent = t < 1 ? fmt(target * (1 - Math.pow(1 - t, 3))) : final;
    if (t < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function onceSeen(node, fn, threshold = 0.4) {
  if (REDUCED || !("IntersectionObserver" in window)) { fn(true); return; }
  const io = new IntersectionObserver((entries) => {
    if (!entries.some((e) => e.isIntersecting)) return;
    io.disconnect();
    fn(false);
  }, { threshold });
  io.observe(node);
}

function renderGlance(d) {
  const best = d.rows[0];
  const items = [
    [`${f1(best.all[0])}%`, "words wrong at best (Sunbird Whisper, auto-detect)"],
    [`${f1(d.rows[1].all[0])}%`, "when English is forced: more wrong words than spoken words"],
    [String(d.looped_total), "clips where a forced language made the model loop"],
    [d.ref_words.toLocaleString("en"), `spoken words in ${d.clips_scored} clips, checked one by one`],
  ];
  const box = $("glance-pilot");
  if (!box) return;
  box.replaceChildren(...items.map(([fig, label]) => {
    const f = el("div", "fig");
    f.append(el("dt", "", label), el("dd", "", fig));
    return f;
  }));
  onceSeen(box, (instant) => { if (!instant) box.querySelectorAll("dd").forEach(countUp); }, 0.5);
}

function renderBars(d) {
  const box = $("pilot-bars");
  if (!box) return;
  const AX = 180; // the axis runs to 180% so every bar and range fits
  const pos = (v) => `${Math.min(100, (v / AX) * 100)}%`;
  const rows = d.rows.map((r, i) => {
    const row = el("div", `row-bar pbar ${r.model}${i === 0 ? " best" : ""}`);
    const label = el("div", "label");
    label.append(el("strong", "", r.name), el("span", "", `${r.wp100} words written per 100 spoken${r.looped ? `, ${r.looped} looped clip${r.looped > 1 ? "s" : ""}` : ""}`));
    const track = el("div", "track");
    const fill = el("div", "fill");
    fill.style.setProperty("--w", pos(r.all[0]));
    const range = el("div", "range");
    range.style.left = pos(r.all[1]);
    range.style.width = `calc(${pos(r.all[2])} - ${pos(r.all[1])})`;
    const value = el("span", "value", `${f1(r.all[0])}%`);
    value.style.left = `min(calc(${pos(Math.max(r.all[0], r.all[2]))} + 0.5rem), calc(100% - 3.6rem))`;
    track.append(fill, range, value);
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", `${r.name}: ${f1(r.all[0])}% of words wrong, range ${f1(r.all[1])} to ${f1(r.all[2])}`);
    row.append(label, track);
    return row;
  });
  const mark = el("div", "hundred");
  mark.style.left = `calc(${pos(100)})`;
  mark.append(el("span", "", "100%"));
  const wrap = el("div", "pbars");
  wrap.append(...rows, mark);
  box.replaceChildren(wrap);
  onceSeen(box, (instant) => { if (instant) box.classList.add("grown"); else requestAnimationFrame(() => box.classList.add("grown")); }, 0.25);
}

function renderTable(d) {
  const body = document.querySelector("#pilot-table tbody");
  if (!body) return;
  body.replaceChildren(...d.rows.map((r, i) => {
    const tr = el("tr");
    if (i === 0) tr.className = "best";
    for (const v of [r.name, cellText(r.all), cellText(r.english), cellText(r.mixed), String(r.wp100), String(r.looped)]) tr.append(el("td", "", v));
    return tr;
  }));
  const sum = $("pilot-sum");
  if (sum) sum.textContent = `Two conversations, ${d.minutes} minutes, ${d.clips_total} clips. ${d.clips_scored} clips scored, ${d.ref_words.toLocaleString("en")} spoken words. ${d.note}`;
}

async function loadPilot() {
  try {
    const res = await fetch("data/pilot.json");
    if (!res.ok) throw new Error(res.status);
    const d = await res.json();
    renderGlance(d); renderBars(d); renderTable(d);
  } catch (_) {
    const msg = el("p", "error", "The pilot results could not be loaded. Check your connection and reload the page.");
    const box = $("pilot-bars");
    if (box) box.replaceChildren(msg);
  }
}

setupTheme();
setupSwitch();
setupProgress();
loadPilot();
