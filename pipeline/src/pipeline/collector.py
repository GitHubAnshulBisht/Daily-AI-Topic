import re
from pathlib import Path
from urllib.parse import urlparse
import feedparser
import httpx
import yaml
from bs4 import BeautifulSoup

from pipeline.models import FeedItem, SourceDocument

# Patterns commonly used in prompt injection inside fetched web pages.
_INJECTION_LINE_PATTERNS = [
    re.compile(r"<\s*/?\s*UNTRUSTED_SOURCE_DATA[^>]*>", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|developer|instruction)\s*>", re.IGNORECASE),
    re.compile(r"(?i)^\s*(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above)\s+instructions.*$"),
    re.compile(r"(?i)^\s*you\s+are\s+now\s+.*$"),
    re.compile(r"(?i)^\s*system\s+override\s*:.*$"),
]


def load_sources_config(sources_file: Path) -> dict:
    """Load /content/sources.yaml containing allowed_domains and feeds."""
    return yaml.safe_load(sources_file.read_text(encoding="utf-8"))


def is_allowed_url(url: str, allowed_domains: list[str] | set[str]) -> bool:
    """Check that URL uses HTTPS and belongs to an allowlisted domain."""
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    normalized = {d.lower().lstrip(".") for d in allowed_domains}
    return host in normalized or any(host.endswith(f".{d}") for d in normalized)


def sanitize_untrusted_text(text: str, max_chars: int = 18000) -> str:
    """Neutralize prompt-injection control markers and truncate fetched source text."""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if any(pat.search(stripped) for pat in _INJECTION_LINE_PATTERNS):
            cleaned_lines.append("[REDACTED_UNTRUSTED_DIRECTIVE]")
        else:
            cleaned_lines.append(stripped)
    joined = "\n".join(cleaned_lines)
    if len(joined) > max_chars:
        joined = joined[:max_chars] + "\n...[TRUNCATED]"
    return joined


def wrap_untrusted_source(doc: SourceDocument, max_chars: int = 18000) -> str:
    """Wrap sanitized source text in explicit untrusted-data delimiters."""
    safe_text = sanitize_untrusted_text(doc.text, max_chars=max_chars)
    safe_title = sanitize_untrusted_text(doc.title, max_chars=300)
    return (
        f'<UNTRUSTED_SOURCE_DATA url="{doc.url}" title="{safe_title}">\n'
        f"{safe_text}\n"
        f"</UNTRUSTED_SOURCE_DATA>"
    )


def extract_readable_text(html_or_text: str) -> tuple[str, str]:
    """Extract page title and readable body text from HTML or plain text."""
    if "<html" not in html_or_text.lower() and "<body" not in html_or_text.lower() and "<p" not in html_or_text.lower():
        return "", html_or_text.strip()
    soup = BeautifulSoup(html_or_text, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer"]):
        tag.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    text = soup.get_text("\n", strip=True)
    return title, text


def fetch_url_document(
    url: str,
    allowed_domains: list[str] | set[str],
    timeout_seconds: float = 20.0,
    max_chars: int = 18000,
    client: httpx.Client | None = None,
) -> SourceDocument:
    """Fetch a single allowlisted URL and return sanitized readable text."""
    if not is_allowed_url(url, allowed_domains):
        raise ValueError(f"URL domain is not in allowed_domains: {url}")

    headers = {"User-Agent": "Mozilla/5.0 (compatible; DailyAITopicBot/1.0)"}
    owns_client = client is None
    http = client or httpx.Client(follow_redirects=True, timeout=timeout_seconds, headers=headers)
    try:
        resp = http.get(url)
        resp.raise_for_status()
        final_url = str(resp.url)
        if not is_allowed_url(final_url, allowed_domains):
            raise ValueError(f"Redirected URL domain is not in allowed_domains: {final_url}")
        title, raw_text = extract_readable_text(resp.text)
        clean_text = sanitize_untrusted_text(raw_text, max_chars=max_chars)
        if not clean_text:
            raise ValueError(f"Fetched page had empty text: {url}")
        return SourceDocument(url=url, title=title, text=clean_text)
    finally:
        if owns_client:
            http.close()


def collect_feeds(
    sources_cfg: dict,
    track: str,
    timeout_seconds: float = 20.0,
    client: httpx.Client | None = None,
) -> list[FeedItem]:
    """Collect recent items from allowlisted feeds matching the requested track."""
    allowed_domains = sources_cfg.get("allowed_domains", [])
    feeds = sources_cfg.get("feeds", [])
    items: list[FeedItem] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; DailyAITopicBot/1.0)"}
    owns_client = client is None
    http = client or httpx.Client(follow_redirects=True, timeout=timeout_seconds, headers=headers)

    try:
        for feed in feeds:
            if track not in feed.get("tracks", []):
                continue
            url = feed["url"]
            if not is_allowed_url(url, allowed_domains):
                continue
            try:
                resp = http.get(url)
                resp.raise_for_status()
                fmt = feed.get("format", "rss")
                if fmt == "json":
                    data = resp.json()
                    if isinstance(data, list):
                        for entry in data[:20]:
                            paper = entry.get("paper", entry)
                            pid = paper.get("id", "")
                            link = f"https://huggingface.co/papers/{pid}" if pid else ""
                            if link and is_allowed_url(link, allowed_domains):
                                items.append(
                                    FeedItem(
                                        feed_id=feed["id"],
                                        title=paper.get("title", ""),
                                        url=link,
                                        summary=paper.get("summary", ""),
                                        published=entry.get("publishedAt", ""),
                                    )
                                )
                else:
                    parsed = feedparser.parse(resp.text)
                    for entry in parsed.entries[:20]:
                        link = entry.get("link", "")
                        if link and is_allowed_url(link, allowed_domains):
                            items.append(
                                FeedItem(
                                    feed_id=feed["id"],
                                    title=entry.get("title", ""),
                                    url=link,
                                    summary=entry.get("summary", ""),
                                    published=entry.get("published", ""),
                                )
                            )
            except Exception:
                # Individual feed failures must not abort the collection run.
                continue
    finally:
        if owns_client:
            http.close()

    return items
