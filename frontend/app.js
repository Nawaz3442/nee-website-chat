const state = {
  activeTab: "chat",
  conversationId: null,
  persona: null,
  health: null,
  streamController: null,
  toastTimer: null,
};

const els = {
  headerBotName: document.getElementById("header-bot-name"),
  providerPill: document.getElementById("provider-pill"),
  demoBanner: document.getElementById("demo-banner"),
  tabButtons: [...document.querySelectorAll(".tab-btn")],
  tabPanels: [...document.querySelectorAll(".tab-panel")],
  conversationList: document.getElementById("conversation-list"),
  newChatBtn: document.getElementById("new-chat-btn"),
  chatMessages: document.getElementById("chat-messages"),
  chatForm: document.getElementById("chat-form"),
  chatInput: document.getElementById("chat-input"),
  sendBtn: document.getElementById("send-btn"),
  stopStreamBtn: document.getElementById("stop-stream-btn"),
  contextList: document.getElementById("context-list"),
  personaForm: document.getElementById("persona-form"),
  avatarPreview: document.getElementById("avatar-preview"),
  avatarRemoveOption: document.getElementById("avatar-remove-option"),
  personaTemp: document.getElementById("persona-temp"),
  tempValue: document.getElementById("temp-value"),
  exampleForm: document.getElementById("example-form"),
  examplesList: document.getElementById("examples-list"),
  importDialog: document.getElementById("import-dialog"),
  importForm: document.getElementById("import-form"),
  openImportBtn: document.getElementById("open-import-btn"),
  knowledgeForm: document.getElementById("knowledge-form"),
  uploadForm: document.getElementById("upload-form"),
  knowledgeList: document.getElementById("knowledge-list"),
  settingsDialog: document.getElementById("settings-dialog"),
  settingsForm: document.getElementById("settings-form"),
  openSettingsBtn: document.getElementById("open-settings-btn"),
  themeSystemLabel: document.getElementById("theme-system-label"),
  apiKeyInput: document.getElementById("api-key-input"),
  statusToast: document.getElementById("status-toast"),
  snippetWidget: document.getElementById("snippet-widget"),
  snippetJs: document.getElementById("snippet-js"),
  snippetCurl: document.getElementById("snippet-curl"),
};

function getStoredApiKey() {
  try {
    return localStorage.getItem("twinbot_api_key") ?? "";
  } catch {
    return "";
  }
}

function authHeaders(extra = {}) {
  const headers = { ...extra };
  const apiKey = getStoredApiKey();
  if (apiKey) {
    headers["X-API-Key"] = apiKey;
  }
  return headers;
}

async function apiFetch(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: authHeaders(options.headers || {}),
  });
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const payload = await response.json();
      if (payload?.detail) detail = payload.detail;
    } catch {
      // ignore JSON parse error
    }
    throw new Error(detail);
  }
  return response.json();
}

function showToast(message) {
  els.statusToast.textContent = message;
  els.statusToast.dataset.visible = "true";
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => {
    els.statusToast.dataset.visible = "false";
  }, 3000);
}

// --- Theme Management ---

const colorSchemeMedia = window.matchMedia("(prefers-color-scheme: dark)");

function updateSystemThemeLabel() {
  const current = colorSchemeMedia.matches ? "dark" : "light";
  els.themeSystemLabel.textContent = `System (Currently ${current})`;
}

function applyThemeChoice(choice) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (choice === "light" || choice === "dark") {
    meta.content = choice;
    try {
      localStorage.setItem("color-scheme", choice);
    } catch {
      // ignore storage errors
    }
  } else {
    meta.content = "light dark";
    try {
      localStorage.removeItem("color-scheme");
    } catch {
      // ignore storage errors
    }
  }
}

colorSchemeMedia.addEventListener("change", updateSystemThemeLabel);
window.addEventListener("storage", (e) => {
  if (e.key === "color-scheme") {
    const meta = document.querySelector('meta[name="color-scheme"]');
    meta.content = e.newValue === "light" || e.newValue === "dark" ? e.newValue : "light dark";
  }
});

