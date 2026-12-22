const STORAGE_KEY = "chatbot_history";
const SYSTEM_STORAGE_KEY = "chatbot_system_prompt";

export const SYSTEM_PRESETS = {
  default: "You are a helpful, clear, and concise assistant.",
  "weather-forecaster":
    "You are an expert weather forecaster. Use any provided <live_weather_data> to deliver clear current conditions, a 3-day outlook, and practical advice (clothing, travel, rain/wind). If no live data is provided, ask the user for a city or location.",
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
