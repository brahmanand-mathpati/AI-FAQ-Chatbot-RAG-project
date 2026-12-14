/* Puts the chat on any website with one line:
   <script src="https://your-bot-address/static/widget.js" defer></script>
   Optional: data-label="Ask the clinic" sets the button text. */
(() => {
  const script = document.currentScript;
  const bot = new URL(script.src).origin;
  const host = document.createElement("div");
  const root = host.attachShadow({ mode: "open" }); // keeps the website's styles and ours apart
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(`
    :host { all: initial; }
    button { font: 600 17px/1.2 system-ui, sans-serif; cursor: pointer; border: 0; color: #fff; background: #14502c; }
    button:hover { background: #0c3a1e; }
    button:focus-visible { outline: 3px solid #ffce2e; outline-offset: 2px; }
    .open { position: fixed; right: 20px; bottom: 20px; z-index: 2147483000; padding: 16px 22px; border-radius: 14px; box-shadow: 0 10px 30px -8px rgb(16 48 28 / .55); }
    .panel { position: fixed; right: 20px; bottom: 20px; z-index: 2147483001; display: flex; flex-direction: column; width: 420px; height: min(720px, calc(100dvh - 40px)); overflow: hidden; border-radius: 18px; background: #d3eab8; box-shadow: 0 24px 70px -16px rgb(16 48 28 / .6); }
    .close { align-self: stretch; padding: 13px 20px; text-align: right; }
    .close:focus-visible { outline-offset: -5px; }
    iframe { flex: 1; width: 100%; border: 0; }
    [hidden] { display: none; }
    @media (max-width: 520px) { .panel { inset: 0; width: auto; height: auto; border-radius: 0; } }
  `);
  root.adoptedStyleSheets = [sheet];

  const make = (tag, className, props) => Object.assign(document.createElement(tag), { className, ...props });
  const label = script.dataset.label || "Ask a question";
  const opener = make("button", "open", { type: "button", textContent: label });
  const panel = make("div", "panel", { hidden: true });
  const closer = make("button", "close", { type: "button", textContent: "Close" });
  let frame = null;
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", label);
  panel.append(closer);

  const close = () => { panel.hidden = true; opener.hidden = false; opener.focus(); };
  opener.addEventListener("click", () => {
    if (!frame) { // the chat loads only when somebody opens it
      frame = make("iframe", "", { src: `${bot}/`, title: label });
      panel.append(frame);
    }
    panel.hidden = false;
    opener.hidden = true;
    closer.focus();
  });
  closer.addEventListener("click", close);
  panel.addEventListener("keydown", (event) => { if (event.key === "Escape") close(); });
  window.addEventListener("message", (event) => {
    if (frame && event.source === frame.contentWindow && event.data === "faqbot:close") close();
  });

  root.append(opener, panel);
  document.body.append(host);
})();
