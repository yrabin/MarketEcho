"""Made-up sources and AI replies for demo mode. No network and no key."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

from .advise import Service
from .fetch import FetchError


def feed(entries) -> str:
    today = date.today()
    items = "".join(
        f"<item><title>{t}</title><link>{link}</link><description>{d}</description>"
        f"<pubDate>{today - timedelta(days=age)}</pubDate></item>" for t, link, d, age in entries)
    return f"<rss version='2.0'><channel>{items}</channel></rss>"


def pad(text: str) -> str:
    return text + " This is made-up text for the demo and describes no real company or market." * 2


class DemoFetcher:
    def get(self, url: str) -> str:
        if url.endswith("/announcements"):
            return feed([("Demo REIT B announces a rights issue", "https://demo.invalid/a1",
                          pad("Demo REIT B will raise cash through a rights issue to repay debt."), 2)])
        if url.endswith("/news"):
            return feed([("SYN01 holdings report steady demand", "https://news.demo.invalid/n1",
                          pad("SYN01 reported steady demand across its holdings this quarter."), 3),
                         ("Demo stock C wins a large contract", "https://news.demo.invalid/n2",
                          pad("Demo stock C said it won a large multi-year contract this week."), 5)])
        raise FetchError("demo mode only reads the made-up pages")


class DemoService(Service):
    def __init__(self, settings):
        super().__init__(settings)
        self.ai_key = self.search_key = "demo"

    def chat(self, prompt: str) -> tuple:
        match = re.search(r"<evidence id=1 [^>]*>\n[^\n]*\n([^\n]*?\.)", prompt)
        quote = match.group(1) if match else ""
        call = "reduce" if "rights issue" in prompt else "hold"
        return json.dumps({"recommendation": call, "next_step": "Read the item (made-up demo reply).",
                           "reasons": [{"text": "Made-up demo reason.", "evidence": 1,
                                        "quote": quote, "supports": call}]}), {}

    def search(self, query: str) -> list:
        return []
