"""HTML content extraction shared by the static and rendered scrapers."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

STRIP_TAGS = ["script", "style", "noscript", "template", "svg", "iframe"]
BOILERPLATE_TAGS = ["nav", "footer", "header", "aside", "form"]
MAX_TEXT_CHARS = 20000
MAX_LINKS = 200


@dataclass
class ExtractedContent:
    title: str
    meta_description: str
    canonical_url: str | None
    headings: list[str] = field(default_factory=list)
    text: str = ""
    internal_links: list[dict] = field(default_factory=list)
    outbound_links: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def _clean_text(raw: str) -> str:
    lines = [line.strip() for line in raw.splitlines()]
    seen: set[str] = set()
    unique: list[str] = []
    for line in lines:
        if not line:
            continue
        collapsed = re.sub(r"\s+", " ", line)
        if len(collapsed) < 2:
            continue
        if collapsed in seen:
            continue
        seen.add(collapsed)
        unique.append(collapsed)
    return "\n".join(unique)[:MAX_TEXT_CHARS]


def extract_content(html: str, url: str) -> ExtractedContent:
    soup = BeautifulSoup(html, "html.parser")

    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()

    meta_description = ""
    meta_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    if meta_tag and meta_tag.get("content"):
        meta_description = meta_tag["content"].strip()

    canonical_url = None
    canonical = soup.find("link", attrs={"rel": lambda value: value and "canonical" in value})
    if canonical and canonical.get("href"):
        canonical_url = urljoin(url, canonical["href"])

    metadata: dict = {}
    for prop, key in (
        ("og:title", "og_title"),
        ("og:description", "og_description"),
        ("og:site_name", "og_site_name"),
        ("og:type", "og_type"),
    ):
        tag = soup.find("meta", attrs={"property": prop})
        if tag and tag.get("content"):
            metadata[key] = tag["content"].strip()

    jsonld: list = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        text = script.string or script.get_text() or ""
        try:
            jsonld.append(json.loads(text))
        except (json.JSONDecodeError, TypeError):
            continue
    if jsonld:
        metadata["json_ld"] = jsonld

    headings = [
        heading.get_text(" ", strip=True)
        for heading in soup.find_all(["h1", "h2", "h3"])
        if heading.get_text(strip=True)
    ][:50]

    internal_links, outbound_links = _collect_links(soup, url)

    for tag_name in STRIP_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()
    body = soup.body or soup
    for tag_name in BOILERPLATE_TAGS:
        for tag in body.find_all(tag_name):
            tag.decompose()
    text = _clean_text(body.get_text("\n"))

    return ExtractedContent(
        title=title,
        meta_description=meta_description,
        canonical_url=canonical_url,
        headings=headings,
        text=text,
        internal_links=internal_links,
        outbound_links=outbound_links,
        metadata=metadata,
    )


def _collect_links(soup: BeautifulSoup, base_url: str) -> tuple[list[dict], list[dict]]:
    base_host = (urlsplit(base_url).hostname or "").lower()
    internal: list[dict] = []
    outbound: list[dict] = []
    seen: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        absolute = urljoin(base_url, href)
        scheme = urlsplit(absolute).scheme.lower()
        if scheme not in ("http", "https"):
            continue
        if absolute in seen:
            continue
        seen.add(absolute)
        entry = {"url": absolute, "text": anchor.get_text(" ", strip=True)[:160]}
        host = (urlsplit(absolute).hostname or "").lower()
        if host == base_host:
            internal.append(entry)
        else:
            outbound.append(entry)
        if len(internal) >= MAX_LINKS and len(outbound) >= MAX_LINKS:
            break
    return internal[:MAX_LINKS], outbound[:MAX_LINKS]
