// BoardCheck front end. Plain JavaScript, no build step, no libraries.
// User text is only ever set as text, never as HTML.

const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat().filter((k) => k != null && k !== false));
  return el;
}
function s(tag, props = {}) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(props)) if (v != null) el.setAttribute(k, v);
  return el;
}
async function api(path, opt = {}) {
  if (opt.json !== undefined) {
    opt.body = JSON.stringify(opt.json);
    opt.headers = { "Content-Type": "application/json" };
  }
  let r;
  try { r = await fetch("/api" + path, opt); }
  catch { throw new Error("BoardCheck has stopped running. Start it again, then reload this page."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work. Please try again.");
  return data;
}
let toastTimer;
function toast(text, { bad = false, action, run } = {}) {
  clearTimeout(toastTimer);
  const box = h("div", { class: bad ? "bad" : "" }, text);
  if (action) box.append(h("button", { onclick: () => { $("toast").replaceChildren(); run(); } }, action));
  $("toast").replaceChildren(box);
  toastTimer = setTimeout(() => $("toast").replaceChildren(), action ? 8000 : 5000);
}
const oops = (e) => toast(e.message, { bad: true });

// Icons are drawn from these paths, not fetched: the app uses no files from outside.
const ICO = {
  upload: "M12 16V4M7 9l5-5 5 5M5 20h14", find: "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9zM19 15v4M17 17h4",
  pins: "M4 9h16v6H4zM8 9V5M12 9V5M16 9V5M8 19v-4M12 19v-4M16 19v-4", undo: "M9 14L4 9l5-5M4 9h10a6 6 0 010 12h-3",
  save: "M12 4v12M7 11l5 5 5-5M5 20h14", bin: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13", left: "M15 5l-7 7 7 7", right: "M9 5l7 7-7 7",
  board: "M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4", tag: "M3 12V4h8l10 10-8 8zM7.5 8.5h.01",
  photos: "M4 8h3l2-3h6l2 3h3v11H4zM12 17a4 4 0 100-8 4 4 0 000 8z", search: "M11 18a7 7 0 100-14 7 7 0 000 14zM20 20l-4-4",
  moon: "M20 14.5A8 8 0 019.5 4a8 8 0 1010.5 10.5z", arrow: "M5 12h14M13 6l6 6-6 6",
  sun: "M12 4V2M12 22v-2M4 12H2M22 12h-2M5.6 5.6L4.2 4.2M19.8 19.8l-1.4-1.4M5.6 18.4l-1.4 1.4M19.8 4.2l-1.4 1.4M12 17a5 5 0 100-10 5 5 0 000 10z",
  ok: "M5 13l5 5L20 6", missing: "M6 6l12 12M18 6L6 18", check: "M12 5v9M12 18.5v.5", unreadable: "M5 12h14", busy: "M5 12h14" };
const ico = (name, size = 18, width = 2) => {
  const g = s("svg", { class: "ico", viewBox: "0 0 24 24", width: size, height: size, "stroke-width": width, "aria-hidden": "true" });
  g.append(s("path", { d: ICO[name] })); return g;
};

// Light or dark: the computer's own setting at first, then whatever was last picked here.
const kept = (() => { try { return localStorage.getItem("boardcheck-theme"); } catch { return null; } })();
let dark = (kept ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")) === "dark";
function showTheme() {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $("theme").replaceChildren(ico(dark ? "sun" : "moon", 20));
}
$("theme").onclick = () => { dark = !dark; try { localStorage.setItem("boardcheck-theme", dark ? "dark" : "light"); } catch { /* not kept */ } showTheme(); };
showTheme();

// ---------------------------------------------------------------- state
const S = { step: 1, board: null, parts: [], sel: null, undo: [], checks: [], open: null, part: null, stage: null };

function steps() {
  const items = [["Good board", true], ["Name parts", !!S.board], ["Check photos", !!S.board && S.parts.length > 0 && !badNames().size]];
  const at = [...$("steps").querySelectorAll("button")].indexOf(document.activeElement);  // the pills are rebuilt: keep the keyboard's place
  $("steps").replaceChildren(...items.flatMap(([t, on], i) => {
    const done = i + 1 < S.step;
    return [i > 0 && h("i", { class: i < S.step ? "done" : "" }),
      h("button", { class: done ? "done" : "", disabled: !on, "aria-current": S.step === i + 1 ? "step" : null, onclick: () => go(i + 1) },
        h("b", {}, done ? ico("ok", 15, 3.2) : String(i + 1)), t)];
  }).filter(Boolean));
  if (at >= 0) $("steps").querySelectorAll("button")[at]?.focus({ preventScroll: true });
  $("which").textContent = S.board ? S.board.name : "";
}
async function go(step) {
  const slow = setTimeout(() => document.body.classList.add("busy"), 150);
  await flush(true);
  clearTimeout(slow); document.body.classList.remove("busy");
  if (step === 3 && S.step === 2 && S.board) {  // photos must be judged against the parts on screen, never an older list
    if (badNames().size) return toast("Each part needs its own name before photos can be checked.", { bad: true });
    if (S.unsaved) return toast("The parts could not be saved, so photos can't be checked yet. Change any part to try again.", { bad: true });
  }
  S.step = step;
  if (step === 1) S.board = null;
  steps();
  ({ 1: viewStart, 2: viewName, 3: viewCheck })[step]();
  $("view").firstElementChild?.classList.add("enter");
  mark();
}
// The address keeps the board, the step and the open photo, so a reload comes back to the same place.
function mark() {
  const photo = S.step === 3 && S.open && !S.open.startsWith("busy") ? "/" + S.open : "";
  const want = S.board ? `#/${S.board.id}/${S.step}${photo}` : "#/";
  if (location.hash !== want) history.replaceState(null, "", want);
}
async function resume() {
  if (!PRACTICE.length) PRACTICE = await api("/practice").catch(() => []);
  const m = location.hash.match(/^#\/([\w-]+)\/([23])(?:\/([\w-]+))?$/);
  if (m) {
    try {
      const board = await api(`/boards/${m[1]}`);
      return await openBoard(board, m[2] === "3" && board.parts.length ? 3 : 2, m[3]);
    } catch { /* that board is gone: start again */ }
  }
  go(1);
}
$("home").onclick = () => go(1);

function dropTarget(el, take) {
  let depth = 0;
  el.addEventListener("dragenter", (e) => { e.preventDefault(); depth++; el.classList.add("over"); });
  el.addEventListener("dragover", (e) => e.preventDefault());
  el.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; el.classList.remove("over"); } });
  el.addEventListener("drop", (e) => {
    e.preventDefault(); e.stopPropagation(); depth = 0; el.classList.remove("over");
    const f = [...e.dataTransfer.files]; if (f.length) take(f);
  });
}
// A photo dropped outside a target must not make the browser leave the app.
addEventListener("dragover", (e) => e.preventDefault());
addEventListener("drop", (e) => e.preventDefault());

function picker(multiple, take) {
  const input = h("input", { type: "file", accept: "image/*,.heic,.heif", multiple, hidden: true,
    onchange: () => { const f = [...input.files]; input.value = ""; if (f.length) take(f); } });
  return input;
}

// ---------------------------------------------------------------- step 1
async function viewStart() {
  const take = async ([file]) => {
    try {
      const f = new FormData(); f.append("photo", file);
      zone.replaceChildren(h("div", { class: "spin" }), h("span", {}, "Reading the photo…"));
      await openBoard(await api("/boards", { method: "POST", body: f }), 2);
    } catch (e) { oops(e); viewStart(); }
  };
  const input = picker(false, take);
  const zone = h("div", { class: "drop" },
    h("div", { class: "glyph" }, ico("upload", 30)),
    h("strong", {}, "Drop a photo of a good board here"),
    h("button", { class: "btn main", onclick: () => input.click() }, "Choose a photo"), input,
    h("span", {}, "Every part should be fitted. JPG, PNG, WebP or HEIC."));
  dropTarget(zone, take);
  const saved = h("section", { class: "saved" });
  const tryIt = h("div", { class: "try" }, "No photo to hand?", h("button", { class: "chip", onclick: () => loadSample() }, ico("board", 16), "Try the sample board"));
  const how = [["board", "One good photo", "Every part fitted, the whole board in the frame."],
    ["tag", "Name the parts once", "Click a part, drag a box, or let the app find and name them."],
    ["photos", "Check every photo", "OK in green, or the missing parts named and marked."]];
  $("view").replaceChildren(h("div", { class: "start" }, h("div", {},
    h("div", { class: "eyebrow" }, "Step 1 of 3"),
    h("h1", {}, "Start with a ", h("em", {}, "good board")),
    h("p", { class: "lede" }, "BoardCheck compares every photo with this one and tells you which named parts are missing. You only name the parts once."),
    zone,
    h("ol", { class: "how" }, how.map(([i, t, d]) => h("li", {}, h("b", {}, ico(i, 20)), h("div", {}, h("strong", {}, t), h("span", {}, d))))),
    tryIt, saved)));
  try {
    PRACTICE = await api("/practice");
    const tint = { black: "#1d2126", blue: "#1f4fa8", purple: "#5b2a86", red: "#b3261e", white: "#f1f1ec" };
    if (PRACTICE.length) tryIt.append("Practice boards, parts already named:",
      ...PRACTICE.map((b) => h("button", { class: "chip", title: b.name, onclick: () => loadSample(b) }, h("i", { style: `background:${tint[b.id] || "#888"}` }), b.id)));
  } catch (e) { oops(e); }
  try {
    const boards = await api("/boards");
    if (boards.length) saved.append(h("h2", {}, "Saved boards"), h("div", { class: "boards" }, boards.map((b) =>
      h("div", { class: "board" },
        h("button", { onclick: async () => { try { await openBoard(await api(`/boards/${b.id}`), b.parts ? 3 : 2); } catch (e) { oops(e); } } },
          h("img", { src: `/api/boards/${b.id}/reference.jpg`, alt: "" }),
          h("div", {}, h("b", {}, b.name), h("span", {}, b.parts === 1 ? "1 part named" : `${b.parts} parts named`))),
        h("button", { class: "x", title: `Delete ${b.name}`, "aria-label": `Delete ${b.name}`, onclick: async () => {
          if (!confirm(`Delete "${b.name}" and all its checks? This cannot be undone.`)) return;
          try { await api(`/boards/${b.id}`, { method: "DELETE" }); viewStart(); } catch (e) { oops(e); }
        } }, "×")))));
  } catch (e) { oops(e); }
}
async function openBoard(board, step, open = null) {
  S.board = board; S.parts = board.parts; S.sel = null; S.undo = []; S.open = open; S.part = null; S.unsaved = false;
  S.checks = await api(`/boards/${board.id}/checks`);
  await go(step);
}
let PRACTICE = [];
async function loadSample(practice) {
  try {
    const base = practice ? `/practice/${practice.id}` : "/samples";
    const img = await (await fetch(`/api${base}/reference.jpg`)).blob();
    const { parts } = await api(`${base}/parts.json`);
    const f = new FormData(); f.append("photo", img, "reference.jpg"); f.append("name", practice ? practice.name : "Sample board");
    const b = await api("/boards", { method: "POST", body: f });
    const full = await api(`/boards/${b.id}/parts`, { method: "PUT", json: parts.map((p, i) => ({ id: "s" + i, ...p })) });
    await openBoard(full, 2);
  } catch (e) { oops(e); }
}

// ---------------------------------------------------------------- stage
class Stage {
  constructor({ edit = false, label = "" } = {}) {
    this.edit = edit; this.k = 1; this.x = 0; this.y = 0; this.shapes = []; this.on = {}; this.touched = false;
    this.img = h("img", { alt: label, draggable: false });
    this.svg = s("svg");
    this.pan = h("div", { class: "pan" }, this.img, this.svg);
    this.el = h("div", { class: "stage" + (edit ? " edit" : ""), tabIndex: 0, "aria-label": label }, this.pan,
      h("div", { class: "zoom glass", onpointerdown: (e) => e.stopPropagation() },
        h("button", { title: "Zoom out", "aria-label": "Zoom out", onclick: () => this.zoom(1 / 1.4) }, "−"),
        h("button", { onclick: () => { this.touched = false; this.fit(); } }, "Fit"),
        h("button", { title: "Zoom in", "aria-label": "Zoom in", onclick: () => this.zoom(1.4) }, "+")));
    this.el.addEventListener("pointerdown", (e) => this.down(e));
    this.svg.addEventListener("pointerover", (e) => this.on.hover?.(e.target.dataset?.id ?? null));
    this.svg.addEventListener("pointerleave", () => this.on.hover?.(null));
    this.el.addEventListener("wheel", (e) => {
      e.preventDefault(); this.touched = true;
      if (e.ctrlKey || e.metaKey) this.zoom(Math.exp(-e.deltaY * .01), e.clientX, e.clientY);
      else { this.x -= e.deltaX; this.y -= e.deltaY; this.apply(); }
    }, { passive: false });
    this.watch = new ResizeObserver(() => { if (!this.touched) this.fit(); });
    this.watch.observe(this.el);
  }
  load(url, w, hh) {
    this.w = w; this.h = hh; this.img.src = url;
    for (const el of [this.img, this.svg]) { el.style.width = w + "px"; el.style.height = hh + "px"; }
    this.svg.setAttribute("viewBox", `0 0 ${w} ${hh}`);
    this.touched = false; this.fit();
  }
  fit() {
    const r = this.el.getBoundingClientRect();
    if (!r.width || !this.w) return;
    this.k = Math.min((r.width - 24) / this.w, (r.height - 24) / this.h);
    this.x = (r.width - this.w * this.k) / 2; this.y = (r.height - this.h * this.k) / 2; this.apply();
  }
  zoom(f, cx, cy) {
    this.touched = true;
    const r = this.el.getBoundingClientRect();
    const px = (cx ?? r.left + r.width / 2) - r.left, py = (cy ?? r.top + r.height / 2) - r.top;
    const k = Math.min(12, Math.max(.05, this.k * f));
    this.x = px - (px - this.x) * k / this.k; this.y = py - (py - this.y) * k / this.k; this.k = k; this.apply();
  }
  focusOn(pts) {
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]), r = this.el.getBoundingClientRect();
    const w = Math.max(...xs) - Math.min(...xs), hh = Math.max(...ys) - Math.min(...ys);
    const fit = Math.min((r.width - 24) / this.w, (r.height - 24) / this.h);
    this.touched = true;
    this.k = Math.min(fit * 3, Math.max(fit, Math.min(r.width / (w * 4), r.height / (hh * 4))));
    this.x = r.width / 2 - (Math.min(...xs) + w / 2) * this.k; this.y = r.height / 2 - (Math.min(...ys) + hh / 2) * this.k; this.apply();
  }
  apply() { this.pan.style.transform = `translate(${this.x}px,${this.y}px) scale(${this.k})`; this.draw(); this.on.view?.(); }
  at(e) { const r = this.el.getBoundingClientRect(); return [(e.clientX - r.left - this.x) / this.k, (e.clientY - r.top - this.y) / this.k]; }
  set(shapes) { this.shapes = shapes; this.draw(); }

  draw() {
    const u = 1 / this.k, out = [], labels = [], grips = [];
    const colour = (q) => ({ part: "#ffd23f", present: "#ffffff", missing: "#ff3b30", check: "#ffb300", rubber: "#ffd23f" })[q.kind];
    const order = [...this.shapes].sort((a, b) => (a.selected ? 1 : 0) - (b.selected ? 1 : 0));
    for (const q of order) {
      const col = colour(q);
      const pts = q.pts.map((p) => p.join(",")).join(" "), quiet = q.kind === "present" && !q.selected;
      if (q.kind === "missing" && !this.edit) out.push(s("polygon", { class: "halo", points: pts, stroke: col, "stroke-opacity": 0, "stroke-width": 16 * u }));
      if (!quiet) out.push(s("polygon", { points: pts, stroke: "#000", "stroke-opacity": .55, "stroke-width": (q.kind === "missing" ? 7 : 5) * u }));
      out.push(s("polygon", { class: q.hot ? "hot" : null, points: pts, stroke: q.selected && this.edit ? "#5fa8ff" : col, "stroke-opacity": quiet ? .5 : 1,
        "stroke-width": (q.kind === "missing" ? 4 : q.hot ? 4 : quiet ? 1.5 : 2.5) * u, "stroke-dasharray": q.kind === "check" ? `${7 * u} ${5 * u}` : null,
        "data-id": q.id, style: "pointer-events:all;cursor:" + (this.edit ? "move" : "pointer") }));
      if (q.kind === "missing") {  // a cross as well as a colour
        const [a, b, c, d] = q.pts;
        for (const [m, n] of [[a, c], [b, d]]) out.push(s("line", { x1: m[0], y1: m[1], x2: n[0], y2: n[1], stroke: col, "stroke-width": 2 * u, "stroke-opacity": .8, style: "pointer-events:none" }));
      }
      if (q.name && (!quiet || q.selected)) labels.push(q);
      if (q.selected && this.edit) q.pts.forEach((p, i) => grips.push(s("rect", { x: p[0] - 6 * u, y: p[1] - 6 * u, width: 12 * u, height: 12 * u, rx: 2 * u,
        fill: "#fff", stroke: "#2340a8", "stroke-width": 2 * u, "data-id": q.id, "data-corner": i,
        style: `pointer-events:all;cursor:${i % 2 ? "nesw" : "nwse"}-resize` })));
    }
    // Names: the ones that matter first. A name that would cover another is left out
    // until the user zooms in or points at its part, so a crowded board stays readable.
    const span = (q, f) => f(...q.pts.map((p) => p[0])), rise = (q, f) => f(...q.pts.map((p) => p[1]));
    const weight = (q) => (q.selected ? 8 : 0) + (q.hot ? 4 : 0) + (q.kind === "missing" ? 2 : 0) + (q.kind === "check" ? 1 : 0);
    const area = (q) => (span(q, Math.max) - span(q, Math.min)) * (rise(q, Math.max) - rise(q, Math.min));
    const taken = [], names = [];
    for (const q of labels.sort((a, b) => weight(b) - weight(a) || area(b) - area(a))) {
      const size = (q.kind === "missing" ? 15 : 13) * u, x = span(q, Math.min), top = rise(q, Math.min);
      const inside = top < size * 1.9, w = (q.name.length * .62 + .9) * size, hh = size * 1.5, above = top - hh - 3 * u, below = rise(q, Math.max) + 3 * u;
      const hits = (at) => taken.some((r) => x < r[0] + r[2] && r[0] < x + w && at < r[1] + r[3] && r[1] < at + hh);
      let y = inside ? below : above;
      if (hits(y)) {
        if (!weight(q)) continue;
        if (!hits(inside ? above : below)) y = inside ? above : below;  // two missing neighbours: the second name goes on the other side of its box
      }
      taken.push([x, y, w, hh]);
      const t = s("text", { x: x + size * .45, y: y + size * 1.08, "font-size": size, "font-family": "ui-monospace, SF Mono, Consolas, monospace", "font-weight": 700,
        fill: q.kind === "missing" ? "#fff" : "#14202b", style: "pointer-events:none" });
      t.textContent = q.name;
      names.unshift(s("rect", { x, y, width: w, height: hh, rx: 3 * u, fill: q.selected && this.edit ? "#9cc9ff" : colour(q), style: "pointer-events:none" }), t);
    }
    this.svg.replaceChildren(...out, ...names, ...grips);  // the names that matter most are drawn last, on top
  }
  down(e) {
    if (e.target.closest(".zoom, .namer")) return;
    const id = e.target.dataset?.id, corner = e.target.dataset?.corner, start = this.at(e), sx = e.clientX, sy = e.clientY;
    const panning = e.button === 1 || e.shiftKey || !this.edit;
    if (e.button > 1) return;
    e.preventDefault(); this.el.focus({ preventScroll: true });
    const x0 = this.x, y0 = this.y;
    let moved = false;
    this.el.setPointerCapture(e.pointerId);
    const move = (m) => {
      if (!moved && Math.hypot(m.clientX - sx, m.clientY - sy) < 5) return;
      moved = true;
      if (panning) { this.touched = true; this.x = x0 + m.clientX - sx; this.y = y0 + m.clientY - sy; this.apply(); }
      else if (id) this.on.drag?.(id, corner, start, this.at(m), false);
      else this.on.rubber?.(start, this.at(m), false);
    };
    const up = (m) => {
      this.el.removeEventListener("pointermove", move); this.el.removeEventListener("pointerup", up); this.el.removeEventListener("pointercancel", up);
      if (!moved) { id ? this.on.pick?.(id) : this.edit && !panning ? this.on.point?.(start) : this.on.pick?.(null); }
      else if (!panning) id ? this.on.drag?.(id, corner, start, this.at(m), true) : this.on.rubber?.(start, this.at(m), true);
    };
    this.el.addEventListener("pointermove", move); this.el.addEventListener("pointerup", up); this.el.addEventListener("pointercancel", up);
  }
}
const corners = (b) => [[b.x, b.y], [b.x + b.w, b.y], [b.x + b.w, b.y + b.h], [b.x, b.y + b.h]];

