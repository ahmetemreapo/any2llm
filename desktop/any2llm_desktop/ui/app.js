"use strict";
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const main = $("#screen");
const STEP = {docs: 1, task: 2, work: 3, result: 3};

const state = {
  info: null, screen: "home", job: "check", sources: [], found: null, pending: false, selected: new Set(), error: "", errorKey: "",
  options: {recursive: true, exclude: "", include_sensitive: false, ocr: false, ocr_lang: ""},
  answer: "", task: "", preset: "", limit: "", output: "",
  question: "", ai: null, api: "", model: "", context: "", askChecks: true,
  result: null, current: 0, run: 0, back: "home", mcp: "",
};

/* Texts */
const esc = value => String(value).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const words = () => STRINGS[state.info.lang] || STRINGS.en;
const fill = (text, data = {}) => text.replace(/\{(\w+)\}/g, (whole, key) => key in data ? data[key] : whole);
const t = (key, data) => fill(words()[key] ?? STRINGS.en[key], data);
const T = (key, data) => esc(t(key, data));
const icon = name => `<svg class="i" aria-hidden="true"><use href="#${name}"/></svg>`;
const say = text => { $("#live").textContent = text; };
function size(bytes) {
  const units = ["B", "KB", "MB", "GB"];
  let unit = 0;
  while (bytes >= 1000 && unit < 3) { bytes /= 1000; unit++; }
  return `${bytes.toLocaleString(state.info.lang, {maximumFractionDigits: bytes < 10 && unit ? 1 : 0})} ${units[unit]}`;
}
function ranges(pages) {
  const parts = [];
  for (const page of pages) {
    const last = parts.at(-1);
    if (last && last[1] === page - 1) last[1] = page; else parts.push([page, page]);
  }
  return parts.map(([a, b]) => a === b ? a : `${a}-${b}`).join(", ");
}

/* Engine calls. Returns the result, or null after showing the error or a cancelled run. */
async function call(name, ...args) {
  let reply;
  try {
    reply = await pywebview.api[name](...args);
  } catch (error) {
    console.error(error);
    reply = {error: "", key: "generic"};
  }
  if (reply.cancelled) return null;
  if ("error" in reply) {
    state.errorKey = reply.key;
    const text = words().errors[reply.key];
    state.error = text ? fill(text, {detail: reply.detail || ""}) : reply.error;
    return null;
  }
  return reply.ok;
}
const errorBox = () => state.error ? `<div class="error" role="alert">${icon("alert")}<div>${esc(state.error)}</div></div>` : "";

/* Navigation */
function show(screen, {keepError = false, forward = true} = {}) {
  if (!keepError) state.error = state.errorKey = "";
  const moved = screen !== state.screen;
  // Leaving a screen drops whatever it was still waiting for.
  if (moved) state.run++;
  const focused = moved ? "" : focusKey(document.activeElement);
  state.screen = screen;
  document.documentElement.lang = state.info.lang;
  document.documentElement.dir = ["ar", "ur"].includes(state.info.lang) ? "rtl" : "ltr";
  $("#restart").textContent = t("restart");
  $("#restart").hidden = !STEP[screen];
  $("#settings").innerHTML = icon("gear") + T("settings");
  $("#settings").hidden = ["work", "settings"].includes(screen);
  const step = STEP[screen];
  $("#steps").hidden = !step;
  $("#steps").setAttribute("aria-label", t("step", {n: step}));
  $$("#steps i").forEach((bar, index) => bar.classList.toggle("on", index < step));
  main.innerHTML = `<div class="col${moved ? " enter" : ""}" style="--dir:${forward ? 1 : -1}">${SCREENS[screen]()}</div>`;
  if (moved) { main.scrollTop = 0; main.focus({preventScroll: true}); }
  WIRES[screen]?.();
  if (focused) $(focused, main)?.focus({preventScroll: true});
  if (state.error) $(".error", main)?.scrollIntoView({block: "nearest"});
}
/* A selector that finds the same control after the screen is drawn again. */
function focusKey(node) {
  if (!main.contains(node)) return "";
  if (node.id) return `#${node.id}`;
  return node.name ? `[name="${node.name}"][value="${node.value}"]` : "";
}
const back = screen => show(screen, {forward: false});
const on = (selector, event, handler) => $$(selector, main).forEach(node => node.addEventListener(event, handler));
const click = (selector, handler) => on(selector, "click", handler);
function bind(selector, target, key) {
  on(selector, "input", event => { target[key] = event.target.type === "checkbox" ? event.target.checked : event.target.value; });
}
async function copy(text, button) {
  const label = button.innerHTML;
  const copied = await pywebview.api.copy(text).catch(() => false);
  say(t(copied ? "copied" : "copyFailed"));
  button.textContent = t(copied ? "copied" : "copyFailed");
  setTimeout(() => { button.innerHTML = label; }, 2200);
}

