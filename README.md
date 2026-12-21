# SparkAI

A lightweight, dependency-free Python + Vanilla JS streaming AI chat application powered by the Groq Chat Completions API.

## Features

- **Real-time SSE streaming**: Streams assistant tokens incrementally over Server-Sent Events (`POST /api/chat`).
- **Zero external Python dependencies**: Built with Python's standard library (`http.server`, `urllib.request`, `ssl`, `json`).
- **Rich Markdown & JSON rendering**: Supports headings, lists, tables, blockquotes, inline code, syntax-labelled code blocks with copy buttons, and formatted JSON responses.
- **Customizable system prompts**: Includes built-in presets (*Default Assistant*, *Patient Math Tutor*, *Concise Code Helper*, *Structured Data (JSON)*) and custom prompt persistence via `localStorage`.
- **Optional HTTPS/TLS**: Supports `SSL_CERT_FILE` and `SSL_KEY_FILE` for serving over `https://`.
- **Built-in security controls**:
  - Server-side API key isolation (`.env` excluded by `.gitignore`)
  - Explicit static file allowlist (prevents path traversal)
  - Security headers (`Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`)
  - Origin and `Content-Type: application/json` validation
  - Sliding-window per-IP rate limiting (20 requests / 60s)
  - Request payload size cap (32 KB), input length limits, and safety pattern filtering across conversation history and system prompts

## Project Structure

```text
.
├── app.py                  # Server entrypoint (ThreadingHTTPServer + optional TLS)
├── index.html              # SparkAI chat UI
├── style.css               # Dark theme & responsive styles
├── .env.example            # Environment variable template
├── backend/
│   ├── api_client.py       # Groq streaming HTTP client & SSE token parser
│   ├── config.py           # Settings loader, limits, and safety patterns
│   ├── handler.py          # HTTP/SSE request handler, headers, and rate limiter
│   └── validation.py       # Input sanitization, history trimming, error formatting
└── js/
    ├── main.js             # Chat state, UI events, and streaming lifecycle
    ├── markdown.js         # HTML-escaped Markdown & JSON renderer
    ├── storage.js          # localStorage persistence & system prompt presets
    ├── stream.js           # Fetch + SSE stream reader
    └── validation.js       # Client-side input validation
```

## Setup & Running

1. **Configure environment variables**

   Copy `.env.example` to `.env` and add your Groq API key:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env`:

   ```env
   GROQ_API_KEY=your_groq_api_key_here
   GROQ_MODEL=openai/gpt-oss-120b
   MAX_TOKENS=512
   TEMPERATURE=0.3
   PORT=8000
   ```

   Optional TLS variables (to serve over `https://`):

   ```env
   SSL_CERT_FILE=path/to/cert.pem
   SSL_KEY_FILE=path/to/key.pem
   ```

2. **Start the server**

   ```powershell
   python app.py
   ```

3. **Open in browser**

   Visit `http://127.0.0.1:8000` (or `https://127.0.0.1:8000` when TLS certificates are configured).

## License

See [LICENSE](LICENSE) for details.