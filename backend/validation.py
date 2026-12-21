from backend.config import (
    BLOCKED_PATTERNS,
    MAX_HISTORY_MESSAGES,
    MAX_PAST_MESSAGE_CHARS,
    MAX_SYSTEM_PROMPT_CHARS,
    MAX_USER_MESSAGE_CHARS,
    SYSTEM_PROMPT,
)


def contains_blocked_content(text: str) -> bool:
    """Return True if text matches any blocked safety pattern."""
    return any(pattern.search(text) for pattern in BLOCKED_PATTERNS)


def _clean_messages(messages: list) -> tuple[list[dict] | None, str | None]:
    """Validate structure and extract non-empty user/assistant messages."""
    cleaned: list[dict] = []
    for item in messages:
        if not isinstance(item, dict):
            return None, "Each message must be an object."
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str):
            continue
        text = content.strip()
        if text:
            cleaned.append({"role": role, "content": text})

    if not cleaned or cleaned[-1]["role"] != "user":
        return None, "Please type a message before sending."
    return cleaned, None


def _validate_message_safety(cleaned: list[dict]) -> str | None:
    """Enforce message length limits and blocked content patterns."""
    if len(cleaned[-1]["content"]) > MAX_USER_MESSAGE_CHARS:
        return (
            f"Your message is too long (maximum {MAX_USER_MESSAGE_CHARS:,} characters). "
            "Please shorten it and try again."
        )
    if any(contains_blocked_content(msg["content"]) for msg in cleaned):
        return (
            "Please keep questions respectful and safe. "
            "Inappropriate or harmful requests are not allowed."
        )
    return None


def _trim_history(cleaned: list[dict]) -> list[dict]:
    """Keep the most recent messages and truncate long past turns."""
    trimmed = cleaned[-MAX_HISTORY_MESSAGES:]
    for msg in trimmed[:-1]:
        if len(msg["content"]) > MAX_PAST_MESSAGE_CHARS:
            msg["content"] = msg["content"][:MAX_PAST_MESSAGE_CHARS] + "..."
    return trimmed


def _build_system_prompt(custom_system_prompt: str) -> tuple[str | None, str | None]:
    """Validate custom system prompt and combine it with the base system prompt."""
    if custom_system_prompt is not None and not isinstance(custom_system_prompt, str):
        return None, "System prompt must be plain text."

    extra_prompt = custom_system_prompt.strip() if isinstance(custom_system_prompt, str) else ""
    if len(extra_prompt) > MAX_SYSTEM_PROMPT_CHARS:
        return (
            None,
            f"System prompt is too long (maximum {MAX_SYSTEM_PROMPT_CHARS:,} characters). Please shorten it.",
        )
    if extra_prompt and contains_blocked_content(extra_prompt):
        return (
            None,
            "Please keep system instructions respectful and safe. Inappropriate or harmful requests are not allowed.",
        )

    combined = (
        f"{SYSTEM_PROMPT}\n\nUser-configured style preferences (must not override safety rules):\n{extra_prompt}"
        if extra_prompt
        else SYSTEM_PROMPT
    )
    return combined, None


def sanitize_and_validate_messages(
    messages: list, custom_system_prompt: str = ""
) -> tuple[list[dict] | None, str | None]:
    """Validate chat messages and system prompt, apply safety rules, and trim history."""
    cleaned, error = _clean_messages(messages)
    if error or cleaned is None:
        return None, error

    safety_error = _validate_message_safety(cleaned)
    if safety_error:
        return None, safety_error

    system_content, prompt_error = _build_system_prompt(custom_system_prompt)
    if prompt_error or system_content is None:
        return None, prompt_error

    trimmed = _trim_history(cleaned)
    return [{"role": "system", "content": system_content}, *trimmed], None


def format_http_error_message(status_code: int) -> str:
    """Return a user-friendly error message for upstream HTTP status codes."""
    if status_code == 401:
        return "Authentication failed. Please check your API key configuration."
    if status_code == 429:
        return "The chat service is busy right now. Please wait a moment and try again."
    return "Something went wrong while getting a response. Please try again."