/* Documents */
async function scan(previous = state.sources) {
  const run = ++state.run;
  if (!state.sources.length) {
    Object.assign(state, {found: null, pending: false, output: ""});
    state.selected.clear();
    return show("docs");
  }
  const {recursive, exclude, include_sensitive} = state.options;
  const dropped = new Set((state.found?.files || []).map(file => file.name).filter(name => !state.selected.has(name)));
  $("#scanning", main)?.removeAttribute("hidden");
  const patterns = exclude.split(",").map(part => part.trim()).filter(Boolean);
  state.pending = true;
  const found = await call("scan", state.sources, {recursive, exclude: patterns, include_sensitive});
  if (run !== state.run) return;
  state.pending = false;
  if (found) {
    state.error = "";
    state.found = found;
    state.selected = new Set(found.files.map(file => file.name).filter(name => !dropped.has(name)));
    say(t("selected", {n: state.selected.size, total: found.files.length}));
  } else state.sources = previous;
  show("docs", {keepError: true});
}
function addSources(paths) {
  if (!paths.length) return;
  const previous = state.sources;
  state.sources = [...new Set([...previous, ...paths])];
  scan(previous);
}
const selection = () => state.found ? state.found.files.map(file => file.name).filter(name => state.selected.has(name)) : [];
const ocrLang = () => state.options.ocr ? state.options.ocr_lang.trim() || (state.info.lang === "tr" ? "tur" : "eng") : null;
const skippedList = (items, open = false) => items.length ? `<details ${open ? "open" : ""}><summary>${T("skipped", {n: items.length})}</summary><div class="stack"><ul class="plain small">${
  items.slice(0, 200).map(item => `<li><b>${esc(item.name)}</b>: ${esc(item.text)}<br><span class="soft">${esc(words().help[item.reason] || item.help)}</span></li>`).join("")}</ul></div></details>` : "";

/* Work */
async function work(title, name, ...args) {
  state.working = title;
  show("work");
  const run = state.run;
  const result = await call(name, ...args);
  if (run !== state.run) return;
  if (!result) return show("task", {keepError: true, forward: false});
  state.result = result;
  const checks = quotes();
  state.current = Math.max(0, checks.findIndex(item => mood(item) !== "ok"));
  show("result");
}
const stop = () => pywebview.api.cancel();
const start = {
  check() { work(t("reading"), "check", selection(), state.answer, {ocr_lang: ocrLang()}); },
  pack() {
    const max_tokens = parseInt(state.limit, 10) || null;
    work(t("reading"), "pack", selection(), {task: state.task, preset: state.preset || state.info.preset, max_tokens, output: state.output, ocr_lang: ocrLang()});
  },
  ask() {
    work(t("reading"), "ask", selection(), state.question, {
      api: state.api.trim(), model: state.model, context: parseInt(state.context, 10) || null, check: state.askChecks, ocr_lang: ocrLang()});
  },
};
async function findAI() {
  state.ai = null;
  show("task");
  const run = ++state.run;
  const ai = await call("models", state.api.trim());
  if (run !== state.run) return;
  if (ai) {
    state.ai = ai;
    if (!ai.models.includes(state.model)) state.model = ai.model || "";
    if (!ai.models.length) state.error = words().errors.llm_no_models;
  }
  show("task", {keepError: true});
}

