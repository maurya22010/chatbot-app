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
