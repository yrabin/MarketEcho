"""Sources, AI and search settings. API keys are never stored here."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from .portfolio import ConfigError, is_number, need

SOURCE_TYPES = ("rss", "page")
LOCAL = {"localhost", "127.0.0.1", "host.docker.internal"}
AI_DEFAULTS = {"enabled": False, "url": "", "model": "", "input_price_per_million": 0.0,
               "output_price_per_million": 0.0, "monthly_limit": 0.0}
SEARCH_DEFAULTS = {"enabled": False, "url": "", "max_per_name": 2, "price_per_search": 0.0,
                   "allow": [], "block": []}


@dataclass
class Source:
    name: str
    url: str
    type: str = "rss"
    holdings: list = field(default_factory=lambda: ["*"])
    enabled: bool = True
    link_contains: str = ""


@dataclass
class Settings:
    sources: list
    ai: dict
    search: dict


def web_url(value) -> bool:
    if not isinstance(value, str):
        return False
    parts = urlsplit(value)
    return parts.scheme in ("http", "https") and bool(parts.hostname)


def service_url(value) -> bool:
    """https, or plain http to this computer only: a key is sent to this address."""
    return web_url(value) and (urlsplit(value).scheme == "https" or urlsplit(value).hostname in LOCAL)


def section(raw: dict, name: str, defaults: dict) -> dict:
    given = raw.get(name, {})
    need(isinstance(given, dict), name, "must be a section")
    unknown = set(given) - set(defaults)
    need(not unknown, f"{name}.{min(unknown, default='')}", "is not a known setting")
    out = defaults | given
    for key, default in defaults.items():
        value = out[key]
        if isinstance(default, bool):
            need(isinstance(value, bool), f"{name}.{key}", "must be true or false")
        elif isinstance(default, (int, float)):
            need(is_number(value) and value >= 0, f"{name}.{key}", "must be a number, 0 or more")
        elif isinstance(default, list):
            need(isinstance(value, list) and all(isinstance(v, str) for v in value),
                 f"{name}.{key}", "must be a list of site names")
        else:
            need(isinstance(value, str), f"{name}.{key}", "must be text")
    return out


def parse(raw: dict) -> Settings:
    unknown = set(raw) - {"source", "ai", "search"}
    need(not unknown, min(unknown, default=""), "is not a known section")
    sources = []
    for number, item in enumerate(raw.get("source", []), 1):
        where = f"source {number}"
        need(isinstance(item, dict), where, "must be a [[source]] block")
        extra = set(item) - set(Source.__dataclass_fields__)
        need(not extra, f"{where}.{min(extra, default='')}", "is not a known field")
        need(isinstance(item.get("name"), str) and item["name"].strip(), f"{where}.name", "is missing")
        where = f"source {item['name']}"
        need(web_url(item.get("url")), f"{where}.url", "must start with http:// or https://")
        need(item.get("type", "rss") in SOURCE_TYPES, f"{where}.type", f"must be one of {SOURCE_TYPES}")
        holdings = item.get("holdings", ["*"])
        need(isinstance(holdings, list) and holdings and all(isinstance(h, str) for h in holdings),
             f"{where}.holdings", 'must be a list such as ["D05.SI"] or ["*"]')
        need(isinstance(item.get("enabled", True), bool), f"{where}.enabled", "must be true or false")
        sources.append(Source(**item))
    names = [s.name for s in sources]
    need(len(names) == len(set(names)), "source", "two sources have the same name")
    ai = section(raw, "ai", AI_DEFAULTS)
    search = section(raw, "search", SEARCH_DEFAULTS)
    if ai["enabled"]:
        need(service_url(ai["url"]), "ai.url", "must be an https:// address")
        need(ai["model"].strip(), "ai.model", "is missing")
        for key in ("input_price_per_million", "output_price_per_million"):
            need(ai[key] > 0, f"ai.{key}", "must be above 0, or the monthly limit cannot work")
    if search["enabled"]:
        need(service_url(search["url"]), "search.url", "must be an https:// address")
        need(search["price_per_search"] > 0, "search.price_per_search",
             "must be above 0, or the monthly limit cannot work")
    return Settings(sources, ai, search)


DEMO = {
    "source": [
        {"name": "Demo announcements", "url": "https://demo.invalid/announcements",
         "holdings": ["SYN02"]},
        {"name": "Demo market news", "url": "https://demo.invalid/news", "holdings": ["*"]},
    ],
    "ai": {"enabled": True, "url": "https://demo.invalid/v1", "model": "demo-model",
           "input_price_per_million": 1.0, "output_price_per_million": 2.0, "monthly_limit": 5.0},
}


def path_for(mode: str) -> Path:
    """Demo settings live with demo data, so trying the demo never changes your files."""
    if mode == "demo":
        return Path(os.environ.get("MARKETECHO_DATA_DIR", "var")) / "demo" / "settings.toml"
    return Path(os.environ.get("MARKETECHO_SETTINGS", "config/settings.toml"))


def load(mode: str) -> Settings:
    path = path_for(mode)
    if not path.exists():
        return parse(DEMO if mode == "demo" else {})
    try:
        return parse(tomllib.loads(path.read_text()))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path} is not valid TOML: {exc}") from exc