/* Citation results */
const quotes = () => (state.job === "ask" ? state.result?.report?.citations : state.result?.citations) || [];
const mood = item => item.status === "verified" ? "ok" : item.status === "no_quote" ? "unsure" : "bad";
const badge = kind => `<span class="state ${kind}">${icon({ok: "yes", bad: "no", unsure: "unsure"}[kind])}</span>`;
const place = item => item.source + (item.first_page ? `, ${t("page", {n: item.last_page && item.last_page !== item.first_page ? `${item.first_page}-${item.last_page}` : item.first_page})}` : "");
const verdict = item => t(item.status, {page: item.found_page, file: item.found_file + (item.found_page ? `, ${t("page", {n: item.found_page})}` : "")});
function headline(items) {
  const wrong = items.filter(item => mood(item) === "bad").length;
  const unsure = items.filter(item => mood(item) === "unsure").length;
  const parts = [];
  if (wrong) parts.push(wrong === 1 ? t("fixOne") : t("fixMany", {n: wrong}));
  if (unsure) parts.push(unsure === 1 ? t("unsureOne") : t("unsureMany", {n: unsure}));
  return parts.join(t("and")) || t("allGood");
}
function quoteCard() {
  const items = quotes(), item = items[state.current], kind = mood(item);
  return `<div class="one ${kind}"><div class="say">${badge(kind)}${esc(verdict(item))}</div>${item.quote ? `<q>${esc(item.quote)}</q>` : ""}<span>${esc(place(item))}</span></div>`;
}
const quoteView = () => `<div id="card">${quoteCard()}</div>
  ${quotes().length > 1 ? `<div class="foot"><button class="btn" id="prev">${T("prev")}</button><span class="soft" id="count"></span><button class="btn" id="following">${T("following")}</button></div>
  <ul class="quotes">${quotes().map((item, index) => `<li><button data-quote="${index}">${badge(mood(item))}<span class="q">${esc(item.quote || verdict(item))}</span><span class="soft small">${esc(place(item))}</span></button></li>`).join("")}</ul>` : ""}
  <p class="note">${icon("alert")}<span>${T("limits")}</span></p>`;
function wireQuotes() {
  const items = quotes();
  if (!items.length) return;
  const pick = index => {
    state.current = index;
    $("#card", main).innerHTML = quoteCard();
    if (items.length < 2) return;
    $("#count", main).textContent = t("quoteOf", {n: index + 1, total: items.length});
    $("#prev", main).disabled = index === 0;
    $("#following", main).disabled = index === items.length - 1;
    $$("[data-quote]", main).forEach((node, position) => node.setAttribute("aria-current", position === index));
  };
  const move = step => {
    pick(state.current + step);
    say(verdict(items[state.current]));
    // A disabled button loses the keyboard focus, so pass it to the other one.
    if ($("#prev", main).disabled) $("#following", main).focus();
    if ($("#following", main).disabled) $("#prev", main).focus();
  };
  pick(state.current);
  click("#prev", () => move(-1));
  click("#following", () => move(1));
  click("[data-quote]", event => { say(verdict(items[+event.currentTarget.dataset.quote])); pick(+event.currentTarget.dataset.quote); $("#card", main).scrollIntoView({block: "nearest"}); });
}

