"""Bounded metadata collection from configured public CENTRAL-QA sources."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
import http.client
import json
import os
from pathlib import Path
import re
import ssl
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener
import xml.etree.ElementTree as ET


MAX_SOURCE_COUNT = 20
MAX_ITEMS = 6
MAX_RECENT_LEADS = 256
MAX_BYTES = 4 * 1024 * 1024
TIMEOUT = 8
MODES = {"six-hour", "research"}
AAPF_VERSION_URL = "https://raw.githubusercontent.com/UHByeon/AAPF/refs/heads/main/VERSION"
AAPF_SOURCE_URL = "https://github.com/UHByeon/AAPF/blob/main/VERSION"
OFFICIAL = {
    "version": {AAPF_VERSION_URL},
    "rss": {"https://claude.com/changelog/rss.xml"},
    "arxiv": {"https://rss.arxiv.org/rss/cs.AI", "https://rss.arxiv.org/rss/cs.SE"},
    "docs": {
        "https://learn.chatgpt.com/docs/build-skills.md",
        "https://developers.openai.com/api/docs/changelog.md",
        "https://agentskills.io/specification.md",
        "https://modelcontextprotocol.io/specification/2026-07-28.md",
        "https://code.claude.com/docs/en/hooks.md",
        "https://orca.dev/docs/cli/orchestration",
        "https://orca.dev/docs/cli/automations",
    },
}
GITHUB_API = re.compile(
    r"https://api\.github\.com/repos/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/releases\?per_page=[1-6]"
)
ARXIV_RELEVANT = re.compile(
    r"coding agents?|code agents?|software engineering|agentic|multi[- ]agent|"
    r"tool[- ]use|context engineering|agent orchestration|LLM agents?", re.IGNORECASE
)
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SENSITIVE_TEXT = re.compile(
    r"(?i)[\w.+-]+@[\w.-]+\.\w+|gh[pousr]_[A-Za-z0-9]+|github_pat_[\w_]+|"
    r"sk-[\w-]{12,}|AKIA[A-Z0-9]{16}|bearer\s+\S+"
)
ACCEPT = {
    "github": "application/vnd.github+json",
    "rss": "application/rss+xml, application/xml",
    "arxiv": "application/rss+xml, application/xml",
    "docs": "text/markdown, text/html",
    "version": "text/plain",
}


class SourceError(ValueError):
    """A bounded diagnostic that can be included in an observation report."""


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class DocumentText(HTMLParser):
    """Hash readable official documentation without nav, scripts, or page chrome."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_article = False
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.in_article = True
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag == "article":
            self.in_article = False
        if self.hidden and tag in {"script", "style", "noscript"}:
            self.hidden -= 1

    def handle_data(self, data):
        if self.in_article and not self.hidden:
            self.parts.append(data)


