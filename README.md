# SparkAI

A lightweight, dependency-free Python + Vanilla JS streaming AI chat application powered by the Groq Chat Completions API, with live weather forecasting, safe webpage summarization, and built-in prompt evaluation tools.

## Features

- **Real-time SSE streaming**: Streams assistant tokens incrementally over Server-Sent Events (`POST /api/chat`) with live **Ready / Generating...** status and message count badges.
- **Zero external Python dependencies**: Built with Python's standard library (`http.server`, `urllib.request`, `html.parser`, `ssl`, `json`, `ast`).
- **Rich Markdown, JSON & Copy support**:
  - Renders headings, lists, tables, blockquotes, inline code, `<br>`-separated code blocks inside tables, and formatted JSON responses.
  - Copies both clean `text/html` (for rich-text editors) and normalized `text/plain` (without raw `<br>` tags).
- **Customizable system prompts**: Includes built-in presets (*Default Assistant*, *Patient Math Tutor*, *Concise Code Helper*, *Code Only (Python / JSON / Regex)*, *Structured Data (JSON)*, *Weather Forecaster*, *Web Page Summarizer*) and custom prompt persistence via `localStorage`.
- **Live Weather Forecasting**: Integrates with [WeatherAPI.com](https://www.weatherapi.com/) on the backend to inject current conditions and 3-day forecasts for weather queries.
- **Safe Webpage Summarization**: Fetches public `http://`/`https://` URLs mentioned in chat with SSRF protection (blocking private, loopback, and reserved IPs) and injects extracted page content for summarization.
- **In-app & CLI Prompt Graders**:
  - Displays live `✓` / `⚠` Format and Valid JSON badges on assistant replies in *Code Only* and *Structured Data* modes.
  - Includes `evals.py` to run automated Format and Valid Syntax checks (`Python`, `JSON`, `Regex`).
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
├── evals.py                # Automated prompt eval runner (Format & Valid Syntax graders)
├── index.html              # SparkAI chat UI
├── style.css               # Dark theme & responsive styles
├── .env.example            # Environment variable template
├── backend/
│   ├── api_client.py       # Groq streaming HTTP client & SSE token parser
│   ├── config.py           # Settings loader, limits, and safety patterns
│   ├── handler.py          # HTTP/SSE request handler, headers, and rate limiter
│   ├── validation.py       # Input sanitization, history trimming, error formatting
│   ├── weather_client.py   # WeatherAPI.com client & location extractor
│   └── web_scraper.py      # Public webpage text extractor with SSRF protection
└── js/
    ├── main.js             # Chat state, UI events, rich Copy, and streaming lifecycle
    ├── markdown.js         # HTML-escaped Markdown & JSON renderer
    ├── storage.js          # localStorage persistence & system prompt presets
    ├── stream.js           # Fetch + SSE stream reader
    └── validation.js       # Client-side input validation & response grader
```

## Setup & Running

1. **Configure environment variables**

   Copy `.env.example` to `.env` and add your API keys:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env`:

   ```env
   GROQ_API_KEY=your_groq_api_key_here
   GROQ_MODEL=openai/gpt-oss-120b
   MAX_TOKENS=2048
   TEMPERATURE=0.3
   PORT=8000
   WEATHER_API_KEY=your_weatherapi_key_here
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

## Running Prompt Evaluations

Run the offline Code Grader checks:

```powershell
python evals.py
```

Run against the live Groq API:

```powershell
python evals.py --live
```

## License

See [LICENSE](LICENSE) for details.