// Fallback light-dismiss for browsers without <dialog closedby="any">
if (!("closedBy" in HTMLDialogElement.prototype)) {
  const outside = (e, dialog) => {
    const r = dialog.getBoundingClientRect();
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
  };
  for (const dialog of document.querySelectorAll('dialog[closedby="any"]')) {
    let pressedOutside = false;
    dialog.addEventListener("pointerdown", (e) => {
      pressedOutside = outside(e, dialog);
    });
    dialog.addEventListener("pointerup", (e) => {
      if (pressedOutside && outside(e, dialog)) {
        dialog.close();
      }
    });
  }
}

for (const closeBtn of document.querySelectorAll("[data-close-dialog]")) {
  closeBtn.addEventListener("click", () => {
    const target = document.getElementById(closeBtn.dataset.closeDialog);
    target?.close();
  });
}

// --- Tabs ---

function switchTab(tabName) {
  state.activeTab = tabName;
  for (const btn of els.tabButtons) {
    const selected = btn.dataset.tab === tabName;
    btn.setAttribute("aria-selected", String(selected));
  }
  for (const panel of els.tabPanels) {
    const active = panel.id === `panel-${tabName}`;
    panel.hidden = !active;
  }
}

for (const btn of els.tabButtons) {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
}

// --- Render Helpers (XSS-safe DOM builders) ---

function createMessageElement(role, content, metaText = "") {
  const wrapper = document.createElement("div");
  wrapper.className = `msg msg-${role}`;

  const body = document.createElement("div");
  body.className = "msg-body";
  body.textContent = content;
  wrapper.appendChild(body);

  if (metaText) {
    const meta = document.createElement("span");
    meta.className = "msg-meta";
    meta.textContent = metaText;
    wrapper.appendChild(meta);
  }
  return wrapper;
}

function renderContextSnippets(snippets) {
  if (!snippets || snippets.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-note";
    empty.textContent = "No matching knowledge notes or style examples were needed for this turn.";
    els.contextList.replaceChildren(empty);
    return;
  }

  const cards = snippets.map((item) => {
    const card = document.createElement("div");
    card.className = "context-card";

    const head = document.createElement("div");
    head.className = "item-card-head";

    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = item.kind === "knowledge" ? "Knowledge" : "Style Example";

    const score = document.createElement("span");
    score.className = "muted";
    score.textContent = `score ${Number(item.score).toFixed(2)}`;

    head.append(badge, score);

    const title = document.createElement("strong");
    title.textContent = item.title;

    const preview = document.createElement("p");
    preview.textContent = item.text.length > 220 ? `${item.text.slice(0, 220)}…` : item.text;

    card.append(head, title, preview);
    return card;
  });

  els.contextList.replaceChildren(...cards);
}

function renderGreetingIfEmpty() {
  if (els.chatMessages.children.length === 0 && state.persona?.greeting) {
    const msgEl = createMessageElement("assistant", state.persona.greeting, `${state.persona.name} • greeting`);
    const starters = state.persona.starter_prompts || [];
    if (starters.length) {
      const box = document.createElement("div");
      box.className = "starter-pills";
      for (const prompt of starters) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "starter-pill-btn";
        btn.textContent = prompt;
        btn.addEventListener("click", () => {
          if (!state.streamController) {
            box.remove();
            sendChatMessage(prompt);
          }
        });
        box.appendChild(btn);
      }
      msgEl.appendChild(box);
    }
    els.chatMessages.appendChild(msgEl);
  }
}