// ---------------------------------------------------------------- step 2
let saveTimer = null, saving = Promise.resolve();
const badNames = () => {
  const seen = new Map(), bad = new Set();
  for (const p of S.parts) {
    const n = p.name.trim().toLowerCase();
    if (!n) bad.add(p.id);
    else if (seen.has(n)) { bad.add(p.id); bad.add(seen.get(n)); } else seen.set(n, p.id);
  }
  return bad;
};
function remember() { S.undo.push(JSON.stringify(S.parts)); if (S.undo.length > 60) S.undo.shift(); }
function changed() { paint(); clearTimeout(saveTimer); saveTimer = setTimeout(flush, 350); }
async function flush(retry = false) {
  if (!saveTimer && !(retry && S.unsaved)) return saving;
  clearTimeout(saveTimer); saveTimer = null;
  if (!S.board || badNames().size) return saving;
  status("Saving…");
  const id = S.board.id, body = S.parts.map(({ id, name, x, y, w, h }) => ({ id, name: name.trim(), x, y, w, h }));
  saving = saving.then(async () => {
    try {
      const b = await api(`/boards/${id}/parts`, { method: "PUT", json: body });
      if (S.board?.id !== id) return;
      for (const p of S.parts) p.visibility = b.parts.find((q) => q.id === p.id)?.visibility;
      S.unsaved = false; status("Saved on this computer"); tags();
    } catch (e) { S.unsaved = true; oops(e); status("Not saved"); }
  });
  return saving;
}
const status = (t) => { const el = $("saved"); if (el) el.textContent = t; };
function nextName() {
  const last = S.parts.at(-1)?.name.match(/^(.*?)(\d+)$/);
  if (!last) return "";
  const used = new Set(S.parts.map((p) => p.name.toLowerCase()));
  let n = +last[2] + 1;
  while (used.has((last[1] + n).toLowerCase())) n++;
  return last[1] + n;
}
function freshName(kind, used = new Set(S.parts.map((p) => p.name.trim().toLowerCase()))) {
  let n = 1;
  while (used.has(`${kind} ${n}`.toLowerCase())) n++;
  return `${kind} ${n}`;
}
let ui = {};
function viewName() {
  const st = new Stage({ edit: true, label: "Photo of the good board" });
  S.stage = st;
  ui = { hint: h("div", { class: "hint" }, "Click a part, or drag a box around it"), list: h("ul", { class: "list" }),
    next: h("button", { class: "btn main", onclick: () => go(3) }, "Check photos", ico("arrow", 18, 2.4)), count: h("span", { class: "count" }),
    find: h("button", { class: "btn small soft", onclick: findAll, title: "Box every part the app can see and name it by its kind (Resistor, Capacitor, Chip, Connector, ...). Remove any box that is not a part." }, ico("find", 17), "Find all parts"),
    pins: h("button", { class: "btn small", onclick: () => labelPins(), title: "Split the selected connector into its pins, each named by what it means" }, ico("pins", 17), "Label pins"),
    undo: h("button", { class: "btn small square", onclick: undo, title: "Undo (Ctrl+Z)", "aria-label": "Undo" }, ico("undo", 17)),
    filter: h("input", { type: "search", placeholder: "Filter parts by name", "aria-label": "Filter parts by name", oninput: () => rows() }) };
  ui.filterBox = h("div", { class: "filter", hidden: true }, ico("search", 16), ui.filter);
  const key = (k, t) => h("span", {}, h("kbd", {}, k), t);
  const keys = h("div", { class: "keys glass" }, key("Click", "a part"), key("Drag", "a box"), key("Del", "removes"), key("Shift + drag", "moves the photo"));
  st.el.append(ui.hint, keys);
  st.el.addEventListener("pointerdown", () => { keys.hidden = true; }, { once: true });  // it has been read; give the photo its corner back
  ui.head = h("header", {}, h("h2", {}, "Parts on this board", ui.count), h("div", { class: "row tools" }, ui.find, ui.pins, ui.undo), ui.filterBox);
  ui.foot = h("footer", {}, h("small", { id: "saved" }), ui.next);
  ui.side = h("aside", { class: "side" }, ui.head, ui.list, ui.foot);
  S.preview = null;
  $("view").replaceChildren(h("div", { class: "split" }, st.el, ui.side));
  st.load(`/api/boards/${S.board.id}/reference.jpg`, S.board.width, S.board.height);
  st.on.pick = (id) => { closeNamer(); S.sel = id; paint(); ui.list.querySelector(".sel")?.scrollIntoView({ block: "nearest" }); };
  st.on.hover = hover;
  st.on.rubber = (a, b, done) => {
    closeNamer();
    const box = clampBox({ x: Math.min(a[0], b[0]), y: Math.min(a[1], b[1]), w: Math.abs(a[0] - b[0]), h: Math.abs(a[1] - b[1]) });
    S.rubber = box; paint();
    if (done) { if (box.w >= 6 && box.h >= 6) { openNamer(box); guessKind(box); } else { S.rubber = null; paint(); toast("That box is too small. Drag a bigger one."); } }
  };
  let waiting = 0;
  st.on.point = async ([x, y]) => {
    closeNamer();
    if (x < 0 || y < 0 || x > S.board.width || y > S.board.height) { S.sel = null; return paint(); }
    const mine = asked;  // closeNamer moves this on, so a later click or drag makes this answer stale
    waiting++; st.el.classList.add("wait");
    try {
      await flush();
      const { box, kind } = await api(`/boards/${S.board.id}/suggest`, { method: "POST", json: { x, y } });
      if (S.stage !== st || mine !== asked) return;
      if (!box) return toast("No clear part there. Drag a box around it instead.");
      S.rubber = clampBox(box); paint(); openNamer(S.rubber, kind);
    } catch (e) { if (mine === asked) oops(e); } finally { if (!--waiting) st.el.classList.remove("wait"); }
  };
  let before = null;
  st.on.drag = (id, corner, from, to, done) => {
    const p = S.parts.find((q) => q.id === id);
    if (!p) return;
    closeNamer();
    if (!before) { remember(); before = { ...p }; S.sel = id; }
    const dx = to[0] - from[0], dy = to[1] - from[1];
    if (corner == null) { p.x = Math.min(S.board.width - before.w, Math.max(0, before.x + dx)); p.y = Math.min(S.board.height - before.h, Math.max(0, before.y + dy)); }
    else {
      let x0 = before.x, y0 = before.y, x1 = before.x + before.w, y1 = before.y + before.h;
      if (corner === "0" || corner === "3") x0 = Math.min(x1 - 6, x0 + dx); else x1 = Math.max(x0 + 6, x1 + dx);
      if (corner < 2) y0 = Math.min(y1 - 6, y0 + dy); else y1 = Math.max(y0 + 6, y1 + dy);
      Object.assign(p, clampBox({ x: x0, y: y0, w: x1 - x0, h: y1 - y0 }));
    }
    if (done) { before = null; changed(); } else paint();
  };
  st.on.view = placeNamer;
  st.el.addEventListener("keydown", (e) => {
    if (e.target !== st.el) return;
    const p = S.parts.find((q) => q.id === S.sel), n = e.shiftKey ? 10 : 1;
    const d = { ArrowLeft: [-n, 0], ArrowRight: [n, 0], ArrowUp: [0, -n], ArrowDown: [0, n] }[e.key];
    if (p && d) { e.preventDefault(); remember(); p.x = Math.min(S.board.width - p.w, Math.max(0, p.x + d[0])); p.y = Math.min(S.board.height - p.h, Math.max(0, p.y + d[1])); changed(); }
    else if (p && (e.key === "Delete" || e.key === "Backspace")) { e.preventDefault(); removePart(p.id); }
  });
  S.rubber = null; rows(); paint(); tags();
}
function undo() { if (S.undo.length) { S.parts = JSON.parse(S.undo.pop()); S.sel = null; rows(); changed(); } }
addEventListener("keydown", (e) => {
  const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName);
  if (S.step === 2 && (e.metaKey || e.ctrlKey) && e.key === "z" && !typing) { e.preventDefault(); undo(); }
  if (S.step === 3 && !typing && !e.metaKey && !e.ctrlKey && !e.altKey && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
    const next = S.checks[S.checks.findIndex((c) => c.id === S.open) + (e.key === "ArrowLeft" ? -1 : 1)];
    if (next) { e.preventDefault(); S.open = next.id; S.part = null; drawCheck(); }
  }
});
function clampBox(b) {
  const x = Math.max(0, b.x), y = Math.max(0, b.y);
  return { x, y, w: Math.max(0, Math.min(S.board.width, b.x + b.w) - x), h: Math.max(0, Math.min(S.board.height, b.y + b.h) - y) };
}
function hover(id) {
  if (S.hover === id || S.step !== 2) return;
  S.hover = id; boxes();
  for (const li of ui.list.children) li.classList.toggle("hot", li.dataset.id === id);
}
function boxes() {
  const shapes = S.parts.map((p) => ({ id: p.id, name: p.name, kind: "part", pts: corners(p), selected: p.id === S.sel, hot: p.id === S.hover && p.id !== S.sel }));
  if (S.rubber) shapes.push({ kind: "rubber", pts: corners(S.rubber) });
  const power = /^(gnd|ground|vcc|vdd|vss|vin|[0-9.]+ ?v[0-9]*)\b/i;
  if (S.preview) shapes.push(...S.preview.map((q, i) => ({ id: "preview" + i, kind: "check", pts: corners(q),
    name: i === 0 ? `1: ${q.pin}` : power.test(q.pin) || power.test(q.meaning || "") ? q.pin : "" })));
  S.stage.set(shapes);
}
function paint() {
  if (S.step !== 2) return;
  boxes();
  for (const li of ui.list.children) li.classList.toggle("sel", li.dataset.id === S.sel);
  const bad = badNames();
  for (const i of ui.list.querySelectorAll("input")) {
    const wrong = bad.has(i.dataset.id);
    i.classList.toggle("bad", wrong); i.setAttribute("aria-invalid", String(wrong)); i.title = wrong ? "This name is empty, or another part has it too" : "";
  }
  ui.next.disabled = !S.parts.length || bad.size > 0;
  ui.count.textContent = String(S.parts.length);
  ui.count.title = S.parts.length === 1 ? "1 part named" : `${S.parts.length} parts named`;
  ui.undo.disabled = !S.undo.length;
  ui.filterBox.hidden = S.parts.length < 9 && !ui.filter.value;
  if (bad.size) status("Each part needs its own name");
  ui.hint.hidden = S.parts.length > 3 || !!S.rubber;
  steps();
}
function rows() {
  const want = ui.filter.value.trim().toLowerCase();
  const shown = S.parts.map((p, i) => [p, i]).filter(([p]) => !want || p.name.toLowerCase().includes(want));
  ui.list.replaceChildren(...(shown.length ? shown.map(([p, i]) => h("li", { "data-id": p.id, onclick: () => { S.sel = p.id; paint(); }, onmouseenter: () => hover(p.id), onmouseleave: () => hover(null) },
    h("span", { class: "n" }, String(i + 1)),
    h("input", { value: p.name, maxLength: 40, "aria-label": "Part name", "data-id": p.id, onfocus: () => { remember(); S.sel = p.id; paint(); },
      oninput: (e) => { p.name = e.target.value; changed(); }, onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); } }),
    h("span", { class: "tag", hidden: true, "data-tag": p.id }),
    h("button", { class: "x", title: `Remove ${p.name}`, "aria-label": `Remove ${p.name}`, onclick: (e) => { e.stopPropagation(); removePart(p.id); } }, "×")))
    : S.parts.length ? [h("div", { class: "empty" }, "No part has a name like that.")]
    : [h("div", { class: "empty" }, "Three ways to name the parts:", h("ol", {},
        h("li", {}, h("b", {}, "Find all parts. "), "The app boxes the parts it can see and names each by what it looks like."),
        h("li", {}, h("b", {}, "Click a part. "), "A box appears around it and you type its name."),
        h("li", {}, h("b", {}, "Drag a box "), "around anything the first two miss.")))]));
}
function tags() {
  for (const t of document.querySelectorAll("[data-tag]")) {
    const v = S.parts.find((p) => p.id === t.dataset.tag)?.visibility;
    t.hidden = !v || v === "clear";
    t.textContent = v === "hard" ? "Hard to see" : "Faint";
    t.title = "This part looks a lot like the board behind it, so a missing one may be flagged for checking by eye. A tighter box can help.";
  }
}
async function findAll() {
  const st = S.stage;
  ui.find.disabled = true; closeNamer(); status("Looking for parts…");
  try {
    await flush();
    const { boxes } = await api(`/boards/${S.board.id}/find`, { method: "POST" });
    if (S.stage !== st) return;
    if (!boxes.length) { status(""); return toast(S.parts.length ? "No more parts found. Click or drag to add the rest." : "No parts found. Click a part, or drag a box around it."); }
    remember();
    const back = undoThis(), used = new Set(S.parts.map((p) => p.name.trim().toLowerCase()));
    for (const { kind, ...box } of boxes) {
      const name = freshName(kind || "Part", used);
      used.add(name.toLowerCase());
      S.parts.push({ id: "p" + Math.random().toString(36).slice(2, 10), name, ...clampBox(box) });
    }
    S.sel = null; rows(); changed(); status("Saving…");
    const typed = boxes.filter((b) => b.kind).length;
    toast(`Found ${boxes.length} parts${typed ? ` and named ${typed} by what they look like (a guess: click a name to change it)` : ""}. ` +
      "Click any box that is not a part and press Delete.", { action: "Undo", run: back });
  } catch (e) { oops(e); status(""); } finally { ui.find.disabled = false; }
}
let PINOUTS = null;
const sideBack = () => { S.preview = null; ui.side.replaceChildren(ui.head, ui.list, ui.foot); paint(); };
async function labelPins(want) {
  const p = S.parts.find((q) => q.id === S.sel);
  if (!p) return toast("Click the box around a connector first, then press Label pins.");
  closeNamer();
  let list;
  try { list = PINOUTS ??= await api("/pinouts"); } catch (e) { return oops(e); }
  const opt = (b) => h("option", { value: b.id, selected: b.id === want }, b.name);
  const taught = list.filter((b) => !b.built_in);
  const board = h("select", { "aria-label": "Board" },
    h("optgroup", { label: "Built in" }, list.filter((b) => b.built_in).map(opt)),
    taught.length && h("optgroup", { label: "Taught on this computer" }, taught.map(opt)),
    h("option", { value: "" }, "Other: teach a new board…"));
  const conn = h("select", { "aria-label": "Connector" });
  let corner = "top-left", pins = [];
  const cornerBox = h("div", { class: "corners" }, ["top-left", "top-right", "bottom-left", "bottom-right"].map((c) =>
    h("button", { type: "button", class: "btn small", "data-c": c, "aria-pressed": String(c === corner),
      onclick: () => { corner = c; for (const b of cornerBox.children) b.setAttribute("aria-pressed", String(b.dataset.c === c)); preview(); } }, c.replace("-", " "))));
  const about = h("p", { class: "muted small" }), forget = h("button", { type: "button", class: "link", hidden: true }, "Delete this taught board");
  const go = h("button", { class: "btn main", disabled: true }, "Label pins");
  const fill = () => {
    const b = list.find((x) => x.id === board.value);
    if (!b) return teachBoard(p);
    conn.replaceChildren(...b.connectors.map((c) => h("option", { value: c.id }, `${c.id}${c.name ? " · " + c.name : ""} (${c.pins.length} pins)`)));
    about.textContent = [b.note, b.sources.length ? "Source: " + b.sources.join(" · ") : ""].filter(Boolean).join(" ");
    forget.hidden = b.built_in;
    forget.onclick = async () => {
      if (!confirm(`Delete the taught board "${b.name}"? Parts already labelled keep their names.`)) return;
      try { await api(`/pinouts/${b.id}`, { method: "DELETE" }); PINOUTS = null; labelPins(); } catch (e) { oops(e); }
    };
    preview();
  };
  const preview = async () => {
    try {
      ({ pins } = await api("/pinouts/split", { method: "POST", json: { x: p.x, y: p.y, w: p.w, h: p.h, pinout: board.value, connector: conn.value, corner } }));
      S.preview = pins; go.disabled = false; go.textContent = `Label ${pins.length} pins`;
    } catch (e) { S.preview = null; go.disabled = true; oops(e); }
    paint();
  };
  const apply = () => {
    const used = new Set(S.parts.filter((q) => q.id !== p.id).map((q) => q.name.trim().toLowerCase()));
    const clash = pins.find((q) => used.has(q.name.toLowerCase()));
    if (clash) return toast(`${clash.name} is already a part on this board. Rename or remove it first.`, { bad: true });
    remember();
    const back = undoThis();
    S.parts.splice(S.parts.indexOf(p), 1, ...pins.map((q) => ({ id: "p" + Math.random().toString(36).slice(2, 10), name: q.name, x: q.x, y: q.y, w: q.w, h: q.h })));
    S.sel = null; sideBack(); rows(); changed();
    toast(`${p.name} is now ${pins.length} pins, each named by what it means.`, { action: "Undo", run: back });
  };
  board.onchange = fill; conn.onchange = preview;
  ui.side.replaceChildren(h("form", { class: "pins", onsubmit: (e) => { e.preventDefault(); apply(); } },
    h("h2", {}, `Pins of ${p.name}`),
    h("p", { class: "muted" }, "Pick the board and the connector this box is around. The box is split into pins along its long side."),
    h("label", {}, h("span", {}, "Board"), board), h("label", {}, h("span", {}, "Connector"), conn),
    h("div", {}, h("span", { class: "lbl" }, "Pin 1 is at the"), cornerBox),
    h("p", { class: "muted small" }, "On the photo, pin 1 and the power pins are labelled. If they are not where they are on the board, pick another corner."),
    about, forget,
    h("div", { class: "row" }, go, h("button", { type: "button", class: "btn", onclick: sideBack }, "Cancel"))));
  fill();
}
function teachBoard(part) {
  S.preview = null; paint();
  const name = h("input", { maxLength: 60, required: true, placeholder: "e.g. Lab kit 8085, or the interview board" });
  const conns = h("div", { class: "conns" });
  const add = () => {
    const box = h("fieldset", {},
      h("label", {}, h("span", {}, "Connector name"), h("input", { name: "id", maxLength: 16, required: true, placeholder: "e.g. J1" })),
      h("label", {}, h("span", {}, "Arrangement"), h("select", { name: "layout" },
        [["row", "One row"], ["pmod", "Two rows: 1–6 over 7–12 (Pmod)"], ["dual", "Two rows: 1 2, 3 4, … (ribbon, Raspberry Pi)"], ["loop", "Two rows: along one, back along the other"], ["dip", "A chip: down one side, back up the other"]]
          .map(([v, t]) => h("option", { value: v }, t)))),
      h("label", {}, h("span", {}, "Number of pins"), h("input", { name: "n", type: "number", min: 1, max: 120, value: 8, required: true })),
      h("label", {}, h("span", {}, "What each pin means, one per line from pin 1 (optional)"), h("textarea", { name: "meanings", rows: 4, placeholder: "GND\n3.3V\nSDA\nSCL" })),
      h("button", { type: "button", class: "link", onclick: () => box.remove() }, "Remove this connector"));
    conns.append(box);
  };
  add();
  const save = async (e) => {
    e.preventDefault();
    const connectors = [...conns.querySelectorAll("fieldset")].map((f) => {
      const id = f.querySelector("[name=id]").value.trim(), n = +f.querySelector("[name=n]").value;
      const lines = f.querySelector("[name=meanings]").value.split("\n").map((v) => v.trim());
      return { id, layout: f.querySelector("[name=layout]").value, pins: Array.from({ length: n }, (_, i) => ({ name: `${id}-${i + 1}`, meaning: lines[i] || "" })) };
    });
    try {
      const b = await api("/pinouts", { method: "POST", json: { name: name.value.trim(), connectors } });
      PINOUTS = null; toast(`${b.name} is saved on this computer and is in the board list from now on.`);
      if (part && S.parts.includes(part)) { S.sel = part.id; paint(); labelPins(b.id); } else sideBack();
    } catch (err) { oops(err); }
  };
  ui.side.replaceChildren(h("form", { class: "pins", onsubmit: save },
    h("h2", {}, "Teach a new board"),
    h("p", { class: "muted" }, "Describe its connectors once. It is saved on this computer and offered for every photo after this."),
    h("label", {}, h("span", {}, "Board name"), name), conns,
    h("button", { type: "button", class: "btn small", onclick: add }, "Add another connector"),
    h("div", { class: "row" }, h("button", { class: "btn main" }, "Save board"), h("button", { type: "button", class: "btn", onclick: sideBack }, "Cancel"))));
  name.focus();
}
// Undo offered in a message goes back to the moment before that action, even if more was done since.
function undoThis() {
  const snap = S.undo.at(-1), board = S.board;
  return () => { const i = S.undo.lastIndexOf(snap); if (i >= 0 && S.board === board && S.step === 2) { S.parts = JSON.parse(snap); S.undo.length = i; S.sel = null; rows(); changed(); } };
}
function removePart(id) {
  remember(); const p = S.parts.find((q) => q.id === id), back = undoThis();
  S.parts = S.parts.filter((q) => q.id !== id); S.sel = null; rows(); changed();
  toast(`${p.name} removed`, { action: "Undo", run: back });
}
let namer = null, asked = 0;
function openNamer(box, kind) {
  namer?.el.remove();  // never two at once
  const input = h("input", { placeholder: "Part name, e.g. R1", maxLength: 40, "aria-label": "Part name", value: kind ? freshName(kind) : nextName() });
  const err = h("div", { class: "err", hidden: true });
  const ok = () => {
    const name = input.value.trim();
    if (!name) { err.textContent = "Type a name for this part"; err.hidden = false; return input.focus(); }
    if (S.parts.some((p) => p.name.trim().toLowerCase() === name.toLowerCase())) { err.textContent = `${name} is already used`; err.hidden = false; return input.select(); }
    remember();
    const id = "p" + Math.random().toString(36).slice(2, 10);
    S.parts.push({ id, name, ...box }); S.sel = id; closeNamer(); rows(); changed();
    ui.list.lastElementChild?.scrollIntoView({ block: "nearest" }); S.stage.el.focus({ preventScroll: true });
  };
  namer = { box, input, el: h("form", { class: "namer", onsubmit: (e) => { e.preventDefault(); ok(); } }, input,
    h("button", { class: "btn main" }, "Add"), h("button", { class: "btn", type: "button", onclick: () => closeNamer() }, "Cancel"), err) };
  input.addEventListener("keydown", (e) => { e.stopPropagation(); if (e.key === "Escape") closeNamer(); });
  S.stage.el.append(namer.el); placeNamer(); input.focus(); input.select();
}
function placeNamer() {
  if (!namer) return;
  const st = S.stage, r = st.el.getBoundingClientRect(), b = namer.box, w = namer.el.offsetWidth, hh = namer.el.offsetHeight;
  let y = (b.y + b.h) * st.k + st.y + 10;
  if (y + hh > r.height - 34) y = Math.max(8, b.y * st.k + st.y - hh - 10);
  namer.el.style.left = Math.max(8, Math.min(r.width - w - 8, b.x * st.k + st.x)) + "px"; namer.el.style.top = y + "px";
}
// A box drawn by hand: ask what kind of part it is, and use that name unless the user has typed already.
async function guessKind(box) {
  const first = namer?.input.value;
  try {
    const { kind } = await api(`/boards/${S.board.id}/kind`, { method: "POST", json: box });
    if (kind && namer?.box === box && namer.input.value === first) { namer.input.value = freshName(kind); namer.input.select(); }
  } catch { /* keep the typed name */ }
}
function closeNamer() { asked++; namer?.el.remove(); namer = null; S.rubber = null; if (S.step === 2) paint(); }

