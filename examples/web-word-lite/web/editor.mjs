import { decorate } from "./icons.mjs";

const $ = id => document.getElementById(id);
const viewport = $("viewport"), paper = $("paper"), ime = $("ime");
const small = matchMedia("(max-width:880px)");
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const docx = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
for (const element of document.querySelectorAll("[data-icon]")) decorate(element);

let state, changed = false, reading = false, current = 0, scale = 1;
let fit = small.matches, timer, fileBusy = false, composing = false;
const worker = new Worker(new URL("./worker.mjs", import.meta.url), { type: "module" });
const pending = new Map();
let sequence = 0, stopped = false;
function call(kind, text = "", args = [], data = "") {
  return new Promise((resolve, reject) => {
    if (stopped) return reject(new Error("请重新加载页面"));
    const id = ++sequence;
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, kind, text, args, data }, data instanceof Uint8Array ? [data.buffer] : []);
  });
}
function notify(message) {
  clearTimeout(timer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  timer = setTimeout(() => { $("toast").hidden = true; }, 4200);
}
function fail(error) {
  stopped = true;
  for (const task of pending.values()) task.reject(new Error(error));
  pending.clear();
  $("status").textContent = "加载失败";
  $("loading").hidden = false;
  $("loading").textContent = "请使用支持 WebAssembly GC 的新版浏览器，检查网络并刷新。";
  notify(error);
}
worker.onerror = event => fail(event.message || "引擎无法加载");
worker.onmessage = async ({ data }) => {
  if (data.fatal) return fail(data.fatal);
  if (data.ready) {
    try {
      apply(await call("state"), true);
      $("loading").hidden = true;
      if (!small.matches) focusEditor();
    } catch (error) { fail(error.message); }
    return;
  }
  const task = pending.get(data.id);
  pending.delete(data.id);
  if (data.error) task.reject(new Error(data.error));
  else task.resolve(data.value);
};
function focusEditor() {
  if (!state || $("prompt").open || fileBusy) return;
  placeInput();
  ime.focus({ preventScroll: true });
}
function status() {
  $("status").textContent = fileBusy ? "正在处理文件…" : changed ? "有未下载的更改" : "本地文档";
  document.title = (changed ? "• " : "") + ($("name").value || "未命名") + " · Word Lite";
}
function apply(next, reset = false, reveal = false) {
  const redraw = next.generation !== state?.generation;
  changed = !reset && (changed || redraw);
  state = next;
  if (reset) {
    current = 0;
    viewport.scrollTo(0, 0);
    $("thumbs").scrollTop = 0;
    $("find").hidden = true;
  }
  if (redraw) syncPages(reset);
  updateControls();
  overlay();
  if (reveal) paper.querySelector(".caret")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  if (next.message) notify(next.message);
  status();
  schedule();
}
async function edit(kind, text = "", args = [current], data = "", reveal = true) {
  if (!state || fileBusy) return;
  if (reading && !["move", "hit"].includes(kind) && !(kind === "command" && text === "全选")) return;
  try { apply(await call(kind, text, args, data), false, reveal); }
  catch (error) { notify(error.message); }
}

// Keep the previous bitmap visible while the next revision is being rasterized.
// Only one page request can be ahead of a keystroke in the worker queue.
let rendering = false, scheduled = false, pageHeight = 0, gap = 22, inset = 26;
const pages = [], bitmaps = new Map();
function discard(i) {
  const old = bitmaps.get(i);
  if (old) URL.revokeObjectURL(old.url);
  bitmaps.delete(i);
  pages[i].image.removeAttribute("src");
  pages[i].mini.removeAttribute("src");
}
function syncPages(reset) {
  if (reset) for (const i of bitmaps.keys()) discard(i);
  while (pages.length > state.count) {
    discard(pages.length - 1);
    const { sheet, thumb } = pages.pop();
    sheet.remove();
    thumb.remove();
  }
  while (pages.length < state.count) {
    const index = pages.length;
    const sheet = document.createElement("section"), image = new Image();
    sheet.className = "sheet";
    sheet.dataset.page = index;
    sheet.dataset.label = "第 " + (index + 1) + " 页";
    image.alt = sheet.dataset.label;
    image.draggable = false;
    sheet.append(image);
    paper.append(sheet);
    const thumb = document.createElement("button"), mini = new Image();
    mini.alt = "";
    thumb.append(mini, String(index + 1));
    thumb.title = sheet.dataset.label;
    thumb.onclick = () => {
      goTo(index);
      if (small.matches) fold(true);
    };
    $("thumbs").append(thumb);
    pages.push({ sheet, image, thumb, mini });
  }
  $("total").textContent = state.count;
  $("count").textContent = state.count;
  $("chars").textContent = state.chars.toLocaleString("zh-CN") + " 字符";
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
  for (const { sheet, mini } of pages) {
    sheet.style.width = state.width * scale + "px";
    sheet.style.height = pageHeight + "px";
    mini.style.aspectRatio = ratio;
  }
  $("scale").textContent = Math.round(scale * 100) + "%";
  $("zoom").value = Math.round(scale * 100);
  $("fit").classList.toggle("active", fit);
  placeInput();
  schedule();
}
function zoom(to) {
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
  if (scheduled || !state) return;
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
async function paint(top) {
  if (rendering || stopped) return;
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
    if (bitmaps.size > 12 && !priorities.has(i)) discard(i);
  }
  const generation = state.generation;
  const i = [...priorities].find(i => pages[i] && bitmaps.get(i)?.generation !== generation);
  if (i === undefined) return;
  rendering = true;
  try {
    const { bytes } = await call("render", "", [i, generation]);
    if (!bytes || generation !== state.generation) return;
    const url = URL.createObjectURL(new Blob([bytes], { type: "image/png" }));
    const old = bitmaps.get(i);
    bitmaps.set(i, { url, generation });
    pages[i].image.src = pages[i].mini.src = url;
    if (old) URL.revokeObjectURL(old.url);
  } catch (error) {
    if (generation === state.generation) {
      discard(i);
      bitmaps.set(i, { generation, url: "" });
      pages[i].sheet.dataset.label = "本页绘制失败";
      notify(error.message);
    }
  } finally {
    rendering = false;
    schedule();
  }
}
viewport.addEventListener("scroll", schedule, { passive: true });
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
  if (!sheet) return;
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
const command = (name, data = "") => edit("command", name, [current], data);
document.addEventListener("keydown", event => {
  if (event.isComposing || composing || event.keyCode === 229 || $("prompt").open) return;
  const key = event.key, letter = key.toLowerCase(), mod = event.ctrlKey || event.metaKey;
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
  if (event.target !== ime && event.target !== viewport) return;
  const shortcut = { a: "全选", b: "加粗", i: "斜体", u: "下划线", z: event.shiftKey ? "重做" : "撤销", y: "重做" };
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
  开始: "撤销 重做 | 样式 字号 | 加粗 斜体 下划线 删除线 高亮 字色 | 居左 居中 居右 两端 | 项目符号 编号 行距 段距 | 缩进− 缩进+",
  插入: "图片 表格 表头 组件 公式 编辑公式 | 文本框 锚定框 目录 | 脚注 尾注 链接 | 分页符 分栏符 | 上标 下标",
  布局: "单栏 双栏 | 横向 纵向 窄边距 常规 | 页眉 页脚 | 多级编号 升级 降级 重新编号 | 段中不分 与下段同页",
  审阅: "批注 下一批注 回复批注 解决批注 | 修订 上一修订 下一修订 接受 拒绝 | 检查文档 下个问题 应用建议 忽略",
};
const letters = { 加粗: "𝐁", 斜体: "𝐼", 下划线: "U", 删除线: "S", 高亮: "▰", 字色: "A" };
const iconsOnly = ["撤销", "重做", "居左", "居中", "居右", "两端", "项目符号", "编号", "行距"];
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
  for (const name of ribbons[title].split(" ")) {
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
      button.onclick = () => action(name);
      tools.append(button);
    }
  }
  tools.scrollLeft = 0;
  updateControls();
}
function updateControls() {
  if (!state) return;
  const active = { 加粗: state.bold, 斜体: state.italic, 下划线: state.flags & 8,
    删除线: state.flags & 16, 高亮: state.flags & 32, 修订: state.tracking };
  for (const button of $("ribbon").querySelectorAll("button")) {
    const name = button.dataset.command;
    if (name in active) button.setAttribute("aria-pressed", !!active[name]);
    if (name === "撤销") button.disabled = !state.canUndo;
    if (name === "重做") button.disabled = !state.canRedo;
  }
  if ($("字号")) {
    const select = $("字号"), size = String(Math.round(state.size * 10) / 10);
    if (![...select.options].some(o => o.value === size)) select.add(new Option(size + " px", size));
    select.value = size;
  }
}
for (const title of Object.keys(ribbons)) {
  const item = document.createElement("button");
  item.textContent = title;
  item.onclick = () => tab(title);
  $("tabs").append(item);
}
tab("开始");
$("mode").onclick = () => {
  reading = !reading;
  ime.readOnly = reading;
  $("mode").setAttribute("aria-pressed", reading);
  document.body.classList.toggle("reading", reading);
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
  try {
    const result = await call("find", query, [current, direction], $("replacement").value);
    $("found").textContent = result.message?.split("  ")[0] || "";
    if (direction !== 2) result.message = "";
    apply(result, false, true);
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
async function replaceDocument(kind, file) {
  if (!state || fileBusy) return;
  if (file && file.size > 64 * 1024 * 1024) return notify("请选择小于 64 MiB 的文件");
  if (changed && !confirm("当前更改尚未下载，继续打开会丢失这些更改。继续吗？")) return;
  fileBusy = true;
  status();
  try {
    const data = file ? new Uint8Array(await file.arrayBuffer()) : "";
    const next = await call(kind, "", [], data);
    $("name").value = file ? file.name.replace(/\.(docx|wordlite|json)$/i, "") :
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
  if (/\.docx$/i.test(file.name)) return replaceDocument("open", file);
  if (/\.(json|wordlite)$/i.test(file.name)) return replaceDocument("load", file);
  notify("支持 DOCX 和 Word Lite 源文件");
}
async function save(kind) {
  if (!state || fileBusy) return;
  fileBusy = true;
  status();
  const { generation } = state;
  try {
    const png = kind === "png", source = kind === "save";
    const result = png ? await call("render", "", [current, generation]) : await call(kind);
    const content = source ? result.source : result.bytes;
    if (!content) throw new Error("页面已变化，请重试");
    const type = source ? "application/json" : png ? "image/png" : docx;
    const extension = source ? ".wordlite" : png ? "-" + (current + 1) + ".png" : ".docx";
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([content], { type }));
    a.download = ($("name").value.trim() || "未命名文档") + extension;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    if (!png && generation === state.generation) changed = false;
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
  else if (kind === "new" || kind === "example") replaceDocument(kind);
  else if (kind) save(kind);
};
window.ondragover = event => { event.preventDefault(); };
window.ondrop = event => { event.preventDefault(); openFile(event.dataTransfer.files[0]); };
window.onbeforeunload = event => {
  if (changed) { event.preventDefault(); event.returnValue = ""; }
};