function renderConversations(items) {
  if (!items.length) {
    const empty = document.createElement("li");
    empty.className = "empty-note";
    empty.textContent = "No saved conversations yet.";
    els.conversationList.replaceChildren(empty);
    return;
  }

  const nodes = items.map((conv) => {
    const li = document.createElement("li");
    li.className = "conv-item";
    li.dataset.active = String(conv.id === state.conversationId);

    const selectBtn = document.createElement("button");
    selectBtn.type = "button";
    selectBtn.className = "conv-select";
    selectBtn.textContent = conv.title || "Untitled Chat";
    selectBtn.addEventListener("click", () => loadConversation(conv.id));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.setAttribute("aria-label", `Delete conversation ${conv.title}`);
    delBtn.textContent = "×";
    delBtn.addEventListener("click", () => deleteConversation(conv.id));

    li.append(selectBtn, delBtn);
    return li;
  });

  els.conversationList.replaceChildren(...nodes);
}

function renderExamples(items) {
  if (!items.length) {
    const empty = document.createElement("li");
    empty.className = "empty-note";
    empty.textContent = "No style examples yet. Add pairs or import a chat transcript.";
    els.examplesList.replaceChildren(empty);
    return;
  }

  const nodes = items.map((ex) => {
    const li = document.createElement("li");
    li.className = "item-card";

    const head = document.createElement("div");
    head.className = "item-card-head";

    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = ex.tag;

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      try {
        await apiFetch(`/api/examples/${ex.id}`, { method: "DELETE" });
        await refreshExamples();
        showToast("Style example deleted.");
      } catch (err) {
        showToast(err.message);
      }
    });

    head.append(badge, delBtn);

    const userLine = document.createElement("p");
    const uStrong = document.createElement("strong");
    uStrong.textContent = "Person: ";
    userLine.append(uStrong, document.createTextNode(ex.user_message));

    const botLine = document.createElement("p");
    const bStrong = document.createElement("strong");
    bStrong.textContent = "You: ";
    botLine.append(bStrong, document.createTextNode(ex.bot_reply));

    li.append(head, userLine, botLine);
    return li;
  });

  els.examplesList.replaceChildren(...nodes);
}

function renderKnowledgeDocs(docs) {
  if (!docs.length) {
    const empty = document.createElement("li");
    empty.className = "empty-note";
    empty.textContent = "No knowledge documents yet. Add notes or upload a file.";
    els.knowledgeList.replaceChildren(empty);
    return;
  }

  const nodes = docs.map((doc) => {
    const li = document.createElement("li");
    li.className = "item-card";

    const head = document.createElement("div");
    head.className = "item-card-head";

    const title = document.createElement("strong");
    title.textContent = `${doc.title} (${doc.chunk_count} chunks)`;

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      try {
        await apiFetch(`/api/knowledge/${doc.id}`, { method: "DELETE" });
        await refreshKnowledge();
        showToast("Knowledge document removed.");
      } catch (err) {
        showToast(err.message);
      }
    });

    head.append(title, delBtn);

    const preview = document.createElement("p");
    preview.className = "muted";
    preview.textContent = doc.content.length > 200 ? `${doc.content.slice(0, 200)}…` : doc.content;

    li.append(head, preview);
    return li;
  });

  els.knowledgeList.replaceChildren(...nodes);
}

function renderIntegrationSnippets() {
  const origin = window.location.origin;
  const websiteChat = "https://YOUR-PUBLIC-CHAT-HOST";
  els.snippetWidget.textContent = `<script src="${websiteChat}/widget.js" data-bot-url="${websiteChat}" data-public-chat="true" defer><\/script>`;

  els.snippetJs.textContent = `const res = await fetch("${origin}/api/chat", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    message: "Hey! What are your rates?",
    conversation_id: "user-123", // keep same ID for multi-turn memory
    channel: "mobile-app"
  })
});
const data = await res.json();
console.log(data.reply);`;

  els.snippetCurl.textContent = `curl -X POST "${origin}/api/chat" \\
  -H "Content-Type: application/json" \\
  -d '{"message": "Hey, how do you handle project timelines?"}'`;
}

// --- Data Loaders ---

async function refreshHealth() {
  const health = await apiFetch("/api/health");
  state.health = health;
  els.providerPill.textContent = health.active_provider === "apple"
    ? "Apple Intelligence (on-device)"
    : `${health.active_provider} • ${health.active_model}`;
  els.demoBanner.hidden = health.active_provider !== "demo";
}

