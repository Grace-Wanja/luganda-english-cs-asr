// Luganda-English transcription page. No build step, no dependencies.
// Record or upload a clip -> convert it to 16 kHz mono WAV in the browser -> POST /transcribe.

const MAX_SECONDS = 30;
// The first clip makes the service download and load a model, which can take many minutes.
const TRANSCRIBE_TIMEOUT_MS = 20 * 60 * 1000;
const SLOW_NOTICE_MS = window.__csasrSlowMs || 15000; // (the override lets a test see the notice quickly)
const RATE = 16000;
const FALLBACK_MODELS = {
  "mms": { label: "MMS-1B-All", languages: ["lug", "eng"] },
  "sunbird-whisper": { label: "Sunbird Whisper large-v3", languages: ["lug", "eng", "auto"] },
};
const LANGUAGE_NAMES = { lug: "Luganda", eng: "English", auto: "Auto-detect" };

const $ = (id) => document.getElementById(id);
const els = {
  service: $("service"), testMode: $("test-mode"), canvas: $("wave"), clock: $("clock"),
  record: $("record"), recordLabel: $("record-label"), file: $("file"), model: $("model"),
  languageNote: $("language-note"), empty: $("empty"), list: $("result-list"), error: $("error"),
  apiUrl: $("api-url"), apiSaved: $("api-saved"), form: $("connection-form"),
};

let models = FALLBACK_MODELS;
let apiBase = readApiBase();
let busy = false;
let recording = null; // { recorder, stream, ctx, chunks, timer, started, bars }

// ---------- settings ----------

function store(key, value) {
  try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch (_) { /* private mode */ }
}
function load(key) {
  try { return localStorage.getItem(key); } catch (_) { return null; }
}
function cleanUrl(v) { return (v || "").trim().replace(/\/+$/, ""); }

function readApiBase() {
  const fromQuery = new URLSearchParams(location.search).get("api");
  if (fromQuery) { store("csasr.api", cleanUrl(fromQuery)); }
  return cleanUrl(fromQuery) || cleanUrl(load("csasr.api")) || cleanUrl((window.CS_ASR_CONFIG || {}).api);
}

function selectedLanguage() { return document.querySelector('input[name="language"]:checked').value; }
function selectedModels() { return els.model.value === "both" ? Object.keys(models) : [els.model.value]; }

// ---------- service status ----------

function setService(state, text) { els.service.dataset.state = state; els.service.textContent = text; }

async function checkService(attempt = 0) {
  if (!apiBase) {
    setService("down", "Live mode is off because no transcription service is connected. The Errors and Results pages still work. To go live, add its address under Connection.");
    return false;
  }
  try {
    const res = await fetch(`${apiBase}/health`, { signal: AbortSignal.timeout(10000) });
    const health = await res.json();
    els.testMode.hidden = health.backend !== "fake";
    setService("ready", "Transcription service ready");
    try {
      const list = await (await fetch(`${apiBase}/models`)).json();
      models = Object.fromEntries(list.map((m) => [m.key, { label: m.label, languages: m.languages }]));
      renderModels();
    } catch (_) { /* keep the built-in list */ }
    return true;
  } catch (_) {
    if (attempt < 6) {
      setService("checking", "Waking up the transcription service. This can take a minute.");
      await new Promise((r) => setTimeout(r, 5000));
      return checkService(attempt + 1);
    }
    setService("down", "Cannot reach the transcription service. Check the address under Connection.");
    return false;
  }
}

function renderModels() {
  const keep = els.model.value;
  els.model.replaceChildren(
    ...Object.entries(models).map(([key, m]) => new Option(m.label, key)),
    new Option("Compare both", "both"),
  );
  els.model.value = [...els.model.options].some((o) => o.value === keep) ? keep : Object.keys(models)[0];
  updateLanguages();
}

// Disable a language setting that the chosen model cannot do (MMS has no auto-detect).
function updateLanguages() {
  const chosen = selectedModels();
  let current = selectedLanguage();
  for (const input of document.querySelectorAll('input[name="language"]')) {
    const supportedBy = chosen.filter((k) => (models[k] || {}).languages?.includes(input.value));
    input.disabled = supportedBy.length === 0;
  }
  if (document.querySelector(`input[name="language"][value="${current}"]`).disabled) {
    document.querySelector('input[name="language"]:not(:disabled)').checked = true;
    current = selectedLanguage();
  }
  const skipped = chosen.filter((k) => !(models[k] || {}).languages?.includes(current));
  els.languageNote.textContent = skipped.length
    ? `${models[skipped[0]].label} has no ${LANGUAGE_NAMES[current].toLowerCase()} setting, so it is skipped.`
    : "Tells the model which language to expect. Mixed speech is hard for both.";
}

// ---------- audio ----------

