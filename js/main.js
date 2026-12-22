import { renderRichContent } from "./markdown.js";
import {
  clearSavedConversation,
  findMatchingPreset,
  loadSavedConversation,
  loadSavedSystemPrompt,
  saveConversation,
  saveSystemPrompt,
  SYSTEM_PRESETS,
} from "./storage.js";
import { readSseStream, requestChatStream } from "./stream.js";
import { gradeResponse, validateInput } from "./validation.js";

const messagesEl = document.getElementById("messages");
const chatForm = document.getElementById("chat-form");
const promptInput = document.getElementById("prompt-input");
const sendBtn = document.getElementById("send-btn");
const clearBtn = document.getElementById("clear-btn");
const turnCountEl = document.getElementById("turn-count");
const statusBadgeEl = document.getElementById("status-badge");
const toggleSystemBtn = document.getElementById("toggle-system-btn");
const systemPanel = document.getElementById("system-panel");
const systemPresetEl = document.getElementById("system-preset");
const systemPromptInput = document.getElementById("system-prompt-input");
const suggestionsEl = document.getElementById("suggestions");
const validationMsgEl = document.getElementById("validation-msg");

let activeController = null;
const conversation = [];

function updateTurnCount() {
  if (!turnCountEl) {
    return;
  }
  const count = conversation.length;
  turnCountEl.textContent = `${count} ${count === 1 ? "message" : "messages"}`;
}

function showValidationError(message) {
  if (!validationMsgEl) {
    return;
  }
  validationMsgEl.textContent = message;
  validationMsgEl.hidden = false;
}

function clearValidationError() {
  if (!validationMsgEl) {
    return;
  }
  validationMsgEl.textContent = "";
  validationMsgEl.hidden = true;
}

function formatPlainTextForCopy(rawText) {
  return rawText
    .replaceAll("&nbsp;", " ")
    .split("\n")
    .map((line) => {
      const trimmed = line.trim();
      if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
        return line.replace(/<br\s*\/?>/gi, "; ");
      }
      return line.replace(/<br\s*\/?>/gi, "\n");
    })
    .join("\n");
}

async function copyMessageContent(rawText, bubble) {
  const plainText = formatPlainTextForCopy(rawText);
  if (bubble && typeof ClipboardItem !== "undefined" && navigator.clipboard.write) {
    const clone = bubble.cloneNode(true);
    clone.querySelectorAll(".code-copy-btn").forEach((btn) => btn.remove());
    const htmlBlob = new Blob([clone.innerHTML], { type: "text/html" });
    const textBlob = new Blob([plainText], { type: "text/plain" });
    try {
      await navigator.clipboard.write([
        new ClipboardItem({ "text/html": htmlBlob, "text/plain": textBlob }),
      ]);
      return;
    } catch {
      // Fall back to plain text clipboard write
    }
  }
  await navigator.clipboard.writeText(plainText);
}

function attachCopyButton(wrapper, getText, grade = null, bubble = null) {
  const actions = document.createElement("div");
  actions.className = "msg-actions";

  if (grade) {
    const badge = document.createElement("span");
    badge.className = `grade-badge ${grade.ok ? "is-pass" : "is-warn"}`;
    badge.textContent = `${grade.ok ? "✓" : "⚠"} ${grade.label}`;
    actions.appendChild(badge);
  }

  const copyBtn = document.createElement("button");
  copyBtn.type = "button";
  copyBtn.className = "copy-btn";
  copyBtn.textContent = "Copy";
  copyBtn.addEventListener("click", async () => {
    try {
      await copyMessageContent(getText(), bubble);
      copyBtn.textContent = "Copied!";
      setTimeout(() => {
        copyBtn.textContent = "Copy";
      }, 1500);
    } catch {
      copyBtn.textContent = "Failed";
    }
  });

  actions.appendChild(copyBtn);
  wrapper.appendChild(actions);
}