/* The few Markdown marks that AI answers use. The text is escaped first. */
function rich(text) {
  const inline = line => esc(line).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  let html = "", list = "";
  const close = () => { if (list) html += `</${list}>`; list = ""; };
  for (const line of text.split("\n")) {
    const heading = line.match(/^#{1,6}\s+(.+)/), bullet = line.match(/^\s*[-*•]\s+(.+)/), numbered = line.match(/^\s*(\d+)[.)]\s+(.+)/);
    if (bullet || numbered) {
      const kind = bullet ? "ul" : "ol";
      if (list !== kind) { close(); html += `<${kind}>`; list = kind; }
      html += bullet ? `<li>${inline(bullet[1])}</li>` : `<li value="${numbered[1]}">${inline(numbered[2])}</li>`;
      continue;
    }
    if (!line.trim()) continue;
    close();
    html += heading ? `<h3>${inline(heading[1])}</h3>` : `<p>${inline(line)}</p>`;
  }
  close();
  return html;
}

/* Screens */
const sizes = (name, value) => `<div class="sizes" role="radiogroup" aria-label="${T("size")}">${Object.keys(state.info.presets).map(key =>
  `<label><input type="radio" name="${name}" value="${key}" ${key === value ? "checked" : ""}><span>${T(key)}<small>${T(key + "Help")}</small></span></label>`).join("")}</div>`;
const tick = (id, key, help, checked) => `<label class="tick"><input type="checkbox" id="${id}" ${checked ? "checked" : ""}><span>${T(key)}${help ? `<small>${T(help)}</small>` : ""}</span></label>`;
const field = (id, key, help, value, attributes = 'type="text"') => `<label class="field">${T(key)}<input id="${id}" ${attributes} value="${esc(value)}" autocomplete="off" spellcheck="false">${help ? `<small>${T(help)}</small>` : ""}</label>`;
const foot = (run, disabled) => `<div class="foot"><button class="btn" id="back">${T("back")}</button><button class="btn go" id="run" ${disabled ? "disabled" : ""}>${T(run)}</button></div>`;

const SCREENS = {
  home: () => `<h1>${T("home")}</h1><div>${["check", "pack", "ask"].map(job =>
    `<button class="door" data-job="${job}"><span class="ic">${icon(job)}</span><span><strong>${T(job)}</strong><span class="soft">${T(job + "Help")}</span></span>${icon("next")}</button>`).join("")}</div>
    ${errorBox()}<div class="foot"><span class="soft">${T("privacy")}</span><button class="link" id="demo">${T("demo")}</button></div>`,

  docs() {
    const {found, options} = state, files = found?.files || [];
    const picker = found ? `<div class="row"><button class="btn" id="files">${T("addFiles")}</button><button class="btn" id="folder">${T("addFolder")}</button><button class="link" id="clear" style="margin-inline-start:auto">${T("clear")}</button></div>`
      : `<div class="drop">${icon("in")}<b>${T("dropHere")}</b><div class="row"><button class="btn go" id="files">${T("chooseFiles")}</button><button class="btn" id="folder">${T("chooseFolder")}</button></div><span class="small">${T("kinds")}</span></div>`;
    const list = !found ? "" : files.length ? `<div class="stack"><div class="foot"><span class="soft" id="count"></span><button class="link" id="toggle"></button></div>
      <ul class="files">${files.map((file, index) => `<li><label><input type="checkbox" data-file="${index}" ${state.selected.has(file.name) ? "checked" : ""}><span class="name">${esc(file.name)}</span><span class="soft small">${size(file.size)}</span></label></li>`).join("")}</ul></div>`
      : `<p>${T("noFiles")}</p>`;
    return `<h1>${T(found ? "ready" : "add")}</h1>${errorBox()}<p class="soft" id="scanning" hidden>${T("scanning")}</p>${list}${picker}
      ${found ? skippedList(found.skipped, !files.length) : ""}
      <details id="options" ${state.optionsOpen ? "open" : ""}><summary>${T("options")}</summary><div class="stack">
        ${tick("recursive", "recursive", "", options.recursive)}${tick("include_sensitive", "sensitive", "sensitiveHelp", options.include_sensitive)}
        ${tick("ocr", "ocr", "ocrHelp", options.ocr)}<div id="ocrlang" ${options.ocr ? "" : "hidden"}>${field("ocr_lang", "ocrLang", "ocrLangHelp", options.ocr_lang || ocrLang() || "")}</div>
        ${field("exclude", "exclude", "excludeHelp", options.exclude)}</div></details>
      ${foot("next", true)}`;
  },

  task() {
    if (state.job === "check") return `<h1>${T("checkTitle")}</h1><p class="soft">${T("checkLead")}</p>${errorBox()}
      <textarea id="answer" rows="9" aria-label="${T("checkTitle")}" placeholder="${T("checkPlaceholder")}">${esc(state.answer)}</textarea>
      <div class="note">${icon("alert")}<span>${T("formatLead")}<br><button class="link" id="format">${T("formatCopy")}</button></span></div>${foot("checkRun")}`;
    if (state.job === "pack") return `<h1>${T("packTitle")}</h1><p class="soft">${T("packLead")}</p>${errorBox()}
      <textarea id="tasktext" rows="4" aria-label="${T("packTitle")}" placeholder="${T("packPlaceholder")}">${esc(state.task)}</textarea>
      <div class="stack"><h2>${T("size")}</h2>${sizes("preset", state.preset || state.info.preset)}</div>
      <div class="stack"><h2>${T("output")}</h2><div class="row"><span class="path soft" style="flex:1">${esc(state.output || state.found.output)}</span><button class="btn" id="output">${T("change")}</button></div></div>
      <details ${state.errorKey === "limit_error" ? "open" : ""}><summary>${T("options")}</summary><div class="stack">${field("limit", "limit", "limitHelp", state.limit, 'type="number" min="1"')}</div></details>${foot("packRun")}`;
    const {ai} = state;
    const chooser = ai?.models.length ? `<label class="field">${T("model")}<select id="model">${ai.models.map(name => `<option ${name === state.model ? "selected" : ""}>${esc(name)}</option>`).join("")}</select></label>`
      : state.error ? `<div><button class="btn" id="retry">${T("retry")}</button></div>` : `<p class="soft">${T("findingAI")}</p>`;
    return `<h1>${T("askTitle")}</h1>${errorBox()}
      <textarea id="question" rows="4" aria-label="${T("askTitle")}" placeholder="${T("askPlaceholder")}">${esc(state.question)}</textarea>${chooser}
      ${ai?.warning ? `<p class="note">${icon("alert")}<span>${esc(ai.warning)}</span></p>` : ""}
      <details ${state.api || state.errorKey === "ask_context_small" ? "open" : ""}><summary>${T("options")}</summary><div class="stack">${tick("askchecks", "askChecks", "", state.askChecks)}
        ${field("api", "api", "apiHelp", state.api)}<div><button class="btn" id="connect">${T("connect")}</button></div>
        ${field("context", "context", "contextHelp", state.context, 'type="number" min="2048"')}</div></details>${foot("askRun")}`;
  },

  work: () => `<div class="stack workhead"><h1 id="worktitle">${esc(state.working)}</h1><div class="bar"><i id="progress"></i></div><div class="foot"><p class="soft" id="detail" style="overflow-wrap:anywhere"></p><button class="btn" id="cancel">${T("cancel")}</button></div></div>
    <div class="answer live" id="stream" hidden></div>`,

  result() {
    const {result} = state;
    if (state.job === "check") return !quotes().length ? `<h1>${T("nothing")}</h1><p class="soft">${T("nothingLead")}</p><pre>${T("formatText")}</pre>${skippedList(result.skipped, true)}
        <div class="foot"><button class="btn" id="again">${T("another")}</button><button class="btn go" id="format">${T("formatCopy")}</button></div>`
      : `<h1>${esc(headline(quotes()))}</h1>${quoteView()}${skippedList(result.skipped)}<div class="foot"><button class="btn" id="again">${T("another")}</button><button class="btn go" id="finish">${T("done")}</button></div>`;
    if (state.job === "ask") return `<h1>${T("answer")}</h1><p class="soft">${esc(state.question)}</p><div class="answer">${rich(result.answer || t("noAnswer"))}</div>
      ${result.report ? `<h2>${T("answerCheck")}: ${esc(quotes().length ? headline(quotes()) : t("nothing"))}</h2>${quotes().length ? quoteView() : ""}` : ""}${skippedList(result.skipped)}
      <p class="soft small">${esc(result.model)}</p><div class="foot"><button class="btn" id="again">${T("askAgain")}</button><button class="btn go" id="finish">${T("done")}</button></div>`;
    const many = result.batches.length > 1;
    const notes = result.notes.map(note => `<li>${T(note.kind === "sensitive" ? "sensitiveNote" : note.kind, {file: note.file, text: note.text, pages: ranges(note.pages || [])})}</li>`).join("");
    return `<h1>${many ? T("packedMany", {n: result.batches.length}) : T("packedOne")}</h1>${errorBox()}
      <ol class="todo"><li>${T("todoOpen")}</li>
        <li>${T(many ? "todoMany" : "todoOne")}<ul class="files">${result.batches.map(batch => `<li><label style="cursor:default"><span class="name">${esc(batch.name)}</span><span class="soft small">${size(batch.size)}</span></label></li>`).join("")}</ul>
          <div class="row"><button class="btn" id="open">${T("openFolder")}</button><span class="path soft small">${esc(result.folder)}</span></div></li>
        <li>${T("todoPaste")}<div class="row"><button class="btn go" id="prompt">${T("copyPrompt")}</button></div></li>
        ${many ? `<li>${T("todoNext", {word: state.info.continue})}</li>` : ""}<li>${T("todoCheck")}</li></ol>
      ${notes ? `<div class="stack"><h2>${T("look")}</h2><ul class="plain small">${notes}</ul></div>` : ""}${skippedList(result.skipped)}
      <div class="foot"><button class="btn" id="tocheck">${T("checkNow")}</button><button class="btn go" id="finish">${T("done")}</button></div>`;
  },

  settings: () => `<h1>${T("settings")}</h1>${errorBox()}
    <label class="field">${T("language")}<select id="lang">${Object.entries(state.info.languages).map(([code, name]) => `<option value="${code}" ${code === state.info.lang ? "selected" : ""}>${esc(name)}</option>`).join("")}</select></label>
    <div class="stack"><h2>${T("defaultSize")}</h2>${sizes("default", state.info.preset)}</div>${tick("autoopen", "autoOpen", "", state.info.auto_open)}
    <details ${state.mcp ? "open" : ""}><summary>${T("mcp")}</summary><div class="stack"><p class="soft">${T("mcpLead")}</p><div><button class="btn" id="mcpfolder">${T("mcpChoose")}</button></div>
      ${state.mcp ? `<pre>${esc(state.mcp)}</pre><div><button class="btn go" id="mcpcopy">${T("mcpCopy")}</button></div>` : ""}</div></details>
    <div class="foot"><button class="btn" id="back">${T("back")}</button></div>`,
};

const WIRES = {
  home() {
    click(".door", event => {
      state.job = event.currentTarget.dataset.job;
      show("docs");
    });
    click("#demo", async () => {
      const demo = await call("demo");
      if (!demo) return show("home", {keepError: true});
      Object.assign(state, {job: "pack", task: demo.question, question: demo.question, sources: [demo.folder], found: null});
      scan();
    });
  },
  docs() {
    if (state.pending) scan();
    const files = state.found?.files || [];
    const refresh = () => {
      $("#run", main).disabled = !state.selected.size;
      if (!files.length) return;
      $("#count", main).textContent = t("selected", {n: state.selected.size, total: files.length});
      $("#toggle", main).textContent = t(state.selected.size ? "none" : "all");
    };
    refresh();
    on("[data-file]", "change", event => {
      state.selected[event.target.checked ? "add" : "delete"](files[+event.target.dataset.file].name);
      refresh();
    });
    click("#toggle", () => {
      state.selected = new Set(state.selected.size ? [] : files.map(file => file.name));
      $$("[data-file]", main).forEach((box, index) => { box.checked = state.selected.has(files[index].name); });
      refresh();
    });
    click("#files", async () => addSources(await pywebview.api.choose_files()));
    click("#folder", async () => addSources(await pywebview.api.choose_folder()));
    click("#clear", () => { state.sources = []; scan(); });
    $("#options", main).addEventListener("toggle", event => { state.optionsOpen = event.target.open; });
    for (const id of ["recursive", "include_sensitive"]) on(`#${id}`, "change", event => { state.options[id] = event.target.checked; if (state.found) scan(); });
    on("#ocr", "change", event => {
      state.options.ocr = event.target.checked;
      $("#ocrlang", main).hidden = !event.target.checked;
      $("#ocr_lang", main).value = ocrLang() || "";
    });
    bind("#ocr_lang", state.options, "ocr_lang");
    on("#exclude", "change", event => { state.options.exclude = event.target.value; if (state.found) scan(); });
    click("#back", () => back("home"));
    click("#run", () => state.job === "ask" ? findAI() : show("task"));
  },
  task() {
    click("#back", () => back("docs"));
    click("#format", event => copy(t("formatText"), event.currentTarget));
    bind("#answer", state, "answer");
    bind("#tasktext", state, "task");
    bind("#limit", state, "limit");
    bind("#question", state, "question");
    bind("#model", state, "model");
    bind("#api", state, "api");
    bind("#context", state, "context");
    bind("#askchecks", state, "askChecks");
    on("[name=preset]", "change", event => { state.preset = event.target.value; });
    click("#retry, #connect", findAI);
    click("#output", async () => {
      const [folder] = await pywebview.api.choose_folder();
      if (folder) { state.output = folder; show("task"); }
    });
    const input = $("#answer, #question", main), run = $("#run", main);
    const refresh = () => { run.disabled = Boolean(input && !input.value.trim()) || (state.job === "ask" && !state.model) || (state.job === "ask" && !state.ai); };
    input?.addEventListener("input", refresh);
    refresh();
    click("#run", () => {
      const wrong = $("input:invalid", main);
      if (!wrong) return start[state.job]();
      wrong.closest("details").open = true;
      wrong.reportValidity();
    });
    if (state.errorKey === "limit_error") $("#limit", main).focus();
    if (state.errorKey === "ask_context_small") $("#context", main).focus();
  },
  work() {
    // Go back at once. The engine stops after the document it is reading.
    click("#cancel", () => { stop(); say(t("stopped")); back("task"); });
  },
  result() {
    if (state.job !== "pack") wireQuotes();
    click("#format", event => copy(t("formatText"), event.currentTarget));
    click("#again", () => { state.answer = ""; state.question = ""; back("task"); });
    click("#finish", () => { Object.assign(state, {answer: "", task: "", question: ""}); back("home"); });
    click("#open", () => pywebview.api.open_folder(state.result.folder));
    click("#prompt", event => copy(state.result.prompt, event.currentTarget));
    click("#tocheck", () => { state.job = "check"; show("task"); });
    if (state.job === "pack" && state.info.auto_open && !state.result.opened) {
      state.result.opened = true;
      pywebview.api.open_folder(state.result.folder);
    }
  },
  settings() {
    const save = async () => {
      state.error = "";
      const preset = $("[name=default]:checked", main).value;
      const info = {lang: $("#lang", main).value, preset, auto_open: $("#autoopen", main).checked};
      const saved = await call("save_settings", info.lang, info.preset, info.auto_open);
      // Reasons for left-out files come from the engine, so read them again in a new language.
      if (info.lang !== state.info.lang) state.pending = Boolean(state.found);
      state.info = saved || {...state.info, ...info};
      show("settings", {keepError: true});
    };
    on("#lang, [name=default], #autoopen", "change", save);
    click("#mcpfolder", async () => {
      const [folder] = await pywebview.api.choose_folder();
      if (folder) { state.mcp = await pywebview.api.mcp_config(folder); show("settings"); }
    });
    click("#mcpcopy", event => copy(state.mcp, event.currentTarget));
    click("#back", () => back(state.back));
  },
};

/* Events from the engine */
window.onEngine = (kind, data) => {
  if (kind === "dropped") {
    $("#drophint").hidden = true;
    if (state.screen === "work" || !data.length) return;
    if (state.screen !== "docs") show("docs");
    return addSources(data);
  }
  if (state.screen !== "work") return;
  const detail = $("#detail", main), title = $("#worktitle", main), bar = $("#progress", main);
  if (kind === "reading") {
    detail.textContent = t("readingFile", data);
    bar.style.transform = `scaleX(${(data.number - .5) / data.total})`;
  } else if (kind === "packing") {
    bar.parentNode.classList.add("busy");
    title.textContent = t("packing");
    detail.textContent = "";
  } else if (kind === "status") {
    title.textContent = t("thinking");
    detail.textContent = data;
    bar.parentNode.classList.add("busy");
  } else if (kind === "text") {
    const stream = $("#stream", main);
    const following = main.scrollTop + main.clientHeight > main.scrollHeight - 60;
    stream.hidden = false;
    stream.textContent += data;
    if (following) main.scrollTop = main.scrollHeight;
  }
};

/* Drag and drop: the page shows where to drop, the engine receives the real paths. */
let leaving;
addEventListener("dragover", event => {
  event.preventDefault();
  if (state.screen === "work" || !state.info) return;
  clearTimeout(leaving);
  $("#drophint").textContent = t("dropNow");
  $("#drophint").hidden = false;
  leaving = setTimeout(() => { $("#drophint").hidden = true; }, 250);
});
addEventListener("drop", event => event.preventDefault());

$("#brand").addEventListener("click", () => { if (state.screen !== "work") back("home"); });
$("#restart").addEventListener("click", () => {
  if (state.screen === "work") stop();
  Object.assign(state, {sources: [], found: null, pending: false, output: "", answer: "", task: "", question: "", limit: "", result: null});
  state.selected.clear();
  back("home");
});
$("#settings").addEventListener("click", () => { state.back = state.screen; show("settings"); });

async function begin() {
  state.info = (await pywebview.api.info()).ok;
  show("home");
}
if (window.pywebview?.api?.info) begin(); else addEventListener("pywebviewready", begin, {once: true});