async function refreshPersona() {
  const persona = await apiFetch("/api/persona");
  state.persona = persona;
  els.headerBotName.textContent = persona.name;
  els.personaForm.elements.name.value = persona.name;
  els.personaForm.elements.role.value = persona.role;
  els.personaForm.elements.bio.value = persona.bio;
  els.personaForm.elements.tone.value = persona.tone;
  els.personaForm.elements.rules.value = persona.rules;
  els.personaForm.elements.greeting.value = persona.greeting;
  els.personaForm.elements.starter_prompts.value = (persona.starter_prompts || []).join("\n");
  els.personaForm.elements.accent_color.value = persona.accent_color || "#f59e0b";
  els.personaForm.elements.avatar_file.value = "";
  els.personaForm.elements.remove_avatar.checked = false;
  els.avatarPreview.hidden = els.avatarRemoveOption.hidden = !persona.avatar_image;
  if (persona.avatar_image) els.avatarPreview.src = persona.avatar_image;
  else els.avatarPreview.removeAttribute("src");
  els.personaForm.elements.provider.value = persona.provider;
  els.personaForm.elements.model.value = persona.model;
  els.personaForm.elements.temperature.value = String(persona.temperature);
  els.tempValue.textContent = String(persona.temperature);
}

async function refreshConversations() {
  const list = await apiFetch("/api/conversations");
  renderConversations(list);
}

async function refreshExamples() {
  const items = await apiFetch("/api/examples");
  renderExamples(items);
}

async function refreshKnowledge() {
  const docs = await apiFetch("/api/knowledge");
  renderKnowledgeDocs(docs);
}

async function loadConversation(id) {
  try {
    const detail = await apiFetch(`/api/conversations/${encodeURIComponent(id)}`);
    state.conversationId = detail.id;
    const nodes = detail.messages.map((m) =>
      createMessageElement(
        m.role,
        m.content,
        m.role === "assistant" && m.provider ? `${m.provider} • ${m.model || ""}` : "",
      ),
    );
    els.chatMessages.replaceChildren(...nodes);
    const lastAssistant = detail.messages.findLast((m) => m.role === "assistant");
    renderContextSnippets(lastAssistant?.retrieved || []);
    els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
    await refreshConversations();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteConversation(id) {
  try {
    await apiFetch(`/api/conversations/${encodeURIComponent(id)}`, { method: "DELETE" });
    if (state.conversationId === id) {
      startNewChat();
    }
    await refreshConversations();
    showToast("Conversation deleted.");
  } catch (err) {
    showToast(err.message);
  }
}

function startNewChat() {
  state.conversationId = null;
  els.chatMessages.replaceChildren();
  renderGreetingIfEmpty();
  renderContextSnippets([]);
  refreshConversations().catch(() => {});
}

// --- Streaming Chat ---

async function sendChatMessage(message) {
  const userEl = createMessageElement("user", message);
  els.chatMessages.appendChild(userEl);

  const botEl = createMessageElement("assistant", "…");
  const botBody = botEl.querySelector(".msg-body");
  els.chatMessages.appendChild(botEl);
  els.chatMessages.scrollTop = els.chatMessages.scrollHeight;

  state.streamController = new AbortController();
  els.sendBtn.disabled = true;
  els.stopStreamBtn.hidden = false;

  let accumulated = "";
  let streamMeta = null;

  try {
    const response = await fetch("/api/chat/stream", {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        message,
        conversation_id: state.conversationId,
        channel: "web",
      }),
      signal: state.streamController.signal,
    });

    if (!response.ok || !response.body) {
      let detail = `HTTP ${response.status}`;
      try {
        const errJson = await response.json();
        if (errJson?.detail) detail = errJson.detail;
      } catch {
        // ignore
      }
      throw new Error(detail);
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
          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            dataLines.push(line.slice(5).trim());
          }
        }
        if (!dataLines.length) continue;
        const payload = JSON.parse(dataLines.join("\n"));

        if (eventName === "meta") {
          streamMeta = payload;
          state.conversationId = payload.conversation_id;
          renderContextSnippets(payload.retrieved || []);
        } else if (eventName === "token") {
          accumulated += payload.text;
          botBody.textContent = accumulated;
          els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
        } else if (eventName === "error") {
          throw new Error(payload.detail || "Streaming error");
        } else if (eventName === "done") {
          botBody.textContent = payload.reply || accumulated;
        }
      }
    }

    buffer += decoder.decode();
    if (streamMeta) {
      const metaSpan = document.createElement("span");
      metaSpan.className = "msg-meta";
      metaSpan.textContent = `${streamMeta.provider} • ${streamMeta.model}`;
      botEl.appendChild(metaSpan);
    }
    await refreshConversations();
  } catch (err) {
    if (err.name === "AbortError") {
      botBody.textContent = accumulated ? `${accumulated} [stopped]` : "[stopped]";
    } else {
      botBody.textContent = `Error: ${err.message}`;
      showToast(err.message);
    }
  } finally {
    state.streamController = null;
    els.sendBtn.disabled = false;
    els.stopStreamBtn.hidden = true;
    els.chatInput.focus();
  }
}