// ---------------------------------------------------------------- step 3
const WORD = { ok: "OK", missing: "MISSING", check: "CHECK BY EYE", unreadable: "CAN'T CHECK", busy: "Checking…" };
const LABEL = { present: "In place", missing: "Missing", check: "Check by eye" };
const final = (p) => p.answer || p.verdict;
const named = (c, v) => c.parts.filter((p) => final(p) === v).map((p) => p.name);
const some = (names, most = 4) => names.length > most ? `${names.slice(0, most).join(", ")} and ${names.length - most} more` : names.join(", ");
function summary(c) {
  if (c.status === "busy") return c.file;
  if (c.status === "unreadable") return c.note;
  const m = named(c, "missing"), q = named(c, "check");
  if (c.status === "missing") return some(m) + (q.length ? `. Check by eye: ${some(q)}` : "");
  return c.status === "check" ? some(q) : c.parts.length === 1 ? "The part is in place" : `All ${c.parts.length} parts are in place`;
}
function viewCheck() {
  S.stage = null; S.part = null;
  if (!S.checks.some((c) => c.id === S.open)) S.open = S.checks.at(-1)?.id ?? null;
  drawCheck();
  const old = S.checks.filter(stale);
  if (old.length) toast(`${old.length === 1 ? "1 photo was" : old.length + " photos were"} checked before the parts were changed.`, { action: "Check again", run: () => recheck(old) });
}
// A result belongs to the parts list it was checked with. Has that list changed since?
function stale(c) {
  if (!c.parts.length || c.status === "busy") return false;
  return c.parts.length !== S.parts.length || c.parts.some((p) => {
    const q = S.parts.find((r) => r.id === p.id);
    return !q || q.name.trim() !== p.name || ["x", "y", "w", "h"].some((k) => Math.abs(q[k] - p.box[k]) > .5);
  });
}
async function recheck(list) {
  const board = S.board;
  for (const c of list) {
    if (!S.checks.includes(c)) continue;
    const busy = { ...c, id: "busy" + c.id, status: "busy", parts: [], url: photoUrl(c) };
    replaceCheck(c, busy); if (S.step === 3) drawCheck();
    try {
      const f = new FormData(); f.append("photo", await (await fetch(busy.url)).blob(), c.file);
      const done = await api(`/boards/${board.id}/checks`, { method: "POST", body: f });
      await api(`/boards/${board.id}/checks/${c.id}`, { method: "DELETE" });
      if (S.board !== board) return;
      replaceCheck(busy, done);
    } catch (e) { if (S.board !== board) return; replaceCheck(busy, c); oops(e); }
    if (S.step === 3) drawCheck();
  }
}

