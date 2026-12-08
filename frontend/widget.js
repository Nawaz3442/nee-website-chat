(() => {
  const currentScript = document.currentScript;
  const botUrl = (currentScript?.dataset.botUrl || window.location.origin).replace(/\/$/, "");
  const publicChat = currentScript?.dataset.publicChat === "true";
  const apiKey = publicChat ? "" : currentScript?.dataset.apiKey || "";
  const useStudioKey = !publicChat && currentScript?.dataset.studioKey === "true" && botUrl === window.location.origin;
  const embedded = currentScript?.dataset.embedded === "true";
  const mountSelector = currentScript?.dataset.mount || "";

  const host = document.createElement("div");
  host.id = "twinbot-widget-host";
  const targetParent = mountSelector ? document.querySelector(mountSelector) : document.body;
  (targetParent || document.body).appendChild(host);

  const shadow = host.attachShadow({ mode: "open" });

  const style = document.createElement("style");
  style.textContent = `
    :host {
      all: initial;
      font-family: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color-scheme: light dark;
      --tb-accent: #f59e0b;
      --tb-accent-strong: #fb923c;
      --tb-bg: #ffffff;
      --tb-ink: #171717;
      --tb-muted: #6b7280;
      --tb-border: #e5e7eb;
      --tb-soft-pill: #fffbeb;
      --tb-soft-pill-border: #fde68a;
      --tb-soft-pill-ink: #92400e;
      --tb-btn-surface: #f5f5f4;
      --tb-user-bg: #18181b;
      --tb-user-ink: #ffffff;
      --tb-edge: clamp(10px, 3vw, 22px);
      --tb-floor: calc(var(--tb-edge) + env(safe-area-inset-bottom, 0px));
      --tb-card-floor: calc(var(--tb-floor) + 65px);
      --tb-card-room: calc(100dvh - var(--tb-card-floor) - var(--tb-edge));
    }

    @media (prefers-color-scheme: dark) {
      :host {
        --tb-bg: #16181d;
        --tb-ink: #f3f4f6;
        --tb-muted: #9ca3af;
        --tb-border: #2a2f3a;
        --tb-soft-pill: rgb(245 158 11 / 0.14);
        --tb-soft-pill-border: rgb(251 191 36 / 0.35);
        --tb-soft-pill-ink: #fcd34d;
        --tb-btn-surface: #232730;
        --tb-user-bg: #f59e0b;
        --tb-user-ink: #111827;
      }
    }

    * {
      box-sizing: border-box;
    }

    :is(button, input):focus-visible {
      outline: 2px solid var(--tb-accent);
      outline-offset: 3px;
    }

    .launcher {
      position: fixed;
      inset-block-end: var(--tb-floor);
      inset-inline-end: var(--tb-edge);
      z-index: 2147483000;
      display: inline-flex;
      align-items: center;
      gap: 10px;
      min-block-size: 54px;
      padding: 5px 17px 5px 6px;
      border-radius: 999px;
      border: 1px solid rgb(245 158 11 / 0.35);
      background: var(--tb-bg);
      color: var(--tb-ink);
      font: inherit;
      font-weight: 700;
      font-size: 14px;
      cursor: pointer;
      box-shadow: 0 12px 32px rgb(0 0 0 / 0.16), 0 0 24px rgb(245 158 11 / 0.22);
      transition: transform 0.16s ease, box-shadow 0.16s ease;
    }
    .launcher:hover {
      transform: translateY(-1px);
    }
    .launcher[hidden] {
      display: none;
    }
    .launcher-label {
      overflow: hidden;
      max-inline-size: min(160px, 52vw);
      white-space: nowrap;
      text-overflow: ellipsis;
    }

    .orb {
      position: relative;
      inline-size: 42px;
      block-size: 42px;
      border-radius: 999px;
      flex-shrink: 0;
      background: radial-gradient(circle at 29% 21%, #fff3d2, color-mix(in srgb, var(--tb-accent) 34%, #ffd4b2) 54%, var(--tb-accent));
      border: 1px solid rgb(89 42 25 / 0.18);
      box-shadow: 0 3px 10px color-mix(in srgb, var(--tb-accent) 34%, transparent);
      display: grid;
      place-items: center;
    }
    .orb-sm {
      inline-size: 26px;
      block-size: 26px;
      margin-block-start: 2px;
    }
    .orb-face {
      position: relative;
      inline-size: 100%;
      block-size: 100%;
      color: #492823;
    }
    :host([data-portrait]) .orb::before {
      content: "";
      position: absolute;
      inset: 0;
      border-radius: inherit;
      background: var(--tb-portrait) center / cover no-repeat;
    }
    :host([data-portrait]) .orb-sm .orb-face {
      display: none;
    }
    :host([data-portrait]) .orb:not(.orb-sm) .orb-face {
      position: absolute;
      inset-block-end: -3px;
      inset-inline-end: -3px;
      inline-size: 21px;
      block-size: 21px;
      border: 2px solid var(--tb-bg);
      border-radius: 50%;
      background: #ffd9a5;
    }
    :host([data-expression="talking"]) .orb:not(.orb-sm) .orb-mouth {
      transform-box: fill-box;
      transform-origin: center;
      animation: orb-speak 0.38s ease-in-out infinite alternate;
    }
    @keyframes orb-speak {
      to { transform: scaleY(0.66); }
    }

    .card {
      position: fixed;
      inset-block-end: var(--tb-card-floor);
      inset-inline-end: var(--tb-edge);
      z-index: 2147483000;
      inline-size: min(390px, calc(100vw - 2 * var(--tb-edge)));
      block-size: min(620px, var(--tb-card-room));
      background:
        radial-gradient(120% 42% at 50% 100%, color-mix(in srgb, var(--tb-accent) 16%, transparent), transparent 72%),
        var(--tb-bg);
      color: var(--tb-ink);
      border: 1px solid var(--tb-border);
      border-radius: 24px;
      box-shadow: 0 22px 60px rgb(0 0 0 / 0.18);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .card[hidden] {
      display: none;
    }
    .card.is-expanded {
      inline-size: min(760px, calc(100vw - 2 * var(--tb-edge)));
      block-size: min(780px, var(--tb-card-room));
    }
    .card.is-embedded {
      position: relative;
      inset: auto;
      inline-size: min(440px, 100%);
      block-size: min(680px, calc(100dvh - 32px));
      margin-inline: auto;
    }
    .card.is-embedded.is-expanded {
      inline-size: min(820px, 100%);
      block-size: calc(100dvh - 32px);
    }

    .header {
      padding: 16px 18px 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      border-block-end: 1px solid color-mix(in srgb, var(--tb-border) 65%, transparent);
    }
    .identity {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }
    .titles {
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    .bot-heading {
      display: flex;
      align-items: center;
      gap: 7px;
      min-width: 0;
    }
    .bot-name {
      font-weight: 700;
      font-size: 16px;
      line-height: 1.2;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .bot-role {
      font-size: 13px;
      color: var(--tb-muted);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .mode-badge {
      flex-shrink: 0;
      padding: 2px 6px;
      border-radius: 999px;
      background: var(--tb-soft-pill);
      color: var(--tb-soft-pill-ink);
      font-size: 10px;
      font-weight: 700;
      white-space: nowrap;
    }
    .mode-badge[data-live] {
      background: light-dark(#e3f3e8, #223b30);
      color: light-dark(#255840, #bce4ca);
    }
    .header-actions {
      display: flex;
      gap: 8px;
      flex-shrink: 0;
    }
    .icon-btn {
      inline-size: 36px;
      block-size: 36px;
      border-radius: 999px;
      border: 0;
      background: var(--tb-btn-surface);
      color: var(--tb-muted);
      display: grid;
      place-items: center;
      cursor: pointer;
    }
    .icon-btn:hover {
      color: var(--tb-ink);
    }
    .icon-btn[hidden] {
      display: none;
    }
    .icon-btn svg {
      inline-size: 16px;
      block-size: 16px;
    }

    .messages {
      flex: 1;
      min-block-size: 0;
      overflow-y: auto;
      padding: 18px 18px 12px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }

    .bot-row {
      display: flex;
      align-items: flex-start;
      gap: 10px;
    }
    .bot-col {
      display: flex;
      flex-direction: column;
      gap: 10px;
      min-width: 0;
      flex: 1;
    }
    .bot-text {
      font-size: 15px;
      line-height: 1.55;
      color: var(--tb-ink);
      white-space: pre-wrap;
      word-break: break-word;
    }

    .user-msg {
      align-self: flex-end;
      max-inline-size: 82%;
      padding: 10px 14px;
      border-radius: 16px 16px 4px 16px;
      background: var(--tb-user-bg);
      color: var(--tb-user-ink);
      font-size: 16px;
      line-height: 1.45;
      white-space: pre-wrap;
      word-break: break-word;
    }

    .starters {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 8px;
      margin-block-start: 4px;
    }
    .starter-pill {
      font: inherit;
      font-size: 13.5px;
      font-weight: 500;
      text-align: start;
      padding: 9px 15px;
      border-radius: 999px;
      border: 1px solid var(--tb-soft-pill-border);
      background: var(--tb-soft-pill);
      color: var(--tb-soft-pill-ink);
      cursor: pointer;
      transition: transform 0.12s ease, filter 0.12s ease;
    }
    .starter-pill:hover {
      transform: translateY(-1px);
      filter: brightness(0.98);
    }

    .composer {
      padding: 12px 14px 14px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .mic-btn {
      inline-size: 42px;
      block-size: 42px;
      border-radius: 12px;
      border: 1px solid var(--tb-soft-pill-border);
      background: var(--tb-soft-pill);
      color: var(--tb-soft-pill-ink);
      display: grid;
      place-items: center;
      cursor: pointer;
      flex-shrink: 0;
    }
    .mic-btn.is-listening {
      background: #ef4444;
      border-color: #ef4444;
      color: #ffffff;
    }
    .mic-btn svg,
    .send-btn svg {
      inline-size: 18px;
      block-size: 18px;
    }

    .input-wrap {
      flex: 1;
      display: flex;
      min-width: 0;
    }
    .composer input {
      inline-size: 100%;
      min-block-size: 42px;
      padding: 9px 14px;
      border-radius: 12px;
      border: 1px solid var(--tb-border);
      background: var(--tb-bg);
      color: var(--tb-ink);
      font: inherit;
      font-size: 14.5px;
    }
    .composer input::placeholder {
      color: var(--tb-muted);
    }
    .send-btn {
      inline-size: 42px;
      block-size: 42px;
      border-radius: 12px;
      border: 0;
      background: linear-gradient(135deg, #fbbf24, var(--tb-accent-strong));
      color: #ffffff;
      display: grid;
      place-items: center;
      cursor: pointer;
      flex-shrink: 0;
      box-shadow: 0 4px 12px color-mix(in srgb, var(--tb-accent) 40%, transparent);
    }
    .send-btn:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }

    .status-note {
      font-size: 12px;
      color: var(--tb-muted);
      padding: 0 18px 8px;
      min-block-size: 18px;
    }
    .privacy-note {
      margin: 0;
      padding: 0 14px 11px;
      color: var(--tb-muted);
      font-size: 11px;
      text-align: center;
    }

    @media (prefers-reduced-motion: reduce) {
      .launcher, .starter-pill {
        transition: none;
      }
      :host([data-expression="talking"]) .orb:not(.orb-sm) .orb-mouth {
        animation: none;
      }
    }
  `;

  const expressions = {
    idle: ["M12 15v3m12-3v3", "M13 23q5 5 10 0"],
    happy: ["M9.5 17q2.5-4 5 0m7 0q2.5-4 5 0", "M12 22q6 2 12 0c-1 7-11 7-12 0Z"],
    thinking: ["M14 14v3m12-3v3", "M17 24q3-2 6 0"],
    talking: ["M12 15v3m12-3v3", "M15 24a3 3 0 1 0 6 0 3 3 0 1 0-6 0Z"],
    concerned: ["M11 17l2-2m10 0 2 2", "M14 26q4-5 8 0"],
  };
  const defaultGreeting = publicChat
    ? "Hi! I'm Nee, the AI assistant for Enigmatic Studios."
    : "Hi! I'm Nee's AI twin. Ask me about Nee's work, projects, or how to get in touch.";

  function makeOrb(small = false) {
    const orb = document.createElement("div");
    orb.className = small ? "orb orb-sm" : "orb";
    orb.setAttribute("aria-hidden", "true");
    orb.innerHTML = `<svg class="orb-face" viewBox="0 0 36 36" fill="none">
      <path d="M8.5 10.5Q15 5 22 7.5" stroke="#fff5de" stroke-width="1.6" stroke-linecap="round"/>
      <ellipse cx="8.8" cy="21.5" rx="2.5" ry="1.55" fill="#d66450" opacity=".6"/>
      <ellipse cx="27.2" cy="21.5" rx="2.5" ry="1.55" fill="#d66450" opacity=".6"/>
      <g stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path class="orb-eyes" d="${expressions.idle[0]}"/>
        <path class="orb-mouth" d="${expressions.idle[1]}"/>
      </g>
    </svg>`;
    return orb;
  }

  function makeSvg(pathD) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    for (const d of pathD) {
      const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
      p.setAttribute("d", d);
      svg.appendChild(p);
    }
    return svg;
  }

  const launcher = document.createElement("button");
  launcher.type = "button";
  launcher.className = "launcher";
  launcher.setAttribute("aria-expanded", String(embedded));
  const launcherLabel = document.createElement("span");
  const defaultName = currentScript?.dataset.title || "Nee";
  launcherLabel.className = "launcher-label";
  launcherLabel.textContent = `Ask ${defaultName}`;
  const launcherFace = makeOrb();
  launcher.append(launcherFace, launcherLabel);
  if (embedded) launcher.hidden = true;

  const card = document.createElement("section");
  card.id = "nee-chat-card";
  card.className = embedded ? "card is-embedded" : "card";
  card.hidden = !embedded;
  card.tabIndex = -1;
  card.setAttribute("aria-labelledby", "nee-chat-title");
  launcher.setAttribute("aria-controls", card.id);

  const header = document.createElement("div");
  header.className = "header";
  const identity = document.createElement("div");
  identity.className = "identity";
  const titles = document.createElement("div");
  titles.className = "titles";
  const botHeading = document.createElement("div");
  botHeading.className = "bot-heading";
  const botNameEl = document.createElement("div");
  botNameEl.id = "nee-chat-title";
  botNameEl.className = "bot-name";
  botNameEl.textContent = defaultName;
  const modeBadge = document.createElement("span");
  modeBadge.className = "mode-badge";
  modeBadge.hidden = true;
  botHeading.append(botNameEl, modeBadge);
  const botRoleEl = document.createElement("div");
  botRoleEl.className = "bot-role";
  botRoleEl.textContent = "Personal AI twin";
  titles.append(botHeading, botRoleEl);
  const headerFace = makeOrb();
  identity.append(headerFace, titles);

  const headerActions = document.createElement("div");
  headerActions.className = "header-actions";
  const expandBtn = document.createElement("button");
  expandBtn.type = "button";
  expandBtn.className = "icon-btn";
  expandBtn.setAttribute("aria-label", "Expand chat");
  expandBtn.appendChild(makeSvg(["M15 3h6v6", "M9 21H3v-6", "M21 3l-7 7", "M3 21l7-7"]));

  const collapseBtn = document.createElement("button");
  collapseBtn.type = "button";
  collapseBtn.className = "icon-btn";
  collapseBtn.setAttribute("aria-label", "Minimize chat");
  collapseBtn.appendChild(makeSvg(["M6 9l6 6 6-6"]));
  if (embedded) collapseBtn.hidden = true;

  headerActions.append(expandBtn, collapseBtn);
  header.append(identity, headerActions);

  const messages = document.createElement("div");
  messages.className = "messages";
  messages.setAttribute("aria-live", "polite");

  const statusNote = document.createElement("div");
  statusNote.className = "status-note";
  statusNote.setAttribute("role", "status");
  statusNote.hidden = true;

  const form = document.createElement("form");
  form.className = "composer";

  const micBtn = document.createElement("button");
  micBtn.type = "button";
  micBtn.className = "mic-btn";
  micBtn.setAttribute("aria-label", "Voice input");
  micBtn.appendChild(
    makeSvg([
      "M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z",
      "M19 10v2a7 7 0 0 1-14 0v-2",
      "M12 19v3",
    ]),
  );

  const inputWrap = document.createElement("div");
  inputWrap.className = "input-wrap";
  const input = document.createElement("input");
  input.type = "text";
  input.maxLength = publicChat ? 1600 : 12000;
  input.enterKeyHint = "send";
  input.placeholder = `Ask ${botNameEl.textContent} anything...`;
  input.setAttribute("aria-label", "Ask anything");
  input.required = true;
  inputWrap.appendChild(input);

  const sendBtn = document.createElement("button");
  sendBtn.type = "submit";
  sendBtn.className = "send-btn";
  sendBtn.setAttribute("aria-label", "Send message");
  sendBtn.appendChild(makeSvg(["M12 19V5", "M5 12l7-7 7 7"]));

  if (!publicChat) form.append(micBtn);
  form.append(inputWrap, sendBtn);
  card.append(header, messages, statusNote, form);
  if (publicChat) {
    const notice = document.createElement("p");
    notice.className = "privacy-note";
    notice.textContent = "AI replies may be inaccurate. Don't share private information.";
    card.append(notice);
  }
  shadow.append(style, launcher, card);

  let conversationId = null;
  const visitorHistory = [];
  let starterContainer = null;
  let isBusy = false;
  let hasStarted = false;

  function setExpression(expression) {
    host.dataset.expression = expression;
    const [eyes, mouth] = expressions[expression];
    for (const face of [launcherFace, headerFace]) {
      face.querySelector(".orb-eyes").setAttribute("d", eyes);
      face.querySelector(".orb-mouth").setAttribute("d", mouth);
    }
  }

  function appendBotMessage(text, starters = []) {
    const row = document.createElement("div");
    row.className = "bot-row";
    const col = document.createElement("div");
    col.className = "bot-col";
    const bubble = document.createElement("div");
    bubble.className = "bot-text";
    bubble.textContent = text;
    col.appendChild(bubble);

    if (starters.length) {
      starterContainer = document.createElement("div");
      starterContainer.className = "starters";
      for (const prompt of starters) {
        const pill = document.createElement("button");
        pill.type = "button";
        pill.className = "starter-pill";
        pill.textContent = prompt;
        pill.addEventListener("click", () => {
          sendPrompt(prompt);
        });
        starterContainer.appendChild(pill);
      }
      col.appendChild(starterContainer);
    }

    row.append(makeOrb(true), col);
    messages.appendChild(row);
    messages.scrollTop = messages.scrollHeight;
    return bubble;
  }

  function appendUserMessage(text) {
    const msg = document.createElement("div");
    msg.className = "user-msg";
    msg.textContent = text;
    messages.appendChild(msg);
    messages.scrollTop = messages.scrollHeight;
  }

  function setStatus(text) {
    if (!text) {
      statusNote.hidden = true;
      statusNote.textContent = "";
    } else {
      statusNote.hidden = false;
      statusNote.textContent = text;
    }
  }

  async function sendPrompt(text) {
    const clean = text.trim();
    if (!clean || isBusy) return;
    hasStarted = true;
    isBusy = true;
    sendBtn.disabled = true;
    setExpression("thinking");
    setStatus(`${botNameEl.textContent} is thinking...`);
    if (starterContainer) {
      starterContainer.remove();
      starterContainer = null;
    }

    appendUserMessage(clean);
    const botBubble = appendBotMessage("");
    let accumulated = "";
    let finished = false;

    try {
      const headers = { "Content-Type": "application/json" };
      if (apiKey) headers["X-API-Key"] = apiKey;
      if (useStudioKey) {
        try {
          const storedKey = localStorage.getItem("twinbot_api_key");
          if (storedKey) headers["X-API-Key"] = storedKey;
        } catch {
          // The browser may block storage.
        }
      }

      const endpoint = publicChat ? "/api/public-chat/stream" : "/api/chat/stream";
      const body = publicChat
        ? { message: clean, history: visitorHistory }
        : { message: clean, conversation_id: conversationId, channel: embedded ? "bot-page" : "widget" };
      const response = await fetch(`${botUrl}${endpoint}`, {
        method: "POST",
        headers,
        credentials: publicChat ? "omit" : "same-origin",
        redirect: publicChat || useStudioKey ? "error" : "follow",
        body: JSON.stringify(body),
      });

      if (publicChat && response.status === 429) {
        throw new Error("Nee is busy. Try again in a minute.");
      }
      if (publicChat && response.status === 413) {
        throw new Error("This message is too large. Try a shorter question.");
      }
      if (response.status === 401 && useStudioKey) {
        throw new Error("Set your access key in Studio Settings to start chatting.");
      }
      if (!response.ok || !response.body) {
        throw new Error("Chat is unavailable right now. Try again in a moment.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() ?? "";

        for (const frame of frames) {
          let eventName = "message";
          const dataLines = [];
          for (const line of frame.split("\n")) {
            if (line.startsWith("event:")) eventName = line.slice(6).trim();
            else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
          }
          if (!dataLines.length) continue;
          const payload = JSON.parse(dataLines.join("\n"));
          if (eventName === "meta") {
            conversationId = payload.conversation_id;
          } else if (eventName === "token") {
            if (!accumulated) {
              setExpression("talking");
              setStatus("");
            }
            accumulated += payload.text;
            botBubble.textContent = accumulated;
            messages.scrollTop = messages.scrollHeight;
          } else if (eventName === "error") {
            throw new Error("No reply this time. Try a shorter message or rephrase your question.");
          } else if (eventName === "done") {
            botBubble.textContent = payload.reply || accumulated;
            finished = true;
          }
        }
      }
      if (!finished) throw new Error("The reply was interrupted. Try again in a moment.");
      if (publicChat) {
        visitorHistory.push(
          { role: "user", content: clean },
          { role: "assistant", content: botBubble.textContent.slice(0, 1600) },
        );
        if (visitorHistory.length > 6) visitorHistory.splice(0, 2);
      }
      setExpression(card.hidden ? "idle" : "happy");
      if (useStudioKey && !embedded) window.dispatchEvent(new Event("nee:chat-finished"));
    } catch (err) {
      setExpression("concerned");
      const message = err instanceof TypeError ? "Could not connect to chat. Try again in a moment." : err.message;
      botBubble.textContent = accumulated ? `${accumulated}\n\n${message}` : message;
    } finally {
      isBusy = false;
      sendBtn.disabled = false;
      setStatus("");
    }
  }

  async function initPublicConfig() {
    try {
      const res = await fetch(`${botUrl}/api/public-config`, { credentials: publicChat ? "omit" : "same-origin" });
      if (!res.ok) return;
      const cfg = await res.json();
      botNameEl.textContent = cfg.name;
      botRoleEl.textContent = cfg.role;
      launcherLabel.textContent = `Ask ${cfg.name}`;
      input.placeholder = `Ask ${cfg.name} anything...`;
      if (typeof cfg.demo_mode === "boolean") {
        modeBadge.hidden = false;
        modeBadge.textContent = cfg.demo_mode ? "Demo" : "Live AI";
        modeBadge.toggleAttribute("data-live", !cfg.demo_mode);
      }
      if (/^#[0-9a-f]{6}$/i.test(cfg.accent_color)) {
        host.style.setProperty("--tb-accent", cfg.accent_color);
      }
      const portrait = cfg.avatar_image || "";
      const hasPortrait = portrait.length <= 100_000 && /^data:image\/jpeg;base64,\/9j\/[A-Za-z0-9+/]+={0,2}$/.test(portrait);
      host.toggleAttribute("data-portrait", hasPortrait);
      if (hasPortrait) host.style.setProperty("--tb-portrait", `url("${portrait}")`);
      else host.style.removeProperty("--tb-portrait");
      if (!hasStarted) {
        starterContainer = null;
        messages.replaceChildren();
        appendBotMessage(cfg.greeting, cfg.starter_prompts || []);
      }
    } catch {
      // Keep the existing identity and greeting if the config cannot be loaded.
    }
  }

  function toggleCard(open) {
    card.hidden = !open;
    launcher.setAttribute("aria-expanded", String(open));
    if (!isBusy) setExpression(open ? "happy" : "idle");
    const focusTarget = open ? (matchMedia("(pointer: fine)").matches ? input : card) : launcher;
    focusTarget.focus({ preventScroll: true });
  }

  launcher.addEventListener("click", () => toggleCard(card.hidden));
  collapseBtn.addEventListener("click", () => toggleCard(false));
  card.addEventListener("keydown", (event) => {
    if (!embedded && event.key === "Escape") {
      event.stopPropagation();
      toggleCard(false);
    }
  });
  expandBtn.addEventListener("click", () => {
    const expanded = card.classList.toggle("is-expanded");
    expandBtn.setAttribute("aria-label", expanded ? "Restore chat size" : "Expand chat");
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value;
    if (!text.trim() || isBusy) return;
    input.value = "";
    sendPrompt(text);
  });

  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  let activeRec = null;
  micBtn.addEventListener("click", () => {
    if (!SpeechRec) {
      setStatus("Voice dictation is not supported in this browser — type your question instead.");
      setTimeout(() => setStatus(""), 3500);
      return;
    }
    if (activeRec) {
      activeRec.stop();
      return;
    }
    const rec = new SpeechRec();
    activeRec = rec;
    rec.lang = navigator.language || "en-US";
    rec.interimResults = true;
    micBtn.classList.add("is-listening");
    setStatus("Listening… speak now");

    rec.onresult = (event) => {
      const transcript = [...event.results].map((r) => r[0].transcript).join("");
      input.value = transcript;
    };
    rec.onerror = () => {
      setStatus("Could not capture audio. Check microphone permission.");
      setTimeout(() => setStatus(""), 3000);
    };
    rec.onend = () => {
      activeRec = null;
      micBtn.classList.remove("is-listening");
      setStatus("");
      input.focus();
    };
    rec.start();
  });

  if (useStudioKey) window.addEventListener("nee:persona-updated", initPublicConfig);
  setExpression(embedded ? "happy" : "idle");
  appendBotMessage(defaultGreeting, publicChat
    ? ["What does Enigmatic Studios do?", "How can I get in touch?"]
    : ["How can I work with you?", "Tell me about your journey"]);
  initPublicConfig();
})();
