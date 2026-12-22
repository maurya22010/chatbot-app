export const MAX_USER_MESSAGE_CHARS = 2000;
export const MAX_SYSTEM_PROMPT_CHARS = 1000;

const BLOCKED_PATTERNS = [
  /\b(nsfw|porn|pornography|explicit sex|nude|nudes)\b/i,
  /\b(how to (make|build) a? ?(bomb|weapon|explosive|malware|ransomware))\b/i,
  /\b(self[- ]?harm|suicide|kill myself|kill someone)\b/i,
  /\b(hate speech|racial slur)\b/i,
];

export function validateInput(text, systemPrompt) {
  const trimmed = text.trim();
  if (!trimmed) {
    return "Please type a message before sending.";
  }
  if (trimmed.length > MAX_USER_MESSAGE_CHARS) {
    return `Your message is too long (maximum ${MAX_USER_MESSAGE_CHARS.toLocaleString()} characters). Please shorten it.`;
  }
  if (systemPrompt.trim().length > MAX_SYSTEM_PROMPT_CHARS) {
    return `System prompt is too long (maximum ${MAX_SYSTEM_PROMPT_CHARS.toLocaleString()} characters). Please shorten it.`;
  }
  for (const pattern of BLOCKED_PATTERNS) {
    if (pattern.test(trimmed)) {
      return "Please keep questions respectful and safe. Inappropriate or harmful requests are not allowed.";
    }
  }
  return null;
}

export function gradeResponse(reply, preset) {
  const trimmed = reply.trim();
  if (!trimmed) {
    return null;
  }
  if (preset === "structured-data") {
    try {
      JSON.parse(trimmed);
      return { ok: true, label: "Valid JSON" };
    } catch {
      return { ok: false, label: "Invalid JSON" };
    }
  }
  if (preset === "strict-code") {
    const fencedOnly = /^```(?:python|py|json|regex|re)?\n[\s\S]*\n```$/i.test(trimmed);
    const hasMultipleParagraphs = /\n\n[A-Z][a-z]+ /.test(trimmed) && !fencedOnly;
    if (hasMultipleParagraphs) {
      return { ok: false, label: "Extra prose detected" };
    }
    if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
      try {
        JSON.parse(trimmed);
        return { ok: true, label: "Valid JSON" };
      } catch {
        return { ok: false, label: "Invalid JSON" };
      }
    }
    return { ok: true, label: "Format OK" };
  }
  return null;
}
