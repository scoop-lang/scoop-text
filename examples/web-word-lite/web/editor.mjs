import { loadingScreen } from "./loading.mjs";
import { showWordForm, captureFrame } from "./word-forms.mjs";
import { createWorkspace, documentFormat, documentName, familyOf } from "./workspace.mjs";
import { Session, screenCachePages } from "./session.mjs";
import { decorate } from "./icons.mjs";

const $ = id => document.getElementById(id);
const viewport = $("viewport"), paper = $("paper"), ime = $("ime");
const small = matchMedia("(max-width:880px)");
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const docx = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
for (const element of document.querySelectorAll("[data-icon]")) decorate(element);

let savedHistoryId = "0";
let state, changed = false, reading = false, current = 0, scale = 1;
let fit = small.matches, timer, fileBusy = false, composing = false;
let stopped = false;
const loading = loadingScreen($("loading"));
const session = new Session({ onLoad:loading.update, progress, complete, ink, fail, warn: notify });
const call = (kind, text = "", args = [], data = "") => session.request({kind, text, args, data});
function notify(message) {
  clearTimeout(timer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  timer = setTimeout(() => { $("toast").hidden = true; }, 4200);
}
function fail(error) {
  if (stopped) return;
  stopped = true;
  $("status").textContent = "加载失败";
  loading.fail("请使用支持 WebAssembly GC 的新版浏览器，并检查网络连接。");
  notify(error);
}
const workspace = createWorkspace({
  notify, call, status, focus: focusEditor, reading: () => reading,
  wordHistory: redo => action(redo ? "重做" : "撤销"),
  wordChanged: () => changed, onSwitch: kind => {
    if (kind === "text") { updateControls(); resize(); schedule(); }
    else ime.blur();
  }
});
call("state").then(async result => {
  await loadWordTools();
  apply(result, true);
  $("loading").hidden = true;
  document.querySelector("header").inert = false;
  workspace.show("text");
  const params = new URLSearchParams(location.search);
  if (params.get("readonly") === "1") $("mode").click();
  if (location.hostname === "127.0.0.1" && /^\/[a-f0-9]{32}\/index\.html$/.test(location.pathname)
      && params.get("open") === "local") {
    try {
      const response = await fetch(new URL("./__document__", location.href), { cache: "no-store" });
      if (!response.ok) throw new Error("本地文件读取失败");
      const name = decodeURIComponent(response.headers.get("X-Office-Lite-Name"));
      await openFile(new File([await response.blob()], name));
    } catch (error) { notify(error.message); }
  } else if (["slide", "sheet"].includes(params.get("app"))) workspace.show(params.get("app"));
  else if (!small.matches) focusEditor();
}).catch(error => fail(error.message));
function focusEditor() {
  if (!state || workspace.current !== "text" || $("prompt").open || fileBusy) return;
  placeInput();
  ime.focus({ preventScroll: true });
}
function status() {
  const dirty = workspace.dirty();
  const busy = fileBusy || workspace.busy;
  $("switches").inert = busy;
  $("surface").inert = busy;
  $("panel-tools").inert = busy;
  $("panel-actions").inert = busy;
  for (const id of ["formats", "download", "mode", "files", "open", "name"]) $(id).disabled = busy;
  $("status").textContent = busy ? "正在处理文件…" : dirty ? "有未下载的更改" : "本地文档";
  document.title = (dirty ? "• " : "") + ($("name").value || "未命名") + " · Office Lite";
}
function apply(next, reset = false, reveal = false) {
  const redraw = next.generation !== state?.generation;
  const wasDirty = changed;
  // Raster generations are monotonic even when undo returns to the saved node.
  if (reset || !state) savedHistoryId = next.historyId;
  changed = next.historyId !== savedHistoryId;
  next.count = reset ? 1 : state.count;
  // A new file has no trusted extent. An edit does: retain the last
  // committed count until the pager has closed more pages or finished.
  next.confirmed = !reset && state.confirmed;
  next.complete = !redraw && state.complete;
  next.closed = redraw ? 0 : state.closed;
  next.reveal = reveal;
  state = next;
  if (reset) {
    current = 0;
    viewport.scrollTo(0, 0);
    $("thumbs").scrollTop = 0;
    $("find").hidden = true;
  }
  if (redraw) {
    if (reset || paper.dataset.width !== String(state.width) || paper.dataset.height !== String(state.height))
      syncPages(reset);
    else {
      counter();
      updateChars();
    }
  }
  if (redraw && !reset) prioritizeEdit();
  updateControls();
  // Preserve the last caret until its new geometry and pixels are ready.
  if (reset) overlay();
  if (!redraw) refreshGeometry();
  if (next.message) notify(next.message);
  if (reset || changed !== wasDirty) status();
  schedule();
}

function updateChars() {
  $("chars").textContent = state.chars.toLocaleString("zh-CN") + " 字符";
}
function counter() {
  const label = state.confirmed ? String(state.count) : "…";
  $("count").textContent = label;
  $("total").textContent = state.confirmed ? label : "已排 " + state.closed + " 页";
  paper.dataset.generation = state.generation;
  paper.dataset.pages = state.count;
  paper.dataset.closed = state.closed;
  paper.dataset.phase = state.complete ? "complete" : "paginating";
}

function progress(info) {
  if (state?.generation !== info.generation || state.complete) return;
  state.closed = Math.max(state.closed, info.count);
  // Keep a provisional scroll extent while the page field accepts direct
  // jumps beyond the frontier. Growing estimates never move the viewport.
  const needed = Math.max(state.count, info.count, state.confirmed ? 0 : Math.min(info.estimate, 4096));
  if (needed !== state.count) {
    state.count = needed;
    syncPages(false);
  } else counter();
}

async function complete(result) {
  if (result.generation !== state?.generation) return;
  const top = viewport.scrollTop, page = current;
  const initial = bitmaps.get(page);
  let correction;
  if (initial?.generation === result.generation && initial.preview) {
    try {
      correction = await session.correction(page, Math.max(0, top - inset), pageHeight, viewport.clientHeight);
    } catch (error) { notify(error.message); }
  }
  if (result.generation !== state.generation) return;
  const follow = current === page && viewport.scrollTop === top;
  state.confirmed = state.complete = true;
  state.count = state.closed = result.count;
  if (pages.length !== result.count) syncPages(false);
  else counter();
  if (follow && Number.isFinite(correction)) {
    const offset = correction + Math.min(inset, top);
    if (Math.abs(offset - top) > 1) viewport.scrollTop = offset;
  }
  // Do not spend a frame waiting to submit a known visible edit.
  if (editing) paint(viewport.scrollTop - inset);
  else schedule();
}

// Native scrolling also fires when pagination removes pages, the browser
// clamps scrollTop, or a preview anchor is corrected. Only navigation by the
// user supersedes an edit, even while the edit worker has yet to acknowledge it.
let geometryTicket = 0, navigation = 0;
function cancelReveal() {
  navigation++;
  if (state) state.reveal = false;
}

function nearestDelta(start, end, low, high) {
  const pad = clamp((high - low - (end - start)) / 2, 0, 24);
  if (start < low + pad) return start - low - pad;
  if (end > high - pad) return end - start > high - low ? start - low : end - high + pad;
  return 0;
}

// Use layout geometry, even when the toolbar or Find field has focus and
// CSS hides the blinking caret. Keep a preview reveal pending for final flow.
function revealCaret(owner, caret) {
  if (!owner.reveal || !caret || !pages[caret.page] || workspace.current !== "text") return;
  const page = pages[caret.page].sheet.getBoundingClientRect();
  const view = viewport.getBoundingClientRect();
  if (!page.width || !page.height || !viewport.clientHeight) return;
  const left = page.left + caret.x * page.width / owner.width;
  const top = page.top + caret.y * page.height / owner.height;
  const right = left + Math.max(2, caret.w * page.width / owner.width);
  const bottom = top + caret.h * page.height / owner.height;
  const x = view.left + viewport.clientLeft, y = view.top + viewport.clientTop;
  const dx = nearestDelta(left, right, x, x + viewport.clientWidth);
  let upper = y;
  if (!$("find").hidden) {
    const box = $("find").getBoundingClientRect();
    if (left - dx < box.right && right - dx > box.left && box.bottom + bottom - top <= y + viewport.clientHeight)
      upper = Math.max(upper, box.bottom);
  }
  const dy = nearestDelta(top, bottom, upper, y + viewport.clientHeight);
  if (owner.complete) owner.reveal = false;
  if (Math.abs(dx) >= .5 || Math.abs(dy) >= .5) {
    viewport.scrollBy({left:dx, top:dy, behavior:"instant"});
    placeInput();
    schedule();
  }
}
async function refreshGeometry() {
  const owner = state, ticket = ++geometryTicket;
  if (!owner.complete && bitmaps.get(current)?.generation !== owner.generation) return;
  try {
    const result = await session.geometry(current, owner.generation, owner.complete);
    if (owner !== state || ticket !== geometryTicket) return;
    showGeometry(owner, result);
  } catch (error) { notify(error.message); }
}
function showGeometry(owner, result) {
  owner.caret = result.caret;
  owner.boxes = result.boxes;
  overlay();
  revealCaret(owner, result.caret);
}
async function edit(kind, text = "", args = [current], data = "", reveal = true) {
  if (!state || fileBusy || workspace.current !== "text") return;
  if (reading && !["move", "hit"].includes(kind) && !(kind === "command" && text === "全选")) return;
  const started = navigation;
  try {
    const result = await call(kind, text, args, data);
    apply(result, false, reveal && started === navigation);
  }
  catch (error) { notify(error.message); }
}

// The viewport and the authoritative pager have independent workers. A
// late preview must not delay an available final frame (or overwrite it).
const rendering = new Set();
let scheduled = false, pageHeight = 0, gap = 24, inset = 26;
let editing = false, settle, preview, checkInk, lastInk = -Infinity;
// Back-to-back keystrokes can share a full-page repaint. A single keystroke
// can still be checked immediately. These limits never delay pagination.
const burstGap = 120, maxCheckDelay = 240;
const pages = [], bitmaps = new Map();
function prioritizeEdit() {
  editing = true;
  clearTimeout(settle);
  // Let a fast incremental solve win. Slow documents still use the
  // independent viewport worker without waiting for pagination to finish.
  if (!preview) preview = setTimeout(() => {
    preview = null;
    if (!state.complete) paint(viewport.scrollTop - inset);
  }, session.preferViewport ? 0 : 16);
  settle = setTimeout(() => { editing = false; schedule(); }, 320);
}
function discard(i) {
  bitmaps.delete(i);
  const {image, mini, sheet} = pages[i];
  image.width = image.height = 0;
  mini.replaceChildren();
  delete sheet.dataset.raster;
}
function syncPages(reset) {
  if (reset) {
    clearTimeout(settle);
    clearTimeout(preview);
    clearTimeout(checkInk);
    checkInk = null;
    lastInk = -Infinity;
    editing = false;
    preview = null;
    for (const i of bitmaps.keys()) discard(i);
  }
  while (pages.length > state.count) {
    discard(pages.length - 1);
    const { sheet, thumb } = pages.pop();
    sheet.remove();
    thumb.remove();
  }
  while (pages.length < state.count) {
    const index = pages.length;
    const sheet = document.createElement("section"), image = document.createElement("canvas");
    sheet.className = "sheet";
    sheet.dataset.page = index;
    sheet.dataset.label = "第 " + (index + 1) + " 页";
    image.setAttribute("role", "img");
    image.setAttribute("aria-label", sheet.dataset.label);
    image.width = image.height = 0;
    sheet.append(image);
    paper.append(sheet);
    const thumb = document.createElement("button"), mini = document.createElement("span");
    mini.className = "mini";
    mini.setAttribute("aria-hidden", "true");
    thumb.append(mini, String(index + 1));
    thumb.title = sheet.dataset.label;
    thumb.onclick = () => {
      goTo(index);
      if (small.matches) fold(true);
    };
    $("thumbs").append(thumb);
    pages.push({ sheet, image, thumb, mini });
  }
  counter();
  updateChars();
  paper.dataset.width = state.width;
  paper.dataset.height = state.height;
  resize();
  current = Math.min(current, pages.length - 1);
  markPage(current);
}
function markPage(i) {
  pages[current]?.thumb.classList.remove("active");
  current = i;
  const thumb = pages[i]?.thumb;
  if (!thumb) return;
  thumb.classList.add("active");
  if (document.activeElement !== $("page")) $("page").value = i + 1;
  const box = thumb.getBoundingClientRect(), rail = $("thumbs").getBoundingClientRect();
  if (box.bottom > rail.bottom || box.top < rail.top) thumb.scrollIntoView({ block: "nearest" });
}
function resize() {
  if (!state) return;
  inset = parseFloat(getComputedStyle(paper).paddingTop);
  if (fit) scale = Math.max(.15, Math.min(2, (viewport.clientWidth - (small.matches ? 28 : 68)) / state.width));
  const ratio = state.width + "/" + state.height;
  pageHeight = state.height * scale;
  paper.style.setProperty("--page-width", state.width * scale + "px");
  paper.style.setProperty("--page-height", pageHeight + "px");
  $("thumbs").style.setProperty("--page-ratio", ratio);
  $("scale").textContent = Math.round(scale * 100) + "%";
  $("zoom").value = Math.round(scale * 100);
  $("fit").classList.toggle("active", fit);
  placeInput();
  schedule();
}
function zoom(to) {
  cancelReveal();
  const top = viewport.scrollTop / (pageHeight + gap);
  fit = to === "fit";
  if (!fit) scale = clamp(to, .4, 2);
  resize();
  viewport.scrollTop = top * (pageHeight + gap);
}
function fold(hide) {
  document.body.classList.toggle("folded", hide);
  $("side").classList.toggle("active", !hide);
  resize();
}
fold(small.matches);
$("side").onclick = () => fold(!document.body.classList.contains("folded"));
$("fold").onclick = () => fold(true);
$("zoom").oninput = event => zoom(+event.target.value / 100);
$("smaller").onclick = () => zoom(scale - .1);
$("larger").onclick = () => zoom(scale + .1);
$("scale").onclick = () => zoom(1);
$("fit").onclick = () => zoom("fit");
function goTo(index) {
  if (!state) return;
  cancelReveal();
  if (!state.complete && index >= state.count) {
    state.count = Math.max(state.count, Math.min(index + 2, 4096));
    syncPages(false);
  }
  const i = clamp(index, 0, pages.length - 1);
  viewport.scrollTop = i * (pageHeight + gap);
  markPage(i);
  schedule();
}
$("page").onchange = () => goTo((parseInt($("page").value, 10) || 1) - 1);
$("page").onfocus = () => $("page").select();
$("page").onkeydown = e => { if (e.key === "Enter") e.target.blur(); };
$("page").onblur = () => { $("page").value = current + 1; };
function schedule() {
  if (scheduled || !state || workspace.current !== "text") return;
  scheduled = true;
  requestAnimationFrame(() => {
    scheduled = false;
    const top = viewport.scrollTop - inset;
    const next = clamp(Math.floor((top + Math.min(viewport.clientHeight, pageHeight) * .5 + gap / 2) /
      (pageHeight + gap)), 0, pages.length - 1);
    if (current !== next) markPage(next);
    placeInput();
    paint(top);
  });
}
// Pixels are owned by this worker response. Keep the same canvases on
// screen across edits. Only size changes may reset their backing stores.
function ink(i, base, owner) {
  const bitmap = bitmaps.get(i);
  if (i !== current || bitmap?.generation !== base || !bitmap.ready ||
      (!bitmap.exact && bitmap.inkSince === undefined)) return;
  return frame => {
    // A jump, selection change, replacement or newer paint cancels this strip.
    if (state !== owner || state.complete || current !== i || workspace.current !== "text" ||
        bitmaps.get(i) !== bitmap || !pages[i]) return;
    const {image, sheet} = pages[i];
    const {pixelTop:top, pixelHeight:h} = frame;
    if (image.width !== frame.pixelWidth || image.height !== frame.pageHeight ||
        !Number.isInteger(top) || top < 0 || top + h > image.height) return;
    putPixels(image, frame);
    const now = performance.now(), inkSince = bitmap.inkSince ?? now;
    bitmaps.set(i, {...bitmap, generation:owner.generation, exact:false, preview:false, inkSince});
    clearTimeout(checkInk);
    checkInk = null;
    const remaining = maxCheckDelay - (now - inkSince);
    if (now - lastInk < burstGap && remaining > 0) {
      checkInk = setTimeout(() => {
        checkInk = null;
        if (state?.complete) paint(viewport.scrollTop - inset);
      }, Math.min(burstGap, remaining));
    }
    lastInk = now;
    sheet.dataset.raster = owner.generation + "-ink";
    geometryTicket++;
    showGeometry(owner, frame);
  };
}

function putPixels(image, {pixels, pixelWidth:w, pixelHeight:h, pixelTop:top = 0}) {
  const rgba = new Uint8ClampedArray(pixels.buffer, pixels.byteOffset, pixels.byteLength);
  image.getContext("2d", {alpha:false}).putImageData(new ImageData(rgba, w, h), 0, top);
}

function present({image, mini}, frame) {
  const {pixelWidth:w, pixelHeight:h} = frame;
  if (image.width !== w || image.height !== h) {
    image.width = w;
    image.height = h;
  }
  putPixels(image, frame);
  const thumb = mini.firstElementChild ?? document.createElement("canvas");
  const width = Math.min(w, 160), height = Math.max(1, Math.round(h * width / w));
  if (thumb.width !== width || thumb.height !== height) {
    thumb.width = width;
    thumb.height = height;
  }
  thumb.getContext("2d", {alpha:false}).drawImage(image, 0, 0, width, height);
  if (!thumb.parentNode) mini.append(thumb);
}

async function paint(top) {
  if (stopped || !state || workspace.current !== "text") return;
  const owner = state;
  const {generation, complete:exact} = owner;
  if (rendering.has(exact)) return;
  const first = Math.max(0, Math.floor(top / (pageHeight + gap)));
  const last = Math.min(pages.length - 1, Math.floor((top + viewport.clientHeight) / (pageHeight + gap)));
  const priorities = new Set([current]);
  for (let i = first; i <= last; i++) priorities.add(i);
  priorities.add(last + 1);
  priorities.add(first - 1);
  const rail = $("thumbs");
  if (rail.offsetWidth) {
    const stride = pages[0].thumb.offsetHeight + 17;
    const end = Math.min(pages.length, Math.ceil((rail.scrollTop + rail.clientHeight) / stride) + 1);
    for (let i = Math.floor(rail.scrollTop / stride); i < end; i++) priorities.add(i);
  }
  for (const i of bitmaps.keys()) {
    if (bitmaps.size > screenCachePages && !priorities.has(i)) discard(i);
  }
  const i = [...priorities].find(i => {
    const bitmap = bitmaps.get(i);
    if (!pages[i] || (!exact && bitmap?.miss === generation)) return false;
    // A revision never needs speculative repaints of cached neighbouring pages.
    if (bitmap?.ready && !exact && (i !== current || (editing && preview))) return false;
    if (editing && i !== current && (i < first || i > last)) return false;
    if (exact && i === current && checkInk && bitmap?.inkSince !== undefined &&
        bitmap.generation === generation) return false;
    return bitmap?.generation !== generation || bitmap.exact !== exact;
  });
  if (i === undefined) return;
  rendering.add(exact);
  try {
    const withCaret = i === current;
    const result = await session.render(i, generation, exact, true, withCaret);
    if (generation !== state.generation || exact !== state.complete || !pages[i]) return;
    if (!exact && !result.pixels) {
      bitmaps.set(i, { ...bitmaps.get(i), miss:generation });
      return;
    }
    if (!result.pixels) throw new Error("本页绘制失败");
    present(pages[i], result);
    bitmaps.set(i, { generation, exact, ready:true, preview:result.start > 0, bodyPage:result.bodyPage });
    pages[i].sheet.dataset.raster = generation + (exact ? "-final" : "-preview");
    if (i === current) {
      // Movement or selection can change without a new document version.
      if (state === owner && withCaret) {
        geometryTicket++;
        showGeometry(owner, result);
      } else refreshGeometry();
    }
  } catch (error) {
    if (generation === state.generation && exact === state.complete && pages[i]) {
      if (!exact) bitmaps.set(i, { ...bitmaps.get(i), miss:generation });
      else {
        discard(i);
        bitmaps.set(i, { generation, exact });
        pages[i].sheet.dataset.label = "本页绘制失败";
        notify(error.message);
      }
    }
  } finally {
    rendering.delete(exact);
    if (editing && exact && state.complete && generation !== state.generation)
      paint(viewport.scrollTop - inset);
    else schedule();
  }
}
for (const event of ["wheel", "pointerdown", "touchmove"])
  viewport.addEventListener(event, cancelReveal, {capture:true, passive:true});
viewport.addEventListener("scroll", schedule, {passive:true});
$("thumbs").addEventListener("scroll", schedule, { passive: true });
new ResizeObserver(resize).observe(viewport);
small.onchange = () => { fold(small.matches); zoom(small.matches ? "fit" : 1); };

function overlay() {
  for (const node of paper.querySelectorAll(".selection,.caret")) node.remove();
  const add = (box, cls) => {
    const node = document.createElement("div");
    node.className = cls;
    Object.assign(node.style, {
      left: box.x * 100 / state.width + "%", top: box.y * 100 / state.height + "%",
      width: box.w * 100 / state.width + "%", height: box.h * 100 / state.height + "%",
    });
    pages[box.page]?.sheet.append(node);
  };
  for (const box of state.boxes) add(box, "selection");
  if (state.caret) add(state.caret, "caret");
  placeInput();
}
function placeInput() {
  const caret = paper.querySelector(".caret");
  if (!caret) return;
  const rect = caret.getBoundingClientRect();
  ime.style.left = clamp(rect.left, 0, innerWidth - (composing ? ime.offsetWidth : 2)) + "px";
  ime.style.top = clamp(rect.top, 0, innerHeight - 35) + "px";
}
let drag, latest, locating = false;
async function hit(event, extend) {
  const sheet = document.elementFromPoint(event.clientX, event.clientY)?.closest(".sheet");
  if (!sheet || !bitmaps.get(+sheet.dataset.page)?.ready) return;
  const bounds = sheet.getBoundingClientRect();
  latest = [+sheet.dataset.page, (event.clientX - bounds.x) / scale,
    (event.clientY - bounds.y) / scale, Number(extend)];
  if (locating) return;
  locating = true;
  while (latest) {
    const args = latest;
    latest = null;
    await edit("hit", "", args, "", false);
  }
  locating = false;
}
paper.onpointerdown = event => {
  if (event.button !== 0 || !event.target.closest(".sheet")) return;
  if (event.pointerType === "mouse") event.preventDefault();
  drag = event.pointerId;
  paper.setPointerCapture(drag);
  focusEditor();
  hit(event, event.shiftKey);
};
paper.onpointermove = event => {
  if (drag === event.pointerId && event.pointerType !== "touch") hit(event, true);
};
paper.onlostpointercapture = () => { drag = null; };

const type = text => { if (text) edit("type", text.replace(/\r\n?/g, "\n")); };
ime.addEventListener("compositionstart", () => { composing = true; ime.classList.add("composing"); placeInput(); });
ime.addEventListener("compositionend", event => {
  composing = false;
  ime.classList.remove("composing");
  type(event.data);
  ime.value = "";
});
ime.onbeforeinput = event => {
  if (event.isComposing || composing) return;
  if (event.inputType === "historyUndo" || event.inputType === "historyRedo") {
    event.preventDefault();
    workspace.history(event.inputType === "historyRedo");
  }
};
ime.oninput = event => {
  if (event.isComposing || composing) return;
  if (event.inputType === "deleteContentBackward") edit("erase");
  else if (event.inputType === "deleteContentForward") edit("erase", "", [current, 1]);
  else if (event.inputType !== "insertFromComposition") type(ime.value);
  ime.value = "";
};
ime.onpaste = event => {
  event.preventDefault();
  type(event.clipboardData.getData("text/plain"));
};
ime.oncopy = ime.oncut = event => {
  if (!state?.selected) return;
  event.preventDefault();
  event.clipboardData.setData("text/plain", state.selected);
  if (event.type === "cut") edit("erase");
};
// Absolute objects use body page numbers, excluding generated contents pages.
const command = (name, data = "") => edit("command", name, [bitmaps.get(current)?.bodyPage ?? current], data);
document.addEventListener("keydown", event => {
  if (event.isComposing || composing || event.keyCode === 229 || $("prompt").open) return;
  const key = event.key, letter = key.toLowerCase(), mod = event.ctrlKey || event.metaKey;
  if (workspace.current !== "text") {
    if (key === "Escape") menu(false);
    if (mod && ["s","o"].includes(letter)) {
      event.preventDefault();
      if (letter === "s") { document.activeElement.blur(); workspace.download(); }
      else $("source").click();
    }
    return;
  }
  if (key === "Escape") {
    menu(false);
    $("find").hidden = true;
    focusEditor();
    return;
  }
  if (mod && ["s", "o", "f"].includes(letter)) {
    event.preventDefault();
    if (letter === "s") save("export");
    if (letter === "o") $("source").click();
    if (letter === "f") showSearch();
    return;
  }
  if (mod && !event.altKey && (letter === "z" || letter === "y") &&
      (event.target === ime || !(event.target.matches("input, textarea") || event.target.isContentEditable))) {
    event.preventDefault();
    workspace.history(letter === "y" || event.shiftKey);
    return;
  }
  if (event.target !== ime && event.target !== viewport) return;
  if (mod && event.shiftKey && !event.altKey && (event.code === "Digit8" || key === "8" || key === "*")) {
    event.preventDefault();
    if (!event.repeat && !event.isComposing) command("显示/隐藏编辑标记");
    return;
  }
  const shortcut = { a: "全选", b: "加粗", i: "斜体", u: "下划线" };
  if (mod && shortcut[letter]) command(shortcut[letter]);
  else if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End", "PageUp", "PageDown"].includes(key)) {
    let name = key.replace("Arrow", "");
    if ((mod || event.altKey) && ["Left", "Right"].includes(name)) name = "Word" + name;
    if (mod && (key === "Home" || key === "End")) name = key === "Home" ? "DocumentStart" : "DocumentEnd";
    edit("move", name, [current, Number(event.shiftKey)]);
  } else if (key === "Backspace" || key === "Delete") {
    edit("erase", "", [current, Number(key === "Delete"), Number(mod || event.altKey)]);
  } else if (key === "Tab" && !reading) type("\t");
  else if (key === "Enter" && mod) command("分页符");
  else if (key === "Enter") type(event.shiftKey ? "\u2028" : "\n");
  else return;
  event.preventDefault();
});
const ribbons = {
  开始: "样式 字号 | 加粗 斜体 下划线 删除线 高亮 字色 | 显示/隐藏编辑标记 居左 居中 居右 两端 | 项目符号 编号 行距 段距 | 缩进− 缩进+ 段落设置",
  样式: "管理样式 编号模板 | 格式刷 应用格式 清除格式",
  段落: "显示/隐藏编辑标记 段落设置 复制段落格式 应用段落格式 清除段落格式 | 居左 居中 居右 两端 分散 | 行距 段距",
  插入: "图片 屏幕截图 嵌入对象 提取附件 表格 表头 组件 公式 编辑公式 | 文本框 锚定框 目录 | 脚注 尾注 链接 | 分页符 分栏符 | 上标 下标",
  布局: "单栏 双栏 | 横向 纵向 窄边距 常规 | 页眉 页脚 | 多级编号 升级 降级 重新编号 | 段中不分 与下段同页",
  审阅: "比较文档 批注 下一批注 回复批注 解决批注 | 修订 上一修订 下一修订 接受 拒绝 | 检查文档 下个问题 应用建议 忽略",
};
const letters = { 加粗: "𝐁", 斜体: "𝐼", 下划线: "U", 删除线: "S", 高亮: "▰", 字色: "A" };
const iconsOnly = ["居左", "居中", "居右", "两端", "项目符号", "编号", "行距"];
const questions = {
  批注: "输入批注内容", 回复批注: "输入回复", 文本框: "输入文本框内容", 锚定框: "输入文本",
  页眉: "输入页眉文字", 页脚: "输入页脚文字", 脚注: "输入脚注内容", 尾注: "输入尾注内容",
  链接: "请输入完整网址", 公式: "例如 sqrt(x^2+1)/2", 编辑公式: "修改表达式后确认",
};
function ask(title, value = "") {
  const dialog = $("prompt");
  $("promptTitle").textContent = title;
  $("hint").textContent = questions[title];
  $("payload").value = value;
  dialog.returnValue = "";
  dialog.showModal();
  $("payload").select();
  return new Promise(resolve => {
    dialog.onclose = () => resolve(dialog.returnValue === "ok" ? $("payload").value : null);
  });
}
async function action(name) {
  if (name === "屏幕截图" || name === "嵌入对象" || name === "提取附件") {
    if (!state || fileBusy || reading) return;
    const owner = state;
    try {
      if (name === "提取附件") {
        const result = await call("extract");
        const url = URL.createObjectURL(new Blob([result.bytes],{type:"application/octet-stream"}));
        const link = document.createElement("a");
        link.href = url;
        link.download = result.source;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        return;
      }
      const capture = name === "屏幕截图";
      const file = capture ? await captureFrame() : await new Promise(resolve => {
        const input = document.createElement("input");
        input.type = "file";
        input.accept = ".docx,.xlsx,.pptx,.odt,.ods,.odp,.pdf,.csv,.txt";
        input.onchange = () => resolve(input.files[0]);
        input.oncancel = () => resolve(null);
        input.click();
      });
      if (!file) return;
      if (!capture && file.size > 8*1024*1024) throw Error("请选择 8 MiB 以内的附件");
      const bytes = new Uint8Array(await file.arrayBuffer());
      if (reading || fileBusy || state !== owner || workspace.current !== "text") throw Error("编辑位置已变化，请重新插入");
      await edit(capture ? "image" : "attach", file.name, [current], bytes);
    } catch (error) { if (error.name !== "AbortError") notify(error.message); }
    finally { focusEditor(); }
    return;
  }
  if (name === "比较文档") {
    if (!state || fileBusy || reading) return;
    const owner = state;
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".docx,.odt,.doc,.wps";
    input.onchange = async () => {
      const file = input.files[0];
      if (!file) return;
      try {
        if (file.size > 64 * 1024 * 1024) throw Error("比较文档不能超过 64 MiB");
        const bytes = new Uint8Array(await file.arrayBuffer());
        if (reading || fileBusy || state !== owner || workspace.current !== "text") throw Error("请重新选择要比较的文档");
        await call("compare", file.name.split(".").pop().toLowerCase(), [], bytes);
        await action("比较文本");
      } catch (error) { notify(error.message); }
      finally { await call("compare").catch(error => notify(error.message)); }
    };
    input.click();
    return;
  }
  if (formNames.has(name)) {
    if (!state || fileBusy || reading) return;
    const { generation, position } = state;
    try {
      await showWordForm(name,
        async selected => JSON.parse((await call("promptValue", name, [0, Date.now() - new Date().getTimezoneOffset() * 60000], selected)).source),
        async data => {
          if (reading || fileBusy || workspace.current !== "text") throw Error("文档暂时无法编辑");
          data.localMillis = Date.now() - new Date().getTimezoneOffset() * 60000;
          const next = await call("command", name, [current, generation, position[0], position[2]], JSON.stringify(data));
          apply(next);
        });
    } catch (error) { notify(error.message); }
    focusEditor();
    return;
  }
  if (name === "图片") return $("picture").click();
  if (questions[name]) {
    try {
      const source = name === "编辑公式" ? (await call("formulaSource")).source : "";
      const answer = await ask(name, source);
      if (answer !== null) {
        if (name === "公式" || name === "编辑公式") await edit(source ? "editFormula" : "formula", answer);
        else await command(name, answer);
      }
    } catch (error) { notify(error.message); }
  } else await command(name);
  focusEditor();
}
function tab(title) {
  for (const item of $("tabs").children) item.classList.toggle("active", item.textContent === title);
  const tools = $("ribbon");
  tools.replaceChildren();
  const items = ribbons[title].split(" ").filter(Boolean);
  const extra = extraTools.get(title);
  if (extra?.length) {
    if (items.length) items.push("|");
    items.push(...extra);
  }
  for (const name of items) {
    if (name === "|") {
      const sep = document.createElement("span");
      sep.className = "sep";
      tools.append(sep);
    } else if (name === "样式" || name === "字号") {
      const select = document.createElement("select");
      select.setAttribute("aria-label", name);
      select.id = name;
      if (name === "样式") {
        select.add(new Option("段落样式", ""));
        for (const label of ["正文样式", "标题 1", "标题 2", "引用"]) select.add(new Option(label, label));
        select.onchange = () => { if (select.value) action(select.value); select.value = ""; };
      } else {
        for (const n of [8, 10, 12, 14, 16, 18, 20, 22, 24, 28, 30, 32, 36, 40, 48, 56, 64, 72, 96])
          select.add(new Option(n + " px", n));
        select.onchange = () => { edit("size", "", [current, +select.value]); focusEditor(); };
      }
      tools.append(select);
    } else {
      const button = document.createElement("button");
      button.title = name;
      button.dataset.command = name;
      if (letters[name]) {
        button.className = "letter";
        button.textContent = letters[name];
        if (name === "高亮") button.style.color = "#e5bb39";
        if (name === "字色") button.style.textDecoration = "underline 3px #137568";
      } else if (!iconsOnly.includes(name)) button.textContent = name;
      decorate(button, name === "图片" ? "image" : name);
      if (name === "显示/隐藏编辑标记") {
        button.textContent = "¶";
        button.setAttribute("aria-label", name);
        button.classList.add("letter");
        const mac = /Mac|iPhone|iPad/.test(navigator.platform);
        button.title = name + (mac ? " (⇧⌘8)" : " (Ctrl+Shift+8)");
        button.setAttribute("aria-keyshortcuts", mac ? "Meta+Shift+8" : "Control+Shift+8");
      }
      button.onclick = () => action(name);
      tools.append(button);
    }
  }
  tools.scrollLeft = 0;
  updateControls();
}
function updateControls() {
  if (!state) return;
  const active = { "显示/隐藏编辑标记": state.showAllMarks, 加粗: state.bold, 斜体: state.italic, 下划线: state.flags & 8,
    删除线: state.flags & 16, 高亮: state.flags & 32, 修订: state.tracking };
  for (const button of $("ribbon").querySelectorAll("button")) {
    const name = button.dataset.command;
    if (name in active && button.getAttribute("aria-pressed") !== String(!!active[name]))
      button.setAttribute("aria-pressed", !!active[name]);
  }
  if (workspace.current === "text") {
    $("panel-undo").disabled = !state.canUndo || reading;
    $("panel-redo").disabled = !state.canRedo || reading;
  }
  if ($("字号")) {
    const select = $("字号"), size = String(Math.round(state.size * 10) / 10);
    if (![...select.options].some(o => o.value === size)) select.add(new Option(size + " px", size));
    if (select.value !== size) select.value = size;
  }
}
// Keep command names intact, including spaces in labels such as 编辑 SmartArt.
const extraTools = new Map();
const formNames = new Set(["管理样式", "编号模板", "段落设置"]);
async function loadWordTools() {
  const groups = JSON.parse((await call("promptValue", "word.commands")).source);
  for (const [title, ...names] of groups) {
    ribbons[title] ??= "";
    extraTools.set(title, [...(extraTools.get(title) ?? []), ...names]);
    for (const name of names) formNames.add(name);
  }
  ribbons.开始 += " | 文本效果 字体修饰 中文字号 更改大小写 样式库 显示编辑标记 边框和底纹";
  for (const title of Object.keys(ribbons)) {
  const item = document.createElement("button");
  item.textContent = title;
  item.onclick = () => tab(title);
  $("tabs").append(item);
  }
  tab("开始");
}
$("mode").onclick = () => {
  reading = !reading;
  ime.readOnly = reading;
  $("mode").setAttribute("aria-pressed", reading);
  document.body.classList.toggle("reading", reading);
  workspace.redraw();
  updateControls();
  focusEditor();
};
function showSearch() {
  $("find").hidden = false;
  if (state?.selected && state.selected.length < 160) $("query").value = state.selected;
  $("query").select();
}
async function search(direction) {
  const query = $("query").value;
  if (!query || fileBusy || !state || (direction === 2 && reading)) return;
  const started = navigation;
  try {
    const result = await call("find", query, [current, direction], $("replacement").value);
    $("found").textContent = result.message?.split("  ")[0] || "";
    if (direction !== 2) result.message = "";
    apply(result, false, started === navigation);
  } catch (error) { notify(error.message); }
}
$("search").onclick = showSearch;
$("find").onsubmit = event => { event.preventDefault(); search(0); };
$("query").oninput = () => { $("found").textContent = ""; };
$("prev").onclick = () => search(1);
$("replace").onclick = () => search(2);
$("dismiss").onclick = () => { $("find").hidden = true; focusEditor(); };