// --- Event Wiring ---

els.newChatBtn.addEventListener("click", startNewChat);
window.addEventListener("nee:chat-finished", () => refreshConversations().catch(() => {}));

els.stopStreamBtn.addEventListener("click", () => {
  state.streamController?.abort();
});

els.chatInput.addEventListener("keydown", (e) => {
  if (e.isComposing) return;
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    els.chatForm.requestSubmit();
  }
});

els.chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = els.chatInput.value.trim();
  if (!message || state.streamController) return;
  els.chatInput.value = "";
  await sendChatMessage(message);
});

els.personaTemp.addEventListener("input", () => {
  els.tempValue.textContent = els.personaTemp.value;
});

async function makeAvatarImage(file) {
  if (file.size > 5_000_000 || !["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
    throw new Error("Choose a JPEG, PNG, or WebP photo up to 5 MB.");
  }
  const bitmap = await createImageBitmap(file).catch(() => {
    throw new Error("This avatar photo could not be opened.");
  });
  try {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 192;
    const ctx = canvas.getContext("2d");
    const size = Math.min(bitmap.width, bitmap.height);
    ctx.fillStyle = "#fff4e0";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(bitmap, (bitmap.width - size) / 2, (bitmap.height - size) / 2, size, size, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", 0.86);
  } finally {
    bitmap.close();
  }
}

els.personaForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(els.personaForm);
  const payload = {
    name: String(fd.get("name") || "").trim(),
    role: String(fd.get("role") || "").trim(),
    bio: String(fd.get("bio") || ""),
    tone: String(fd.get("tone") || ""),
    rules: String(fd.get("rules") || ""),
    greeting: String(fd.get("greeting") || ""),
    starter_prompts: String(fd.get("starter_prompts") || "")
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean),
    accent_color: String(fd.get("accent_color") || "#f59e0b"),
    provider: String(fd.get("provider") || "auto"),
    model: String(fd.get("model") || "").trim(),
    temperature: Number(fd.get("temperature") || 0.7),
  };
  const saveButton = e.submitter;
  if (saveButton) saveButton.disabled = true;
  try {
    const photo = fd.get("avatar_file");
    if (photo instanceof File && photo.size) payload.avatar_image = await makeAvatarImage(photo);
    else if (fd.has("remove_avatar")) payload.avatar_image = "";
    await apiFetch("/api/persona", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    window.dispatchEvent(new Event("nee:persona-updated"));
    await Promise.all([refreshPersona(), refreshHealth()]);
    showToast("Persona saved.");
  } catch (err) {
    showToast(err.message);
  } finally {
    if (saveButton) saveButton.disabled = false;
  }
});

