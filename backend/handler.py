from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler
import json
import threading
import time
import urllib.error
from urllib.parse import urlparse

from backend.api_client import iter_stream_tokens, open_chat_stream
from backend.config import (
    BASE_DIR,
    MAX_REQUEST_BYTES,
    RATE_LIMIT_MAX_REQUESTS,
    RATE_LIMIT_WINDOW_SECONDS,
    get_settings,
)
from backend.validation import format_http_error_message, sanitize_and_validate_messages
from backend.weather_client import extract_weather_location, fetch_weather_summary
from backend.web_scraper import extract_first_url, fetch_webpage_summary

JS_CONTENT_TYPE = "application/javascript; charset=utf-8"

CSP_POLICY = (
    "default-src 'self'; "
    "style-src 'self'; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)

_rate_lock = threading.Lock()
_request_timestamps: dict[str, deque[float]] = defaultdict(deque)


def _is_rate_limited(client_ip: str) -> bool:
    """Enforce a sliding-window rate limit per client IP."""
    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    with _rate_lock:
        timestamps = _request_timestamps[client_ip]
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()
        if len(timestamps) >= RATE_LIMIT_MAX_REQUESTS:
            return True
        timestamps.append(now)
        return False

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml; charset=utf-8"),
    "/og-image.jpg": ("og-image.jpg", "image/jpeg"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/js/main.js": ("js/main.js", JS_CONTENT_TYPE),
    "/js/markdown.js": ("js/markdown.js", JS_CONTENT_TYPE),
    "/js/storage.js": ("js/storage.js", JS_CONTENT_TYPE),
    "/js/stream.js": ("js/stream.js", JS_CONTENT_TYPE),
    "/js/validation.js": ("js/validation.js", JS_CONTENT_TYPE),
}


class ChatHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def send_security_headers(self, include_csp: bool = False) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if include_csp:
            self.send_header("Content-Security-Policy", CSP_POLICY)

    def send_json(self, status: int, data: dict) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_security_headers()
        self.end_headers()
        self.wfile.write(body)

    def send_sse_error(self, message: str) -> None:
        event = f"data: {json.dumps({'error': message})}\n\n".encode("utf-8")
        self.wfile.write(event)
        self.wfile.flush()

    def _is_valid_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        parsed = urlparse(origin)
        host = self.headers.get("Host", "")
        return parsed.scheme in ("http", "https") and parsed.netloc == host

    def do_GET(self) -> None:
        route = self.path.split("?", 1)[0]
        if route not in STATIC_FILES:
            self.send_json(404, {"error": "Not found"})
            return

        relative_path, content_type = STATIC_FILES[route]
        file_path = BASE_DIR / relative_path
        if not file_path.exists():
            self.send_json(404, {"error": f"{relative_path} not found"})
            return

        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_security_headers(include_csp=content_type.startswith("text/html"))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        route = self.path.split("?", 1)[0]
        if route != "/api/chat":
            self.send_json(404, {"error": "Not found"})
            return

        if not self._is_valid_origin():
            self.send_json(403, {"error": "Forbidden origin."})
            return

        client_ip = self.client_address[0] if self.client_address else "unknown"
        if _is_rate_limited(client_ip):
            self.send_json(429, {"error": "Too many requests. Please wait a moment and try again."})
            return

        content_type = self.headers.get("Content-Type", "")
        if not content_type.lower().startswith("application/json"):
            self.send_json(415, {"error": "Unsupported media type. Expected application/json."})
            return

        settings = get_settings()
        if not settings.api_key:
            self.send_json(
                500,
                {"error": "Chat service is not configured yet. Please check your server settings."},
            )
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(
                400,
                {"error": "We couldn't read your request. Please refresh the page and try again."},
            )
            return

        if length <= 0:
            self.send_json(400, {"error": "Request body cannot be empty."})
            return
        if length > MAX_REQUEST_BYTES:
            self.send_json(413, {"error": "Request payload is too large."})
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(
                400,
                {"error": "We couldn't read your request. Please refresh the page and try again."},
            )
            return

        if not isinstance(body, dict):
            self.send_json(400, {"error": "Invalid request format."})
            return

        messages = body.get("messages")
        if not isinstance(messages, list) or not messages:
            self.send_json(400, {"error": "Please type a message before sending."})
            return

        safe_messages, validation_error = sanitize_and_validate_messages(
            messages, body.get("systemPrompt", "")
        )
        if validation_error:
            self.send_json(400, {"error": validation_error})
            return

        if settings.weather_api_key:
            system_text = safe_messages[0]["content"]
            is_weather_mode = "weather forecaster" in system_text.lower()
            location = extract_weather_location(safe_messages[-1]["content"], is_weather_mode=is_weather_mode)
            if location:
                weather_summary = fetch_weather_summary(location, settings.weather_api_key)
                if weather_summary:
                    safe_messages[0]["content"] = (
                        f"{system_text}\n\n<live_weather_data>\n{weather_summary}\n</live_weather_data>"
                    )

        target_url = extract_first_url(safe_messages[-1]["content"])
        if target_url:
            page_summary, scrape_error = fetch_webpage_summary(target_url)
            if page_summary:
                safe_messages[0]["content"] = (
                    f"{safe_messages[0]['content']}\n\n"
                    f"Use the following fetched webpage content to answer the user's request:\n"
                    f"<scraped_web_content>\n{page_summary}\n</scraped_web_content>"
                )
            elif scrape_error:
                safe_messages[0]["content"] = (
                    f"{safe_messages[0]['content']}\n\n"
                    f"<scraped_web_error>{scrape_error}</scraped_web_error>"
                )

        stream_started = False
        try:
            with open_chat_stream(
                safe_messages,
                settings.model,
                settings.api_key,
                max_tokens=settings.max_tokens,
                temperature=settings.temperature,
            ) as upstream:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.send_security_headers()
                self.end_headers()
                stream_started = True

                for token in iter_stream_tokens(upstream):
                    event = f"data: {json.dumps({'token': token})}\n\n".encode("utf-8")
                    self.wfile.write(event)
                    self.wfile.flush()

                self.wfile.write(b'data: {"done": true}\n\n')
                self.wfile.flush()
        except urllib.error.HTTPError as exc:
            error_msg = format_http_error_message(exc.code)
            if stream_started:
                self.send_sse_error(error_msg)
            else:
                self.send_json(exc.code, {"error": error_msg})
        except urllib.error.URLError:
            error_msg = "Couldn't reach the AI service. Please check your internet connection and try again."
            if stream_started:
                self.send_sse_error(error_msg)
            else:
                self.send_json(502, {"error": error_msg})
        except (BrokenPipeError, ConnectionResetError):
            pass