function menu(open) {
  $("fileMenu").hidden = !open;
  $("files").setAttribute("aria-expanded", open);
}
$("files").onclick = () => menu($("fileMenu").hidden);
document.addEventListener("pointerdown", e => {
  if (!e.target.closest("#files,#fileMenu")) menu(false);
});
const maxFileBytes = 128 * 1024 * 1024;
async function replaceDocument(kind, file, ext = "") {
  if (!state || fileBusy) return;
  if (file && file.size > maxFileBytes) return notify("请选择不超过 128 MiB 的文件");
  if (changed && !confirm("当前文档的更改尚未下载，继续打开会丢失这些更改。继续吗？")) return;
  fileBusy = true;
  status();
  try {
    const data = file ? new Uint8Array(await file.arrayBuffer()) : "";
    const next = await call(kind, ext, [], data);
    if (workspace.current !== "text") workspace.show("text");
    $("formats").value = kind === "open" ? documentFormat(ext) : "docx";
    $("formats").onchange();
    $("name").value = file ? documentName(file, ext) :
      kind === "new" ? "未命名文档" : "河岸街区观察笔记";
    apply(next, true);
  } catch (error) {
    notify("无法打开该文件。请检查文件格式，原文档仍然保留。");
  } finally {
    fileBusy = false;
    status();
    focusEditor();
  }
}
function openFile(file) {
  if (!file) return;
  if (!state || fileBusy || workspace.busy) return notify("请稍等，准备就绪后再打开文件");
  if (workspace.current !== "text") document.activeElement.blur();
  if (file.size > maxFileBytes) return notify("请选择不超过 128 MiB 的文件");
  const ext = file.name.split(".").pop().toLowerCase();
  if (ext === "json" || ext === "wordlite") return replaceDocument("load", file);
  const family = familyOf(ext);
  if (family === "text") return replaceDocument("open", file, ext);
  if (family) return workspace.open(family, file, ext);
  notify("支持 DOCX、XLSX、PPTX、DOC、XLS、PPT、ODT、ODS、ODP、WPS、ET、DPS、WPT、ETT、DPT 与 Word Lite 源文件");
}
async function save(kind) {
  if (workspace.current !== "text") return workspace.download();
  if (!state || fileBusy) return;
  fileBusy = true;
  status();
  const { generation } = state;
  try {
    const png = kind === "png", source = kind === "save";
    const format = $("formats").value;
    const result = png ? await session.render(current, generation, state.complete) : await call(kind, format);
    const content = source ? result.source : result.bytes;
    if (!content) throw new Error("页面已变化，请重试");
    const type = source ? "application/json" : png ? "image/png" : format === "docx" ? docx : "application/octet-stream";
    const extension = source ? ".wordlite" : png ? "-" + (current + 1) + ".png" : "." + format;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([content], { type }));
    a.download = ($("name").value.trim() || "未命名文档") + extension;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    if (!png) {
      savedHistoryId = result.historyId;
      changed = state.historyId !== savedHistoryId;
    }
    notify("已请求下载 " + a.download);
  } catch (error) { notify("下载失败，" + error.message); }
  finally { fileBusy = false; status(); focusEditor(); }
}
$("name").oninput = status;
$("name").onkeydown = e => { if (e.key === "Enter") focusEditor(); };
$("source").onchange = e => { openFile(e.target.files[0]); e.target.value = ""; };
$("picture").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file || reading) return;
  if (file.size > 16 * 1024 * 1024) return notify("图片需小于 16 MiB");
  try {
    await edit("image", "", [current], new Uint8Array(await file.arrayBuffer()));
  } catch (error) { notify(error.message); }
  finally { focusEditor(); }
};
$("open").onclick = () => $("source").click();
$("download").onclick = () => save("export");
$("fileMenu").onclick = event => {
  const kind = event.target.closest("[data-file]")?.dataset.file;
  menu(false);
  if (kind === "open") $("source").click();
  else if (kind === "new" || kind === "example") {
    if (workspace.current === "text") replaceDocument(kind);
    else workspace.reset(kind === "new");
  }
  else if (kind) save(kind);
};
window.ondragover = event => { event.preventDefault(); };
window.ondrop = event => { event.preventDefault(); openFile(event.dataTransfer.files[0]); };
window.onbeforeunload = event => {
  if (workspace.anyDirty()) { event.preventDefault(); event.returnValue = ""; }
};
