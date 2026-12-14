const $ = (id) => document.getElementById(id);
const small = window.matchMedia("(max-width: 900px)");
const DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

let info = null;
let docs = [];
let turns = [];
let busy = false;
let run = 0; // goes up when the chat is cleared, so a late reply to an old question is dropped
let returnTo = null;

/** Make an element. Text always goes in as text, never as HTML. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...children);
  return node;
}

const telLink = (number) => "tel:" + number.replace(/[^\d+]/g, "");
const view = () => document.body.dataset.view;

async function getJson(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong on our side.");
  }
  return data;
}

const post = (url, body) => getJson(url, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

/* ---- Opening hours ---- */

function clock(time) {
  const [hour, minute] = time.split(":").map(Number);
  return `${hour % 12 || 12}${minute ? `.${String(minute).padStart(2, "0")}` : ""} ${hour < 12 ? "am" : "pm"}`;
}

/** The clinic's local day and time, whatever time zone the visitor is in. */
function openStatus(now = new Date()) {
  const local = (date) => Object.fromEntries(new Intl.DateTimeFormat("en-CA", {
    timeZone: info.timezone, year: "numeric", month: "2-digit", day: "2-digit",
    weekday: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).formatToParts(date).map((p) => [p.type, p.value]));
  for (let ahead = 0; ahead < 8; ahead += 1) {
    const day = local(new Date(now.getTime() + ahead * 86400000));
    const key = day.weekday.slice(0, 3).toLowerCase();
    const hours = info.closed_dates.includes(`${day.year}-${day.month}-${day.day}`) ? null : info.hours[key];
    if (!hours) continue;
    const time = `${day.hour}:${day.minute}`;
    if (ahead === 0 && time >= hours[1]) continue;
    if (ahead === 0 && time >= hours[0]) return { open: true, text: `Open until ${clock(hours[1])}` };
    const when = ["today", "tomorrow"][ahead] || DAY_NAMES[DAYS.indexOf(key)];
    return { open: false, text: `Closed now, opens ${when} at ${clock(hours[0])}` };
  }
  return { open: false, text: "" };
}

/* ---- Document desk ---- */

async function loadDocuments() {
  docs = await getJson("/api/documents");
}

function showShelf() {
  $("all-docs").hidden = true;
  $("reader-title").textContent = "Clinic documents";
  $("reader-body").replaceChildren(el("div", { class: "shelf" }, ...docs.map((doc) => {
    const topics = doc.sections.slice(0, 4).map((s) => s.heading).join(", ").replaceAll("?,", "?");
    return el("button", { type: "button", onclick: () => { showDocument(doc.file); $("reader-body").focus(); } },
      el("b", {}, doc.title),
      el("span", {}, `Updated ${doc.updated}`),
      el("span", { class: "topics" }, doc.sections.length > 4 ? `${topics} and more` : topics));
  })));
  $("reader-body").scrollTop = 0;
}

/** Open a document and mark the sections an answer relies on. */
function showDocument(file, marked = [], focusSection = marked[0]) {
  const doc = docs.find((d) => d.file === file);
  if (!doc) return;
  $("all-docs").hidden = false;
  $("reader-title").textContent = doc.title;
  let target = null;
  const page = el("article", { class: "page" },
    el("h2", {}, doc.title),
    el("p", { class: "meta" }, el("span", {}, `Updated ${doc.updated}`),
      el("a", { href: `/documents/${encodeURIComponent(doc.file)}`, target: "_blank", rel: "noopener" }, "Open the original file")));
  doc.sections.forEach((section, i) => {
    const node = el("section", {}, el("h3", {}, section.heading),
      ...section.paragraphs.map((text) => el("p", {}, marked.includes(i) ? el("mark", {}, text) : text)));
    if (i === focusSection) target = node;
    page.append(node);
  });
  const body = $("reader-body");
  body.replaceChildren(page);
  body.scrollTop = target ? page.offsetTop + target.offsetTop - body.clientHeight * 0.22 : 0;
}

/** The desk covers the page on phones and on the first screen. Beside the chat it is always there. */
const deskSlides = () => small.matches || view() === "home";

function setDesk(open) {
  $("reader").classList.toggle("open", open);
  $("talk").inert = open;
  $("top").inert = open;
}

function openDesk(from) {
  if (!deskSlides()) return;
  returnTo = from;
  setDesk(true);
  $("close-docs").focus();
}

function closeDesk() {
  if (!$("reader").classList.contains("open")) return;
  setDesk(false);
  returnTo?.focus();
}

/** Show a source, marking every section of the same document that the answer used. */
function showSource(source, all) {
  const marked = all.filter((s) => s.file === source.file).map((s) => s.section);
  showDocument(source.file, marked, source.section);
}

/* ---- Answers ---- */

function contactRow(kind) {
  const urgent = { emergency: info.emergency, crisis: info.helpline.phone }[kind];
  if (urgent) {
    return el("div", { class: "contact" }, el("a", { class: "call", href: telLink(urgent) }, `Call ${urgent}`));
  }
  return el("div", { class: "contact" },
    el("a", { class: "call", href: telLink(info.phone) }, `Call ${info.phone}`),
    el("a", { href: `mailto:${info.email}` }, info.email),
    el("small", {}, openStatus().text || `Phone lines: ${info.phone_hours}`));
}

function relatedRow(label, topics) {
  return el("div", { class: "row" }, el("p", {}, label),
    ...topics.map((topic) => el("button", {
      type: "button",
      onclick: (event) => { showDocument(topic.file, [topic.section]); openDesk(event.currentTarget); },
    }, topic.heading)));
}

/** Questions to ask next, offered after a greeting. */
function starterRow() {
  return el("div", { class: "row" }, ...info.starters.slice(0, 3).map((q) =>
    el("button", { type: "button", onclick: () => ask(q) }, q)));
}

function feedbackRow(question, result) {
  const row = el("div", { class: "row" });
  const vote = (helpful) => async () => {
    const save = $("save").checked;
    const sections = (result.sources.length ? result.sources : result.related).map((s) => [s.file, s.section]);
    row.replaceChildren(el("p", { role: "status" }, "Sending your vote"));
    try {
      await post("/api/feedback", { helpful, question, sections, save });
      row.firstChild.textContent = save
        ? "Thank you. The clinic will see this question."
        : "Thank you. We kept your vote, not your question.";
    } catch {
      row.firstChild.textContent = "Your vote did not reach us.";
    }
  };
  row.append(el("p", {}, "Did this help?"),
    el("button", { type: "button", onclick: vote(true) }, "Yes"),
    el("button", { type: "button", onclick: vote(false) }, "No"));
  return row;
}

function renderAnswer(entry, question, result) {
  const open = (source) => (event) => { showSource(source, result.sources); openDesk(event.currentTarget); };
  const quote = result.mode === "quote";
  // Conversation is set as plain speech. The huge type is kept for facts from the documents.
  const answer = el("p", { class: quote ? "answer quote" : result.kind === "chat" ? "answer say" : "answer" });
  result.parts.forEach((part, i) => {
    if (i) answer.append(" ");
    answer.append(part.text);
    for (const n of part.sources) {
      const source = result.sources[n - 1];
      answer.append(el("button", {
        type: "button", class: "cite", title: `${source.title}: ${source.heading}`,
        "aria-label": `Source ${n}: ${source.title}, ${source.heading}`, onclick: open(source),
      }, String(n)));
    }
  });
  if (result.kind === "emergency") entry.classList.add("urgent");
  if (result.short) {
    const size = result.short.length > 22 ? " long" : "";
    entry.append(el("p", { class: `short${size}${result.kind === "answer" ? "" : " plain"}` }, el("span", {}, result.short)));
  }
  if (quote) entry.append(el("p", { class: "note" }, "Closest match in our documents, word for word:"));
  entry.append(answer);

  if (result.sources.length) {
    entry.append(el("div", { class: "sources" }, ...result.sources.map((source, i) =>
      el("button", { type: "button", class: "source", onclick: open(source) },
        el("span", { class: "num" }, String(i + 1)),
        el("span", {}, el("b", {}, `${source.title}: ${source.heading}`), " ",
          el("small", {}, `updated ${source.updated}`))))));
    if (!small.matches) showSource(result.sources[0], result.sources);
  }
  if (["unknown", "advice", "emergency", "crisis"].includes(result.kind) || result.offer === "contact") {
    entry.append(contactRow(result.kind));
  }
  if (result.offer === "starters") entry.append(starterRow());
  if (result.related.length) {
    entry.append(relatedRow(result.kind === "unknown" ? "Closest topics we do have" : "Also in the documents", result.related));
  }
  if (["answer", "unknown"].includes(result.kind)) entry.append(feedbackRow(question, result));
}

/** Switch between the first screen and the conversation, gliding the question box into place. */
async function setView(next) {
  if (view() === next) return;
  const change = () => { document.body.dataset.view = next; };
  if (document.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches && !document.hidden) {
    await document.startViewTransition(change).updateCallbackDone;
  } else {
    change();
  }
}

async function ask(question) {
  question = question.trim();
  if (!question || busy || !info) return;
  busy = true;
  const mine = run;
  $("send").disabled = true;

  const waiting = el("p", { class: "waiting busy" }, el("span", {}, `Reading the clinic's ${docs.length} documents`));
  const entry = el("article", { class: "entry" }, el("h2", {}, question), waiting);
  $("log").append(entry);
  if (view() === "home") showShelf();
  await setView("chat");
  fitBox();
  entry.scrollIntoView({ block: "start" });

  try {
    const result = await post("/api/ask", { question, history: turns.slice(-8), save: $("save").checked });
    // Staff may have added a document since this page opened.
    if (result.sources.some((s) => !docs.find((d) => d.file === s.file))) await loadDocuments();
    if (mine !== run) return;
    waiting.remove();
    renderAnswer(entry, question, result);
    turns.push({ question, answer: result.parts.map((p) => p.text).join(" ").slice(0, 2000) });
  } catch (error) {
    if (mine !== run) return;
    waiting.className = "waiting";
    waiting.textContent = error instanceof TypeError
      ? "We can't reach the clinic's server. Check your connection and try again."
      : error.message;
    entry.append(el("button", {
      type: "button", class: "retry",
      onclick: () => { if (!busy) { entry.remove(); ask(question); } },
    }, "Try again"));
  } finally {
    if (mine === run) {
      busy = false;
      $("send").disabled = false;
      entry.scrollIntoView({ block: "start" });
    }
  }
}

/* ---- Page ---- */

function fitBox() {
  const box = $("question");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight}px`;
}

function submit() {
  const question = $("question").value;
  if (!question.trim() || busy || !info) return;
  $("question").value = "";
  ask(question);
  fitBox();
}

$("form").addEventListener("submit", (event) => { event.preventDefault(); submit(); });
$("question").addEventListener("input", fitBox);
$("question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); submit(); }
});
$("clear").addEventListener("click", async () => {
  run += 1;
  turns = [];
  busy = false;
  $("send").disabled = false;
  await setView("home");
  $("log").replaceChildren();
  fitBox();
  $("question").focus();
});
$("all-docs").addEventListener("click", () => { showShelf(); $("reader-body").focus(); });
$("show-docs").addEventListener("click", (event) => { showShelf(); openDesk(event.currentTarget); });
$("close-docs").addEventListener("click", closeDesk);
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  if ($("reader").classList.contains("open")) closeDesk();
  else if (window !== window.parent) window.parent.postMessage("faqbot:close", "*"); // in the website widget
});
small.addEventListener("change", () => { if (!deskSlides()) setDesk(false); });

async function start() {
  try {
    [info] = await Promise.all([getJson("/api/info"), loadDocuments()]);
  } catch {
    $("starters").replaceChildren(el("li", {}, "We can't reach the clinic's server. Reload the page to try again."));
    return;
  }
  document.title = `Ask ${info.name}`;
  document.querySelector("[data-name]").textContent = info.name;
  document.querySelector("[data-demo]").textContent = info.demo_notice || "";
  $("hours").textContent = openStatus().text;
  const call = document.querySelector("[data-call]");
  call.href = telLink(info.phone);
  call.textContent = `Call ${info.phone}`;
  $("starters").replaceChildren(...info.starters.map((q) =>
    el("li", {}, el("button", { type: "button", onclick: () => ask(q) }, q))));
  showShelf();
  if (!small.matches && window === window.parent) $("question").focus();
}

start();