function formatClock(seconds) {
  const s = Math.floor(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

let lastPaint = { bars: [], live: false }; // so a resize or rotation redraws what is on screen

function paint(bars, live) {
  lastPaint = { bars, live };
  const c = els.canvas;
  const dpr = window.devicePixelRatio || 1;
  const w = c.clientWidth, h = c.clientHeight;
  if (c.width !== w * dpr || c.height !== h * dpr) { c.width = w * dpr; c.height = h * dpr; }
  const g = c.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, w, h);
  const style = getComputedStyle(document.documentElement);
  const color = style.getPropertyValue(live ? "--rec" : "--accent").trim();
  const muted = style.getPropertyValue("--line").trim();
  const step = 4, barW = 2, mid = h / 2;
  const count = Math.floor(w / step);
  g.fillStyle = muted;
  for (let i = 0; i < count; i++) g.fillRect(i * step, mid - 1, barW, 2); // resting line
  g.fillStyle = color;
  const shown = live ? bars.slice(-count) : resample(bars, count);
  const offset = live ? count - shown.length : 0;
  shown.forEach((v, i) => {
    const bh = Math.max(2, v * (h - 16));
    g.fillRect((offset + i) * step, mid - bh / 2, barW, bh);
  });
}

function resample(values, n) {
  if (!values.length) return [];
  const out = [];
  for (let i = 0; i < n; i++) {
    const a = Math.floor((i * values.length) / n), b = Math.max(a + 1, Math.floor(((i + 1) * values.length) / n));
    out.push(Math.max(...values.slice(a, b)));
  }
  return out;
}

function envelope(samples, n = 200) {
  const out = [], size = Math.max(1, Math.floor(samples.length / n));
  for (let i = 0; i < n; i++) {
    let peak = 0;
    for (let j = i * size; j < Math.min(samples.length, (i + 1) * size); j++) peak = Math.max(peak, Math.abs(samples[j]));
    out.push(Math.min(1, peak * 1.6));
  }
  return out;
}

function encodeWav(samples) {
  const buf = new ArrayBuffer(44 + samples.length * 2), v = new DataView(buf);
  const text = (o, s) => [...s].forEach((ch, i) => v.setUint8(o + i, ch.charCodeAt(0)));
  text(0, "RIFF"); v.setUint32(4, 36 + samples.length * 2, true); text(8, "WAVE"); text(12, "fmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, RATE, true); v.setUint32(28, RATE * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  text(36, "data"); v.setUint32(40, samples.length * 2, true);
  samples.forEach((s, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 0x7fff, true));
  return new Blob([buf], { type: "audio/wav" });
}

// Decode whatever the browser recorded or the user uploaded, resample to 16 kHz mono.
async function toWav16k(blob) {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  const ctx = new Ctx();
  try {
    const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
    const offline = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * RATE)), RATE);
    const src = offline.createBufferSource();
    src.buffer = decoded; src.connect(offline.destination); src.start();
    const samples = (await offline.startRendering()).getChannelData(0);
    return { wav: encodeWav(samples), seconds: samples.length / RATE, bars: envelope(samples) };
  } finally {
    ctx.close();
  }
}

// ---------- recording ----------

async function startRecording() {
  clearError();
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (_) {
    showError("The microphone is blocked. Allow microphone access in your browser settings, or upload a recording instead.");
    return;
  }
  const Ctx = window.AudioContext || window.webkitAudioContext;
  const ctx = new Ctx();
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 512;
  ctx.createMediaStreamSource(stream).connect(analyser);
  const data = new Uint8Array(analyser.fftSize);

  const recorder = new MediaRecorder(stream);
  const state = { recorder, stream, ctx, chunks: [], bars: [], started: performance.now(), raf: 0 };
  recorder.ondataavailable = (e) => e.data.size && state.chunks.push(e.data);
  recorder.onstop = () => finishRecording(state);
  recording = state;
  recorder.start();

  els.record.setAttribute("aria-pressed", "true");
  els.recordLabel.textContent = "Stop";
  els.file.disabled = true;

  let lastBar = 0;
  const tick = (now) => {
    const elapsed = (now - state.started) / 1000;
    els.clock.textContent = formatClock(elapsed);
    if (now - lastBar > 40) { // about 25 bars a second
      lastBar = now;
      analyser.getByteTimeDomainData(data);
      let peak = 0;
      for (const b of data) peak = Math.max(peak, Math.abs(b - 128) / 128);
      state.bars.push(Math.min(1, peak * 1.8));
      paint(state.bars, true);
    }
    if (elapsed >= MAX_SECONDS) { stopRecording(); return; }
    state.raf = requestAnimationFrame(tick);
  };
  state.raf = requestAnimationFrame(tick);
}

function stopRecording() {
  if (!recording || recording.recorder.state === "inactive") return;
  cancelAnimationFrame(recording.raf);
  recording.recorder.stop();
}

async function finishRecording(state) {
  state.stream.getTracks().forEach((t) => t.stop());
  state.ctx.close();
  recording = null;
  els.record.setAttribute("aria-pressed", "false");
  els.recordLabel.textContent = "Record";
  els.file.disabled = false;
  const blob = new Blob(state.chunks, { type: state.recorder.mimeType || "audio/webm" });
  await handleClip(blob);
}

// ---------- transcription ----------

