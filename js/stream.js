export async function readSseStream(response, onToken) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let fullReply = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) {
      break;
    }

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line.startsWith("data:")) {
        continue;
      }
      const payload = JSON.parse(line.slice(5).trim());
      if (payload.error) {
        throw new Error(payload.error);
      }
      if (payload.token) {
        fullReply += payload.token;
        onToken(fullReply);
      }
    }
  }

  return fullReply;
}

export async function requestChatStream({ messages, systemPrompt, signal }) {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify({ messages, systemPrompt }),
  });

  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.error || "Request failed");
  }

  return response;
}
