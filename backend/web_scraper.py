"""Safe public webpage text extractor with SSRF protection."""

from html.parser import HTMLParser
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

URL_PATTERN = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
MAX_FETCH_BYTES = 250_000
MAX_EXTRACTED_CHARS = 4_000

_SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title = ""
        self.description = ""
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower in _SKIP_TAGS:
            self._skip_depth += 1
            return
        if lower == "title":
            self._in_title = True
        if lower == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if attr_map.get("name", "").lower() == "description" and attr_map.get("content"):
                self.description = attr_map["content"].strip()

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in _SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif lower == "title":
            self._in_title = False
        elif lower in {"p", "div", "li", "h1", "h2", "h3", "h4", "tr", "br"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        text = " ".join(data.split())
        if not text:
            return
        if self._in_title:
            self.title = f"{self.title} {text}".strip()
        else:
            self._parts.append(text + " ")

    def get_text(self) -> str:
        raw = "".join(self._parts)
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        return "\n".join(lines)


def _is_public_host(hostname: str) -> bool:
    """Resolve hostname and reject loopback, private, link-local, or reserved IPs."""
    if not hostname:
        return False
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False

    for info in infos:
        ip_str = info[4][0].split("%", 1)[0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            return False
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return False
    return True


def extract_first_url(text: str) -> str | None:
    """Return the first HTTP/HTTPS URL found in text, if any."""
    match = URL_PATTERN.search(text)
    return match.group(0).rstrip(".,;:") if match else None


def fetch_webpage_summary(url: str) -> tuple[str | None, str | None]:
    """Fetch a public webpage and return (summary_text, error_note)."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None, "Invalid URL scheme or host."

    if not _is_public_host(parsed.hostname):
        return None, "Blocked non-public or unresolvable host."

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; SparkAI/1.0)",
            "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            content_type = resp.headers.get("Content-Type", "").lower()
            if "html" not in content_type and "text/plain" not in content_type:
                return None, f"Unsupported content type: {content_type or 'unknown'}"
            raw_bytes = resp.read(MAX_FETCH_BYTES)
            charset = resp.headers.get_content_charset() or "utf-8"
            html_text = raw_bytes.decode(charset, errors="replace")
    except urllib.error.HTTPError as exc:
        return None, f"HTTP {exc.code} when fetching {url}"
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return None, f"Could not reach {url}: {exc}"

    if "text/plain" in content_type:
        body_text = html_text.strip()[:MAX_EXTRACTED_CHARS]
        return f"URL: {url}\nContent:\n{body_text}", None

    extractor = _TextExtractor()
    extractor.feed(html_text)
    body_text = extractor.get_text()[:MAX_EXTRACTED_CHARS]

    sections = [f"URL: {url}"]
    if extractor.title:
        sections.append(f"Title: {extractor.title}")
    if extractor.description:
        sections.append(f"Description: {extractor.description}")
    sections.append(f"Extracted Text:\n{body_text or '(No readable static HTML text; page may require JavaScript rendering.)'}")
    return "\n".join(sections), None