async function handleClip(blob) {
  if (busy) return;
  clearError();
  let clip;
  try {
    clip = await toWav16k(blob);
  } catch (_) {
    showError("This browser cannot read that audio. Try another recording or another browser.");
    return;
  }
  paint(clip.bars, false);
  els.canvas.setAttribute("aria-label", `Waveform of your recording, ${Math.round(clip.seconds)} seconds long.`);
  els.clock.textContent = formatClock(clip.seconds);
  if (clip.seconds > MAX_SECONDS) {
    showError(`That clip is ${Math.round(clip.seconds)} seconds long. Keep it under ${MAX_SECONDS} seconds.`);
    return;
  }
  if (clip.seconds < 0.5) { showError("That clip is too short. Record at least a second of speech."); return; }
  await transcribe(clip);
}

async function transcribe(clip) {
  if (!apiBase) { showError("No transcription service is connected. Add its address under Connection."); return; }
  busy = true; setControls(false);
  const language = selectedLanguage();
  els.empty.hidden = true;
  els.list.replaceChildren();
  window.dispatchEvent(new CustomEvent("csasr:new-clip")); // the check box starts again for each clip

  for (const key of selectedModels()) {
    const label = (models[key] || {}).label || key;
    const card = makeCard(label);
    els.list.append(card.root);
    if (els.list.children.length === 1) { // bring the result into view on a small screen
      els.list.scrollIntoView({ block: "start",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    }
    if (!(models[key].languages || []).includes(language)) {
      card.fail(`${label} has no ${LANGUAGE_NAMES[language].toLowerCase()} setting. Pick another setting to compare.`);
      continue;
    }
    const body = new FormData();
    body.append("file", clip.wav, "clip.wav");
    body.append("model", key);
    body.append("language", language);
    try {
      const res = await fetch(`${apiBase}/transcribe`, { method: "POST", body, signal: AbortSignal.timeout(TRANSCRIBE_TIMEOUT_MS) });
      const json = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(json.detail || "The service could not transcribe this clip.");
      card.done(json);
    } catch (err) {
      card.fail(err.name === "TimeoutError" ? "Transcription took too long. The model may still be loading, so wait a minute and try again." :
                err instanceof TypeError ? "Cannot reach the transcription service." : err.message);
    }
  }
  busy = false; setControls(true);
}

function makeCard(label) { // label is also what the check box calls this model
  const root = document.createElement("article");
  root.className = "result";
  const h = document.createElement("h2"); h.textContent = label;
  const p = document.createElement("p"); p.className = "transcript pending"; p.textContent = "Transcribing...";
  root.append(h, p);
  const slow = setTimeout(() => {
    if (p.classList.contains("pending")) {
      p.textContent = "Still working. The first clip downloads and loads the model, which can take several minutes. Keep this page open.";
    }
  }, SLOW_NOTICE_MS);
  return {
    root,
    done(r) {
      clearTimeout(slow);
      p.className = "transcript"; p.textContent = r.text || "No speech was recognised.";
      window.dispatchEvent(new CustomEvent("csasr:transcript", { detail: { label, text: r.text || "" } }));
      const meta = document.createElement("p"); meta.className = "meta";
      for (const t of [`Clip length ${Number(r.audio_seconds).toFixed(1)} s`,
                       `Transcribed in ${Number(r.processing_seconds).toFixed(1)} s`]) {
        const s = document.createElement("span"); s.textContent = t; meta.append(s);
      }
      const copy = document.createElement("button");
      copy.type = "button"; copy.className = "plain"; copy.textContent = "Copy transcript";
      copy.addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(r.text); copy.textContent = "Copied"; }
        catch (_) { copy.textContent = "Copy failed"; }
        setTimeout(() => (copy.textContent = "Copy transcript"), 1800);
      });
      root.append(meta, copy);
    },
    fail(message) { clearTimeout(slow); p.className = "transcript failed"; p.textContent = message; },
  };
}

// ---------- small helpers ----------

function setControls(enabled) {
  els.record.disabled = !enabled; els.file.disabled = !enabled; els.model.disabled = !enabled;
}
function showError(m) { els.error.textContent = m; els.error.hidden = false; }
function clearError() { els.error.hidden = true; els.error.textContent = ""; }

// ---------- wiring ----------

els.record.addEventListener("click", () => (recording ? stopRecording() : startRecording()));
els.file.addEventListener("change", async () => {
  const f = els.file.files[0];
  els.file.value = "";
  if (f) await handleClip(f);
});
els.model.addEventListener("change", updateLanguages);
document.querySelectorAll('input[name="language"]').forEach((r) => r.addEventListener("change", updateLanguages));
els.apiUrl.value = apiBase;
els.form.addEventListener("submit", async (e) => {
  e.preventDefault();
  apiBase = cleanUrl(els.apiUrl.value);
  store("csasr.api", apiBase || null);
  els.apiSaved.textContent = "Saved";
  setTimeout(() => (els.apiSaved.textContent = ""), 1800);
  await checkService();
});
window.addEventListener("resize", () => paint(lastPaint.bars, lastPaint.live));

if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}

renderModels();
paint([], false);
checkService();