async function takePhotos(files) {
  const board = S.board, fresh = files.map((file, i) => ({ id: "busy" + Date.now() + i, status: "busy", file: file.name, parts: [], blob: file, url: URL.createObjectURL(file) }));
  S.checks.push(...fresh); S.open = fresh[0].id; S.part = null; drawCheck();
  let firstBad = null;
  for (const c of fresh) {
    const f = new FormData(); f.append("photo", c.blob, c.file);
    try {
      const done = await api(`/boards/${board.id}/checks`, { method: "POST", body: f });
      replaceCheck(c, done);
      if (!firstBad && done.status !== "ok") firstBad = done.id;
    } catch (e) { replaceCheck(c, { ...c, status: "unreadable", note: e.message, failed: true }); if (!firstBad) firstBad = c.id; }
    if (S.board !== board) return;   // another board was opened: these photos belonged to the one left behind
    if (S.step === 3) drawCheck();   // on another step the rest are still checked, and shown on return
  }
  if (firstBad && fresh.length > 1 && S.step === 3) { S.open = firstBad; S.part = null; drawCheck(); }
}
function replaceCheck(old, now) { const i = S.checks.indexOf(old); if (i >= 0) S.checks[i] = now; if (S.open === old.id) S.open = now.id; }
const photoUrl = (c) => c.url || `/api/boards/${S.board.id}/checks/${c.id}/photo.jpg`;

