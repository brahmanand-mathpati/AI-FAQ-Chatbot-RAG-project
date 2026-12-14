const $ = (id) => document.getElementById(id);
let token = sessionStorage.getItem("staff") || "";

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

async function call(url, options = {}) {
  const response = await fetch(url, { ...options, headers: { Authorization: `Bearer ${token}` } });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again.");
  }
  return data;
}

function say(text, bad = false) {
  $("status").textContent = text;
  $("status").classList.toggle("bad", bad);
}

const facts = (rows) => rows.flatMap(([name, value]) => [el("dt", {}, name), el("dd", {}, String(value))]);
const score = (value, unit) => el("p", { class: "score" }, `${value} `, el("small", {}, unit));

async function refresh() {
  const data = await call("/api/staff/overview");
  $("files").replaceChildren(...data.documents.map((doc) => el("li", {},
    el("div", {}, el("b", {}, doc.title), el("span", {}, `${doc.file}, ${doc.sections} sections, updated ${doc.updated}`)),
    el("button", { type: "button", class: "link", "aria-label": `Remove ${doc.title}`, onclick: () => remove(doc) }, "Remove"))));
  $("asked").replaceChildren(...(data.unanswered.length
    ? data.unanswered.map((item) => el("li", {}, item.question))
    : [el("li", {}, "None saved yet.")]));

  const { yes, no, weak_topics: weak } = data.feedback;
  $("votes").replaceChildren(...(yes + no
    ? [score(yes, `of ${yes + no} said yes`),
       ...(weak.length ? [el("p", { class: "lead" }, "Topics behind the No votes:"),
         el("ul", { class: "asked" }, ...weak.map(([topic, count]) => el("li", {}, `${topic} (${count})`)))] : [])]
    : [el("p", { class: "lead" }, "No votes yet. Visitors see Yes and No under each answer.")]));

  const t = data.report;
  $("test").replaceChildren(...(t
    ? [score(t.correct, `of ${t.questions} answered correctly`),
       el("dl", { class: "facts" }, ...facts([
         ["Trap questions it fell for", `${t.invented} of ${t.traps}`],
         ["Answered within 5 seconds", `${t.under_5s} of ${t.total}`],
         ["Answered by", t.answered_by], ["Run on", t.run_at.replace("T", " ")]]))]
    : [el("p", { class: "lead" }, "Not run yet. Run python -m tests.score on the server.")]));
  $("usage").replaceChildren(...facts([
    ["AI model", data.model || "None, quoting documents"],
    ["Questions sent to it", `${data.usage.calls} of ${data.usage.cap}`],
    ["Tokens used", data.usage.tokens.toLocaleString("en-IN")]]));
  $("gate").hidden = true;
  $("panel").hidden = false;
  $("sign-out").hidden = false;
}

async function remove(doc) {
  if (!confirm(`Remove "${doc.title}"? The bot will stop using it, and the file will be deleted.`)) return;
  say(`Removing ${doc.file}`);
  try {
    await call(`/api/staff/documents/${encodeURIComponent(doc.file)}`, { method: "DELETE" });
    await refresh();
    say(`Removed ${doc.file}.`);
  } catch (error) {
    say(error.message, true);
  }
}

$("upload").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const file = $("file").files[0];
  const button = form.querySelector("button");
  button.disabled = true;
  say(`Reading ${file.name}`);
  const body = new FormData();
  body.append("file", file);
  try {
    const result = await call("/api/staff/documents", { method: "POST", body });
    await refresh();
    form.reset();
    say(`Added ${result.file}. The bot can use it now.`);
  } catch (error) {
    say(error.message, true);
  }
  button.disabled = false;
});

$("sign-in").addEventListener("submit", async (event) => {
  event.preventDefault();
  token = $("password").value;
  $("gate-status").textContent = "";
  try {
    await refresh();
    sessionStorage.setItem("staff", token);
    $("password").value = "";
  } catch (error) {
    $("gate-status").textContent = error.message;
  }
});

$("sign-out").addEventListener("click", () => { sessionStorage.removeItem("staff"); location.reload(); });

$("snippet").textContent = `<script src="${location.origin}/static/widget.js" defer></script>`;
fetch("/api/info").then((r) => r.json()).then((info) => { document.querySelector("[data-name]").textContent = info.name; }).catch(() => {});
if (token) refresh().catch(() => sessionStorage.removeItem("staff"));
