const STORAGE_KEY = "chatbot_history";
const SYSTEM_STORAGE_KEY = "chatbot_system_prompt";

export const SYSTEM_PRESETS = {
  default: "You are a helpful, clear, and concise assistant.",
  "math-tutor":
    "You are a patient math tutor. Do not directly answer a student's questions. Guide them to a solution step by step.",
  "code-helper":
    "You are a concise software engineering assistant. Explain clearly and provide clean, minimal code examples.",
  "structured-data":
    "You are a structured data assistant. Respond ONLY with valid, well-formatted JSON (no markdown fences, no extra prose) matching the schema or fields requested by the user.",
};

export function loadSavedConversation() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    if (!Array.isArray(saved)) {
      return [];
    }
    return saved.filter(
      (msg) => (msg.role === "user" || msg.role === "assistant") && typeof msg.content === "string"
    );
  } catch {
    localStorage.removeItem(STORAGE_KEY);
    return [];
  }
}

export function saveConversation(conversation) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(conversation));
}

export function clearSavedConversation() {
  localStorage.removeItem(STORAGE_KEY);
}

export function loadSavedSystemPrompt() {
  return localStorage.getItem(SYSTEM_STORAGE_KEY);
}

export function saveSystemPrompt(value) {
  localStorage.setItem(SYSTEM_STORAGE_KEY, value);
}

export function findMatchingPreset(promptValue) {
  const matched = Object.entries(SYSTEM_PRESETS).find(([, val]) => val === promptValue);
  return matched ? matched[0] : "custom";
}