function drawCheck() {
  const held = document.activeElement?.dataset?.k;  // the screen is rebuilt below: remember which control had the keyboard
  const input = picker(true, takePhotos);
  const own = PRACTICE.find((b) => b.name === S.board.name);
  const trySample = (S.board.name === "Sample board" || own) &&
    h("button", { class: "btn", onclick: () => sampleChecks(own) }, own ? `Use the ${own.photos.length} practice photos` : "Use the 3 sample photos");
  if (!S.checks.length) {
    const zone = h("div", { class: "drop" }, h("div", { class: "glyph" }, ico("photos", 30)),
      h("strong", {}, "Drop photos of the same board here"), h("span", {}, "One or many, taken from the same camera position"),
      h("button", { class: "btn main", onclick: () => input.click() }, "Choose photos"), trySample, input);
    dropTarget(zone, takePhotos);
    return $("view").replaceChildren(h("div", { class: "big-empty" }, zone));
  }
  const counts = ["ok", "missing", "check", "unreadable"].map((st) => [st, S.checks.filter((c) => c.status === st).length]).filter(([, n]) => n);
  const tally = h("div", { class: "tally" }, h("b", {}, String(S.checks.length), h("small", {}, S.checks.length === 1 ? "photo" : "photos")),
    h("div", {}, counts.map(([st, n]) => h("span", { class: `dot ${st}`, title: `${n} ${WORD[st]}` }, ico(st, 12, 3.4), String(n)))));
  const add = h("button", { class: "add", "data-k": "add", onclick: () => input.click() }, ico("upload", 20), "Add photos", h("span", {}, "or drop them here"));
  const tray = h("div", { class: "tray" }, tally, add, input, S.checks.map((c) =>
    h("button", { class: `tile ${c.status}`, "data-k": "t" + c.id, "aria-pressed": String(c.id === S.open), onclick: () => { S.open = c.id; S.part = null; drawCheck(); } },
      h("div", { class: "thumb" }, h("img", { src: photoUrl(c), alt: "", onerror: (e) => { e.target.style.visibility = "hidden"; } }), c.status !== "busy" && h("i", { class: "badge" }, ico(c.status, 14, 3.4))),
      h("div", { class: "txt" }, h("b", {}, WORD[c.status]), h("span", {}, c.status === "busy" || c.status === "ok" ? c.file : summary(c))))));
  dropTarget(tray, takePhotos);
  const c = S.checks.find((q) => q.id === S.open);
  const box = h("div", { class: "checks" }, tray);
  $("view").replaceChildren(box);
  if (c) drawOne(box, c);
  mark();
  const now = tray.querySelector("[aria-pressed=true]");
  now?.scrollIntoView({ block: "nearest", inline: "nearest" });
  if (held) ([...box.querySelectorAll("[data-k]")].find((el) => el.dataset.k === held && !el.disabled) ?? now)?.focus({ preventScroll: true });
}
function drawOne(box, c) {
  const at = S.checks.indexOf(c), move = (d) => { const n = S.checks[at + d]; if (n) { S.open = n.id; S.part = null; drawCheck(); } };
  const stats = ["present", "missing", "check"].map((v) => [v, c.parts.filter((p) => final(p) === v).length]).filter(([, n]) => n);
  box.append(h("div", { class: `banner ${c.status}` },
    h("div", { class: "mark" }, c.status === "busy" ? h("div", { class: "spin" }) : ico(c.status, 32, 3.4)),
    h("div", { class: "say", role: "status" }, h("b", {}, c.status === "missing" ? `MISSING: ${some(named(c, "missing"))}` : c.status === "check" ? `CHECK BY EYE: ${some(named(c, "check"))}` : WORD[c.status]),
      h("span", {}, c.status === "missing" ? (named(c, "check").length ? `Also check by eye: ${some(named(c, "check"))}` : c.file) : c.status === "check" ? "The app is not certain. Compare and decide." : summary(c))),
    stats.length > 0 && h("div", { class: "stats" }, stats.map(([v, n]) => h("span", {}, `${n} ${LABEL[v].toLowerCase()}`))),
    stale(c) && h("button", { class: "again", "data-k": "again", title: "The parts were changed after this photo was checked", onclick: () => recheck([c]) }, ico("undo", 16, 2.4), "Parts changed: check again"),
    S.checks.length > 1 && h("div", { class: "nav" },
      h("button", { "data-k": "prev", title: "Previous photo (left arrow key)", "aria-label": "Previous photo", disabled: at === 0, onclick: () => move(-1) }, ico("left", 20, 2.6)),
      `${at + 1} / ${S.checks.length}`,
      h("button", { "data-k": "next", title: "Next photo (right arrow key)", "aria-label": "Next photo", disabled: at === S.checks.length - 1, onclick: () => move(1) }, ico("right", 20, 2.6)))));
  const st = new Stage({ label: "Checked photo" });
  S.stage = st;
  const split = h("div", { class: "split" }, st.el);
  box.append(split);
  if (c.status === "busy" || c.status === "unreadable") {
    const im = new Image(); im.onload = () => st.load(im.src, im.naturalWidth, im.naturalHeight); im.src = photoUrl(c);
    if (c.status === "unreadable") split.append(h("aside", { class: "side" }, h("header", {}, h("h2", {}, "This photo was not judged"), h("p", {}, c.note)), h("footer", {}, removeBtn(c))));
    return;
  }
  st.load(photoUrl(c), c.width, c.height);
  const rank = { missing: 0, check: 1, present: 2 };
  const parts = [...c.parts].sort((a, b) => rank[a.verdict] - rank[b.verdict]);
  const list = h("ul", { class: "found" }), detail = h("div", {});
  const pick = (id, zoom) => {
    S.part = id; const p = c.parts.find((q) => q.id === id);
    for (const b of list.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.id === id));
    st.set(c.parts.map((q) => ({ id: q.id, name: q.name, kind: final(q), pts: q.quad, selected: q.id === id })));
    detail.replaceChildren(...(p ? [compare(c, p)] : []));
    if (zoom && p) st.focusOn(p.quad);
  };
  // Show all the parts, or only those with one verdict.
  const n = (v) => parts.filter((p) => final(p) === v).length;
  const bar = h("div", { class: "pick", role: "group", "aria-label": "Show" }, [["all", "All", parts.length], ...Object.keys(LABEL).sort((a, b) => rank[a] - rank[b]).map((v) => [v, LABEL[v], n(v)])]
    .filter(([v, , k]) => v === "all" || k).map(([v, t, k]) => h("button", { class: `dot ${v}`, "data-v": v, onclick: () => { S.only = v; fill(); } }, `${t} ${k}`)));
  const fill = () => {
    const only = S.only && S.only !== "all" && n(S.only) ? S.only : "all";
    for (const b of bar.children) b.setAttribute("aria-pressed", String(b.dataset.v === only));
    list.replaceChildren(...parts.filter((p) => only === "all" || final(p) === only).map((p) => h("li", {}, h("button", { "data-id": p.id, "aria-pressed": String(p.id === S.part), onclick: () => pick(p.id, true) }, h("code", {}, p.name),
      h("span", { class: `pill ${final(p)}` }, LABEL[final(p)] + (p.answer ? " (you)" : ""))))));
  };
  fill();
  split.append(h("aside", { class: "side" }, bar, list, detail, h("footer", {}, h("div", { class: "row", style: "margin:0" },
    h("button", { class: "btn small", onclick: exportCsv, title: "Save the results of every photo as a spreadsheet file (CSV)" }, ico("save", 16), "Save results"), removeBtn(c)))));
  st.on.pick = (id) => pick(id, false);
  pick(S.part ?? parts.find((p) => final(p) !== "present")?.id ?? null, false);
}
function removeBtn(c) {
  return h("button", { class: "btn small", onclick: async () => {
    try { if (!c.failed && !c.id.startsWith("busy")) await api(`/boards/${S.board.id}/checks/${c.id}`, { method: "DELETE" }); } catch (e) { return oops(e); }
    S.checks = S.checks.filter((q) => q !== c); S.open = S.checks.at(-1)?.id ?? null; S.part = null; drawCheck();
  } }, ico("bin", 16), "Remove photo");
}
function compare(c, p) {
  const good = h("canvas", { width: 320, height: 320 }), now = h("canvas", { width: 320, height: 320 });
  const ref = new Image(), al = new Image();
  const crop = (cv, im, k) => {
    const side = Math.max(p.box.w, p.box.h) * 1.9, cx = p.box.x + p.box.w / 2, cy = p.box.y + p.box.h / 2, g = cv.getContext("2d");
    g.fillStyle = "#e3e8ec"; g.fillRect(0, 0, 320, 320); g.imageSmoothingQuality = "high";
    g.drawImage(im, (cx - side / 2) * k, (cy - side / 2) * k, side * k, side * k, 0, 0, 320, 320);
    const f = 320 / side; g.strokeStyle = "#ffd23f"; g.lineWidth = 3; g.setLineDash([8, 6]);
    g.strokeRect((p.box.x - cx + side / 2) * f, (p.box.y - cy + side / 2) * f, p.box.w * f, p.box.h * f);
  };
  const drawNow = () => crop(now, al, al.naturalWidth / S.board.width);
  ref.onload = () => crop(good, ref, ref.naturalWidth / S.board.width);
  al.onload = drawNow;
  ref.src = `/api/boards/${S.board.id}/reference.jpg`; al.src = `/api/boards/${S.board.id}/checks/${c.id}/aligned.jpg`;
  const decide = async (answer) => {
    try { const done = await api(`/boards/${S.board.id}/checks/${c.id}`, { method: "PATCH", json: { part_id: p.id, answer } }); replaceCheck(c, done); drawCheck(); } catch (e) { oops(e); }
  };
  const f = final(p);
  return h("div", { class: "compare" }, h("h3", {}, p.name, h("span", { class: `pill ${f}` }, LABEL[f])),
    h("p", {}, p.answer ? "You decided this one." : p.reason),
    h("div", { class: "pair" }, h("figure", {}, good, h("figcaption", {}, "Good board")), h("figure", {}, now, h("figcaption", {}, "This photo"))),
    p.gauge != null && h("div", { class: "gauge", role: "img", "aria-label": `The app's reading: ${LABEL[p.verdict]}` },
      h("div", { class: "bar" }, h("i", { style: `left:${Math.round(Math.min(1, Math.max(0, p.gauge)) * 100)}%` })),
      h("div", { class: "ends" }, h("span", {}, "In place"), h("span", {}, "Not sure"), h("span", {}, "Missing"))),
    h("div", { class: "row" },
      p.answer ? h("button", { class: "btn small", onclick: () => decide(null) }, "Undo my answer")
        : [f !== "present" && h("button", { class: "btn", onclick: () => decide("present") }, "It's there"), f !== "missing" && h("button", { class: "btn", onclick: () => decide("missing") }, "It's missing")]));
}
async function sampleChecks(practice) {
  try {
    const base = practice ? `/api/practice/${practice.id}/` : "/api/samples/";
    const names = practice ? practice.photos : (await api("/samples")).filter((n) => n.startsWith("photo"));
    takePhotos(await Promise.all(names.map(async (n) => new File([await (await fetch(base + n)).blob()], n, { type: "image/jpeg" }))));
  } catch (e) { oops(e); }
}
function exportCsv() {
  const q = (v) => { let t = String(v); if (/^[=+\-@]/.test(t)) t = "'" + t; return `"${t.replace(/"/g, '""')}"`; };
  const rows = [["photo", "result", "part", "verdict", "decided by"]];
  for (const c of S.checks) for (const p of c.parts.length ? c.parts : [{ name: "", verdict: c.status }]) rows.push([c.file, WORD[c.status], p.name, final(p), p.answer ? "operator" : "app"]);
  const a = h("a", { href: URL.createObjectURL(new Blob([rows.map((r) => r.map(q).join(",")).join("\n")], { type: "text/csv" })), download: `${S.board.name}.csv` });
  a.click(); URL.revokeObjectURL(a.href);
}
addEventListener("hashchange", resume);  // an address typed or pasted by hand
resume();