els.exampleForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(els.exampleForm);
  const payload = {
    user_message: String(fd.get("user_message") || "").trim(),
    bot_reply: String(fd.get("bot_reply") || "").trim(),
    tag: String(fd.get("tag") || "general").trim(),
  };
  try {
    await apiFetch("/api/examples", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    els.exampleForm.reset();
    els.exampleForm.elements.tag.value = "general";
    await Promise.all([refreshExamples(), refreshHealth()]);
    showToast("Style example added.");
  } catch (err) {
    showToast(err.message);
  }
});

els.openImportBtn.addEventListener("click", () => {
  els.importDialog.showModal();
});

els.importForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(els.importForm);
  const payload = {
    owner_name: String(fd.get("owner_name") || "").trim(),
    tag: String(fd.get("tag") || "imported").trim(),
    transcript: String(fd.get("transcript") || ""),
  };
  try {
    const res = await apiFetch("/api/examples/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    els.importForm.reset();
    els.importDialog.close();
    await Promise.all([refreshExamples(), refreshHealth()]);
    showToast(`Imported ${res.imported_count} style examples!`);
  } catch (err) {
    showToast(err.message);
  }
});

els.knowledgeForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(els.knowledgeForm);
  const payload = {
    title: String(fd.get("title") || "").trim(),
    content: String(fd.get("content") || "").trim(),
    source: "manual",
  };
  try {
    await apiFetch("/api/knowledge", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    els.knowledgeForm.reset();
    await Promise.all([refreshKnowledge(), refreshHealth()]);
    showToast("Saved to knowledge base.");
  } catch (err) {
    showToast(err.message);
  }
});

els.uploadForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fileInput = document.getElementById("kb-file");
  const file = fileInput.files?.[0];
  if (!file) {
    showToast("Choose a UTF-8 text file first.");
    return;
  }
  const fd = new FormData();
  fd.append("file", file);
  try {
    await apiFetch("/api/knowledge/upload", { method: "POST", body: fd });
    els.uploadForm.reset();
    await Promise.all([refreshKnowledge(), refreshHealth()]);
    showToast(`Uploaded ${file.name}.`);
  } catch (err) {
    showToast(err.message);
  }
});

for (const copyBtn of document.querySelectorAll(".copy-btn")) {
  copyBtn.addEventListener("click", async () => {
    const target = document.getElementById(copyBtn.dataset.copyTarget);
    if (!target) return;
    try {
      await navigator.clipboard.writeText(target.textContent || "");
      showToast("Copied snippet to clipboard.");
    } catch {
      showToast("Copy failed — select and copy manually.");
    }
  });
}

els.openSettingsBtn.addEventListener("click", () => {
  updateSystemThemeLabel();
  let storedTheme = "light dark";
  try {
    const saved = localStorage.getItem("color-scheme");
    if (saved === "light" || saved === "dark") storedTheme = saved;
  } catch {
    // ignore
  }
  const radio = els.settingsForm.querySelector(`input[name="theme"][value="${storedTheme}"]`);
  if (radio) radio.checked = true;
  els.apiKeyInput.value = getStoredApiKey();
  els.settingsDialog.showModal();
});

els.settingsForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(els.settingsForm);
  const theme = String(fd.get("theme") || "light dark");
  const apiKey = String(fd.get("api_key") || "").trim();
  applyThemeChoice(theme);
  try {
    if (apiKey) {
      localStorage.setItem("twinbot_api_key", apiKey);
    } else {
      localStorage.removeItem("twinbot_api_key");
    }
  } catch {
    // ignore
  }
  els.settingsDialog.close();
  await bootstrap();
  showToast("Settings saved.");
});

async function bootstrap() {
  renderIntegrationSnippets();
  try {
    await refreshHealth();
    await Promise.all([
      refreshPersona(),
      refreshConversations(),
      refreshExamples(),
      refreshKnowledge(),
    ]);
    renderGreetingIfEmpty();
  } catch (err) {
    showToast(err.message);
  }
}

bootstrap();
