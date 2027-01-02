"""Items from user-listed sources: parse, match to holdings, keep, and label."""
from __future__ import annotations

import html
import json
import re
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlsplit
from xml.etree import ElementTree

from .fetch import FetchError

KEYWORDS = re.compile(
    r"\b(rights issue|trading halt|halted|halts?|suspension|suspended|suspends?|"
    r"(dividend|distribution|dpu) (cut|reduction|suspension)|"
    r"(cuts?|reduces?|lowers?|slashes?|scraps?) (its |the )?(dividend|distribution|dpu))\b", re.I)
SHOW_DAYS = 14
EVIDENCE_DAYS = 30
ARTICLES_PER_SOURCE = 5
HEADLINE_ONLY = 200


def clean(text: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", text or "")).split())


def iso_date(text: str | None) -> str | None:
    if not text:
        return None
    text = text.strip()
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        pass
    try:
        return parsedate_to_datetime(text).date().isoformat()
    except (TypeError, ValueError):
        return None


def parse_feed(text: str, base: str) -> list:
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise FetchError("feed uses features that are not allowed")
    try:
        root = ElementTree.fromstring(text.lstrip())
    except ElementTree.ParseError as exc:
        raise FetchError("not a readable RSS or Atom feed") from exc
    items = []
    for node in root.iter():
        if node.tag.split("}")[-1] not in ("item", "entry"):
            continue
        values, link = {}, ""
        for child in node:
            tag = child.tag.split("}")[-1]
            if tag == "link":
                link = link or child.get("href") or (child.text or "")
            else:
                values.setdefault(tag, " ".join(child.itertext()))
        url = urljoin(base, link.strip())
        if link and url.startswith(("http://", "https://")) and clean(values.get("title", "")):
            items.append({
                "url": urldefrag(url)[0], "title": clean(values["title"]),
                "text": clean(values.get("description") or values.get("summary") or values.get("content", "")),
                "published": iso_date(values.get("pubDate") or values.get("published") or values.get("updated"))})
    return items


class Page(HTMLParser):
    SKIP = {"script", "style", "nav", "header", "footer", "noscript", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.words, self.href, self.label, self.skip = [], [], None, [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag == "a":
            self.href, self.label = dict(attrs).get("href"), []

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag == "a" and self.href:
            self.links.append((self.href, " ".join(" ".join(self.label).split())))
            self.href = None

    def handle_data(self, data):
        if self.href is not None:
            self.label.append(data)
        if not self.skip and data.strip():
            self.words.append(data.strip())


def parse_page(text: str, base: str, link_contains: str = "") -> list:
    page = Page()
    page.feed(text)
    items, seen = [], set()
    for href, label in page.links:
        url = urldefrag(urljoin(base, href))[0]
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or url in seen or url == base or len(label) < 20:
            continue
        if link_contains and link_contains not in url:
            continue
        seen.add(url)
        items.append({"url": url, "title": label, "text": "", "published": None})
    return items


def article_text(text: str) -> str:
    page = Page()
    page.feed(text)
    return " ".join(" ".join(page.words).split())[:4000]


def read_source(fetcher, source) -> list:
    """Items from one source. Raises FetchError when nothing usable was read."""
    text = fetcher.get(source.url)
    items = (parse_feed(text, source.url) if source.type == "rss"
             else parse_page(text, source.url, source.link_contains))
    if not items:
        raise FetchError("no items found on the page")
    return items[:30]


def mentions(item: dict, holding) -> bool:
    haystack = f"{item['title']} {item['text']}"
    terms = [holding.name, holding.symbol, holding.symbol.split(".")[0]]
    return any(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", haystack, re.I) for t in terms if len(t) > 2)


def collect(db, fetcher, settings, book, today: date, at: str) -> None:
    """Read every enabled source and keep items per holding."""
    symbols = {h.symbol for h in book.holdings}
    for source in settings.sources:
        if not source.enabled:
            continue
        wanted = [h for h in book.holdings if "*" in source.holdings or h.symbol in source.holdings]
        if not wanted:
            continue
        try:
            items, problem = read_source(fetcher, source), ""
        except Exception as exc:  # a source must never stop the page
            items, problem = [], str(exc)[:200] or type(exc).__name__
        with db:
            db.execute("INSERT INTO reads (at, source, problem, found) VALUES (?,?,?,?)",
                       (at, source.name, problem, len(items)))
        direct = len(source.holdings) == 1 and source.holdings[0] in symbols
        fetched = 0
        for item in items:
            matched = [h for h in wanted if direct or mentions(item, h)]
            known = db.execute("SELECT 1 FROM items WHERE url = ?", (item["url"],)).fetchone()
            if matched and not known and len(item["text"]) < HEADLINE_ONLY and fetched < ARTICLES_PER_SOURCE:
                fetched += 1
                try:
                    body = article_text(fetcher.get(item["url"]))
                    if len(body) > len(item["text"]):
                        item["text"] = body
                except Exception:
                    pass  # stays headline only
            for holding in matched:
                with db:
                    db.execute(
                        "INSERT OR IGNORE INTO items (symbol, url, title, body, published, first_seen,"
                        " source) VALUES (?,?,?,?,?,?,?)",
                        (holding.symbol, item["url"], item["title"], item["text"][:4000],
                         item["published"], today.isoformat(), source.name))


def items_for(db, symbol: str, today: date, days: int) -> list:
    since = (today - timedelta(days=days)).isoformat()
    rows = db.execute(
        "SELECT id, url, title, body, published, first_seen, source FROM items WHERE symbol = ? "
        "AND COALESCE(published, first_seen) >= ? ORDER BY COALESCE(published, first_seen) DESC, id",
        (symbol, since)).fetchall()
    keys = ("id", "url", "title", "text", "published", "first_seen", "source")
    out = []
    for row in rows:
        item = dict(zip(keys, row))
        item["read_now"] = bool(KEYWORDS.search(f"{item['title']} {item['text']}"))
        item["headline_only"] = len(item["text"]) < HEADLINE_ONLY
        out.append(item)
    return sorted(out, key=lambda i: not i["read_now"])


def status(db, settings, symbol: str) -> dict:
    """What was checked for a name, and what could not be."""
    names = [s.name for s in settings.sources
             if s.enabled and ("*" in s.holdings or symbol in s.holdings)]
    failed = []
    for name in names:
        row = db.execute("SELECT problem FROM reads WHERE source = ? ORDER BY id DESC LIMIT 1",
                         (name,)).fetchone()
        if not row or row[0]:
            failed.append(f"{name}: {row[0] if row else 'not read yet'}")
    return {"sources": names, "failed": failed}