def iso_time(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def source_time(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (ValueError, TypeError, OverflowError):
            return None
    return iso_time(parsed) if parsed.tzinfo else None


def check_source(source):
    if not isinstance(source, dict):
        raise SourceError("invalid_source")
    name = source.get("id")
    kind = source.get("kind")
    url = source.get("url")
    modes = source.get("modes")
    if (not isinstance(name, str) or len(name) > 48 or not ID.fullmatch(name)
            or not isinstance(url, str) or len(url) > 256 or not isinstance(kind, str)
            or not isinstance(modes, list) or not modes
            or any(not isinstance(mode, str) or mode not in MODES for mode in modes)):
        raise SourceError("invalid_source")
    if kind == "github":
        match = GITHUB_API.fullmatch(url)
        if not match or any(part in {".", ".."} for part in match[1].split("/")):
            raise SourceError("unapproved_source_url")
    elif url not in OFFICIAL.get(kind, set()):
        raise SourceError("unapproved_source_url")
    if kind == "docs" and not isinstance(source.get("title"), str):
        raise SourceError("invalid_source")
    return source


def safe_header(value):
    if isinstance(value, str) and 0 < len(value) <= 256 and value.isascii() and value.isprintable():
        return value
    return None


def trust_context():
    context = ssl.create_default_context()
    # Python.org installations can start with no CA bundle on this host.
    system_bundle = Path("/etc/ssl/cert.pem")
    if not context.get_ca_certs() and system_bundle.is_file():
        context.load_verify_locations(cafile=str(system_bundle))
    return context


def fetch(source, previous):
    kind = source["kind"]
    headers = {
        "Accept": ACCEPT[kind],
        "Accept-Encoding": "identity",
        "User-Agent": "AAPF-CENTRAL-QA/1.0",
    }
    if kind == "github":
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    for key, name in (("etag", "If-None-Match"), ("last_modified", "If-Modified-Since")):
        if value := safe_header(previous.get(key)):
            headers[name] = value
    request = Request(source["url"], headers=headers, method="GET")
    timeout_at = time.monotonic() + TIMEOUT
    opener = build_opener(ProxyHandler({}), NoRedirects(), HTTPSHandler(context=trust_context()))
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise SourceError("unsupported_encoding")
            content_length = response.headers.get("Content-Length", "")
            if content_length.isdecimal() and int(content_length) > MAX_BYTES:
                raise SourceError("response_too_large")
            body = bytearray()
            while chunk := response.read1(64 * 1024):
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    raise SourceError("response_too_large")
                if time.monotonic() > timeout_at:
                    raise SourceError("timeout")
            return bytes(body), {
                "etag": safe_header(response.headers.get("ETag")),
                "last_modified": safe_header(response.headers.get("Last-Modified")),
            }, response.headers.get_content_type()
    except HTTPError as error:
        with error:
            if error.code == 304:
                return None, {}, None
            if error.code == 429 or error.headers.get("X-RateLimit-Remaining") == "0":
                raise SourceError("rate_limited") from None
            if 300 <= error.code < 400:
                raise SourceError("redirect_blocked") from None
            raise SourceError(f"http_{error.code}") from None
    except (URLError, OSError, http.client.HTTPException) as error:
        reason = getattr(error, "reason", error)
        if isinstance(reason, ssl.SSLError):
            category = "tls_error"
        elif isinstance(reason, TimeoutError):
            category = "timeout"
        else:
            category = "connection_error"
        raise SourceError(category) from None


def clean_title(value):
    if not isinstance(value, str):
        return ""
    value = "".join(char for char in value if char.isprintable() or char.isspace())
    return SENSITIVE_TEXT.sub("[redacted]", " ".join(value.split()))[:200]


def original_url(value, kind, source):
    if not isinstance(value, str) or len(value) > 1024 or re.search(r"[\s\x00-\x1f\x7f]", value):
        return None
    parsed = urlsplit(value)
    host = parsed.netloc.lower()
    if parsed.scheme not in {"http", "https"}:
        return None
    if kind == "github":
        repo = GITHUB_API.fullmatch(source["url"])[1].lower()
        valid = host == "github.com" and parsed.path.lower().startswith(f"/{repo}/releases/tag/")
    elif kind == "version":
        valid = value == AAPF_SOURCE_URL
    elif kind == "arxiv":
        valid = host in {"arxiv.org", "www.arxiv.org"} and parsed.path.startswith("/abs/")
    elif kind == "rss":
        valid = host in {"claude.com", "www.anthropic.com", "anthropic.com"}
    else:
        valid = host == urlsplit(source["url"]).netloc
    if not valid:
        return None
    return urlunsplit(("https", host, parsed.path, "", parsed.fragment if kind == "rss" else ""))


def feed_entries(body, kind):
    if b"\0" in body or re.search(br"<!\s*(?:DOCTYPE|ENTITY)", body, re.IGNORECASE):
        raise SourceError("unsupported_xml")
    root = ET.fromstring(body)
    if root.tag != "rss":
        raise SourceError("unexpected_feed")
    for item in root.findall("./channel/item"):
        title = item.findtext("title")
        if kind == "arxiv" and not ARXIV_RELEVANT.search(title or ""):
            continue
        link = item.findtext("link") or item.findtext("guid")
        yield title, link, item.findtext("pubDate"), None, item.findtext("description") or ""


def github_entries(body):
    entries = json.loads(body)
    if not isinstance(entries, list):
        raise SourceError("unexpected_releases")
    for item in entries:
        if not isinstance(item, dict) or item.get("draft") or not item.get("published_at"):
            continue
        yield (item.get("name") or item.get("tag_name"), item.get("html_url"), item["published_at"],
               item.get("updated_at"), item.get("body") or "")


def docs_entry(source, body, content_type, validators):
    raw = body.decode("utf-8")
    if content_type == "text/html":
        page = DocumentText()
        page.feed(raw)
        document = " ".join(page.parts)
    elif content_type in {"text/markdown", "text/plain"}:
        document = raw
    else:
        raise SourceError("unexpected_document")
    if not document.strip():
        raise SourceError("empty_document")
    url = source["url"]
    if url.endswith(".md"):
        url = url[:-3]
    yield source["title"], url, None, validators.get("last_modified"), document


def version_entry(body, content_type, validators):
    if content_type != "text/plain" or len(body) > 80:
        raise SourceError("invalid_aapf_version")
    version = body.decode("ascii").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?", version):
        raise SourceError("invalid_aapf_version")
    yield f"AAPF main VERSION {version}", AAPF_SOURCE_URL, None, validators.get("last_modified"), version


def observe_entries(source, body, content_type, validators, collected_at):
    kind = source["kind"]
    if kind == "docs":
        entries = docs_entry(source, body, content_type, validators)
    elif kind == "github":
        entries = github_entries(body)
    elif kind == "version":
        entries = version_entry(body, content_type, validators)
    else:
        entries = feed_entries(body, kind)
    items = {}
    for title, url, published, updated, text in entries:
        title = clean_title(title)
        url = original_url(url, kind, source)
        if not title or not url or not isinstance(text, str):
            continue
        if kind == "arxiv":
            record_url = re.sub(r"v[0-9]+$", "", url)
        else:
            record_url = url
        published_at = source_time(published)
        source_updated_at = source_time(updated)
        content = hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()
        # Header timestamps are useful metadata but do not make an otherwise identical document new.
        revision = hashlib.sha256(json.dumps([url, title, content, published_at]).encode()).hexdigest()
        items.setdefault(record_url, {
            "source_id": source["id"],
            "source_kind": kind,
            "url": url,
            "title": title,
            "published_at": published_at,
            "source_updated_at": source_updated_at,
            "collected_at": collected_at,
            "revision": revision,
            "reviewed_at": None,
            "review_status": "unreviewed",
            "analysis": {
                "applicability": None,
                "impact": None,
                "test_hypothesis": None,
                "risks": None,
                "limitations": None,
                "recommendation": None,
            },
        })
        if len(items) >= MAX_ITEMS:
            break
    return items


def collect_source(source, previous, collected_at):
    endpoint = hashlib.sha256(source["url"].encode()).hexdigest()
    if previous.get("endpoint") != endpoint:
        previous = {}
    observation = {
        "id": source["id"], "kind": source["kind"], "url": source["url"],
        "status": "error", "new_items": 0,
    }
    try:
        body, validators, content_type = fetch(source, previous)
        if body is None:
            return {**observation, "status": "not_modified"}, [], None
        items = observe_entries(source, body, content_type, validators, collected_at)
    except SourceError as error:
        return {**observation, "error": str(error)}, [], None
    except (UnicodeError, ET.ParseError, RecursionError, ValueError):
        return {**observation, "error": "invalid_response"}, [], None

    history = dict(previous.get("history", {}))
    changed = []
    for url, item in items.items():
        old = history.pop(url, {})
        first_seen = old.get("first_seen_at", collected_at)
        revisions = old.get("revisions", [])
        new_revision = item["revision"] not in revisions
        history[url] = {
            "first_seen_at": first_seen,
            "revisions": (revisions + [item["revision"]])[-8:] if new_revision else revisions,
        }
        if new_revision:
            changed.append({**item, "first_seen_at": first_seen})
    updated_cache = {"endpoint": endpoint, **validators, "history": dict(list(history.items())[-64:])}
    return {
        **observation,
        "status": "changed" if changed else "unchanged",
        "new_items": len(changed),
        "scanned_items": len(items),
    }, changed, updated_cache


def load_cache(path):
    if path.is_symlink():
        raise SourceError("unsafe_source_cache")
    if not path.exists():
        return {}, []
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise SourceError("source_cache_too_large")
    payload = json.loads(raw)
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise SourceError("unknown_source_cache_format")
    result = payload.get("sources")
    if not isinstance(result, dict) or any(not isinstance(item, dict) for item in result.values()):
        raise SourceError("invalid_source_cache")
    leads = payload.get("leads", [])
    if not isinstance(leads, list) or any(
        not isinstance(item, dict)
        or any(not isinstance(item.get(key), str) for key in ("url", "revision", "collected_at"))
        for item in leads
    ):
        raise SourceError("invalid_source_leads")
    return result, leads


def recent_leads(state, since):
    """Recover recent observations even if an enclosing run did not save its report."""
    if since.tzinfo is None or since.utcoffset() is None:
        raise ValueError("expected an aware cutoff")
    state = Path(state)
    if state.is_symlink():
        raise SourceError("unsafe_source_state")
    _, leads = load_cache(state / "sources.json")
    cutoff = iso_time(since)
    return [item for item in leads if item["collected_at"] >= cutoff]


def save_cache(path, sources, leads):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    payload = {"schema_version": 1, "sources": sources, "leads": leads}
    data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    while len(data) > MAX_BYTES:
        if sources:
            sources.pop(next(iter(sources)))
        else:
            payload["leads"] = payload["leads"][1:]
        data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    with NamedTemporaryFile(prefix=".sources-", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def collect(config, state, mode, now):
    """Return new public leads and per-source results; persist conditional validators.

    The caller owns the scheduled run lock. The private state contains only safe
    public identifiers, revision digests, observation times and HTTP validators.
    """
    if mode not in MODES or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("collection mode or clock is invalid")
    configured = config.get("sources", [])
    if not isinstance(configured, list) or len(configured) > MAX_SOURCE_COUNT:
        raise SourceError("invalid_source_list")
    validated = [check_source(source) for source in configured]
    if len({source["id"] for source in validated}) != len(validated):
        raise SourceError("duplicate_source_id")
    active = [source for source in validated if mode in source["modes"]]
    result = {"mode": mode, "collected_at": iso_time(now), "items": [], "sources": []}
    if not active:
        return result
    state = Path(state)
    if state.is_symlink():
        raise SourceError("unsafe_source_state")
    path = state / "sources.json"
    cached, recovered = load_cache(path)

    def read_source(source):
        return collect_source(source, cached.get(source["id"], {}), result["collected_at"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        observations = list(pool.map(read_source, active))
    seen = set()
    for source, (observation, changed, update) in zip(active, observations):
        result["sources"].append(observation)
        for item in changed:
            key = (item["url"], item["revision"])
            if key not in seen:
                seen.add(key)
                result["items"].append(item)
        if update is not None:
            cached.pop(source["id"], None)
            cached[source["id"]] = update
    if any(update is not None for _, _, update in observations):
        # Keep obsolete configured source histories available for temporary policy changes.
        bounded_cache = dict(list(cached.items())[-24:])
        leads = {(item["url"], item["revision"]): item for item in recovered}
        for item in result["items"]:
            leads[(item["url"], item["revision"])] = item
        save_cache(path, bounded_cache, list(leads.values())[-MAX_RECENT_LEADS:])
    return result