function appendMessage(role, text, extraClass = "") {
  const wrapper = document.createElement("div");
  wrapper.className = extraClass ? `message ${role} ${extraClass}` : `message ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  if (!extraClass.includes("error") && text !== "Thinking...") {
    bubble.classList.add("rich-content");
    bubble.innerHTML = renderRichContent(text);
  } else {
    bubble.textContent = text;
  }

  wrapper.appendChild(bubble);
  if (role === "assistant" && !extraClass.includes("error") && text !== "Thinking...") {
    attachCopyButton(wrapper, () => text, null, bubble);
  }
  messagesEl.appendChild(wrapper);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return bubble;
}

function setLoading(isLoading) {
  promptInput.disabled = isLoading;
  sendBtn.disabled = false;
  sendBtn.classList.toggle("stop-mode", isLoading);
  sendBtn.textContent = isLoading ? "Stop" : "Send";
  if (statusBadgeEl) {
    statusBadgeEl.classList.toggle("is-busy", isLoading);
    const statusText = statusBadgeEl.querySelector(".status-text");
    if (statusText) {
      statusText.textContent = isLoading ? "Generating..." : "Ready";
    }
  }
}

function finalizeAssistantReply(bubble, fullReply) {
  conversation.push({ role: "assistant", content: fullReply });
  const grade = gradeResponse(fullReply, systemPresetEl?.value || "default");
  attachCopyButton(bubble.parentElement, () => fullReply, grade, bubble);
  saveConversation(conversation);
  updateTurnCount();
}

function handleSendError(error, bubble, partialReply) {
  if (error.name === "AbortError") {
    if (partialReply) {
      finalizeAssistantReply(bubble, partialReply);
    } else {
      bubble.textContent = "Generation stopped.";
      conversation.pop();
    }
    return;
  }

  bubble.classList.remove("rich-content");
  bubble.parentElement.classList.add("error");
  bubble.textContent =
    error.message === "Failed to fetch"
      ? "Unable to reach the server. Please make sure the app is running and try again."
      : error.message;
  conversation.pop();
}

async function sendMessage(text) {
  const validationError = validateInput(text, systemPromptInput.value);
  if (validationError) {
    showValidationError(validationError);
    promptInput.focus();
    return;
  }

  clearValidationError();
  const trimmed = text.trim();

  if (suggestionsEl) {
    suggestionsEl.hidden = true;
  }
  conversation.push({ role: "user", content: trimmed });
  appendMessage("user", trimmed);
  promptInput.value = "";
  promptInput.style.height = "auto";
  setLoading(true);

  const thinkingBubble = appendMessage("assistant", "Thinking...");
  thinkingBubble.classList.remove("rich-content");
  thinkingBubble.innerHTML =
    '<span class="typing-dots" aria-label="Thinking"><span></span><span></span><span></span></span>';
  activeController = new AbortController();
  let fullReply = "";

  try {
    const response = await requestChatStream({
      messages: conversation,
      systemPrompt: systemPromptInput.value,
      signal: activeController.signal,
    });

    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      const data = await response.json();
      fullReply = data.reply || "";
      thinkingBubble.classList.add("rich-content");
      thinkingBubble.innerHTML = renderRichContent(fullReply);
    } else {
      thinkingBubble.classList.add("rich-content", "streaming-cursor");
      fullReply = await readSseStream(response, (updatedReply) => {
        fullReply = updatedReply;
        thinkingBubble.innerHTML = renderRichContent(updatedReply);
        messagesEl.scrollTop = messagesEl.scrollHeight;
      });
    }

    if (!fullReply) {
      fullReply = "No response received.";
      thinkingBubble.innerHTML = renderRichContent(fullReply);
    }

    finalizeAssistantReply(thinkingBubble, fullReply);
  } catch (error) {
    handleSendError(error, thinkingBubble, fullReply);
  } finally {
    activeController = null;
    thinkingBubble.classList.remove("streaming-cursor");
    setLoading(false);
    promptInput.focus();
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }
}

function initHistory() {
  const saved = loadSavedConversation();
  if (saved.length > 0) {
    messagesEl.innerHTML = "";
    for (const msg of saved) {
      conversation.push({ role: msg.role, content: msg.content });
      appendMessage(msg.role, msg.content);
    }
  }
  updateTurnCount();
}

function initSystemPrompt() {
  const saved = loadSavedSystemPrompt();
  if (saved !== null) {
    systemPromptInput.value = saved;
    systemPresetEl.value = findMatchingPreset(saved);
  } else {
    systemPresetEl.value = "default";
    systemPromptInput.value = SYSTEM_PRESETS.default;
  }
}

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  if (activeController) {
    activeController.abort();
    return;
  }
  void sendMessage(promptInput.value);
});

if (suggestionsEl) {
  suggestionsEl.addEventListener("click", (event) => {
    const chip = event.target.closest(".chip");
    if (!chip || activeController) {
      return;
    }
    if (chip.dataset.preset && SYSTEM_PRESETS[chip.dataset.preset]) {
      systemPresetEl.value = chip.dataset.preset;
      systemPromptInput.value = SYSTEM_PRESETS[chip.dataset.preset];
      saveSystemPrompt(systemPromptInput.value);
    }
    void sendMessage(chip.dataset.prompt || chip.textContent);
  });
}

promptInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    void sendMessage(promptInput.value);
  }
});

promptInput.addEventListener("input", () => {
  clearValidationError();
  promptInput.style.height = "auto";
  promptInput.style.height = `${Math.min(promptInput.scrollHeight, 140)}px`;
});

clearBtn.addEventListener("click", () => {
  if (activeController) {
    activeController.abort();
  }
  conversation.length = 0;
  clearSavedConversation();
  updateTurnCount();
  messagesEl.innerHTML = "";
  appendMessage("assistant", "Chat cleared. Ask me anything!");
  if (suggestionsEl) {
    suggestionsEl.hidden = false;
    messagesEl.appendChild(suggestionsEl);
  }
  promptInput.focus();
});

toggleSystemBtn.addEventListener("click", () => {
  systemPanel.hidden = !systemPanel.hidden;
  toggleSystemBtn.classList.toggle("active", !systemPanel.hidden);
});

systemPresetEl.addEventListener("change", () => {
  const preset = systemPresetEl.value;
  if (preset !== "custom" && SYSTEM_PRESETS[preset]) {
    systemPromptInput.value = SYSTEM_PRESETS[preset];
    saveSystemPrompt(systemPromptInput.value);
  }
});

systemPromptInput.addEventListener("input", () => {
  clearValidationError();
  saveSystemPrompt(systemPromptInput.value);
  systemPresetEl.value = findMatchingPreset(systemPromptInput.value);
});

messagesEl.addEventListener("click", async (event) => {
  const btn = event.target.closest(".code-copy-btn");
  if (!btn) {
    return;
  }
  const codeEl = btn.closest(".code-block")?.querySelector("code");
  if (!codeEl) {
    return;
  }
  try {
    await navigator.clipboard.writeText(codeEl.textContent || "");
    btn.textContent = "Copied!";
    setTimeout(() => {
      btn.textContent = "Copy";
    }, 1500);
  } catch {
    btn.textContent = "Failed";
  }
});

initSystemPrompt();
initHistory();
