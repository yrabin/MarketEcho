"""The user's own names, reasons, triggers and dates."""
from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

MAX_NAMES = 20
SOURCES = ("calendar", "dividends", "company")
KINDS = ("etf", "stock", "reit")
DATE_TYPES = ("results", "ex-dividend", "rights", "other")
TOP_KEYS = {"index", "cash", "holding", "triggers", "sources"}
HOLDING_KEYS = {"symbol", "name", "reason", "kind", "amount_sgd", "currency", "dates",
                "announcements", "gearing", "interest_cover"}
TRIGGER = re.compile(
    r'^\s*(\S+)\s+(price|drawdown)\s+(above|below)\s+([0-9]+(?:\.[0-9]+)?)(?:\s+"([^"]*)")?\s*$')


class ConfigError(ValueError):
    pass


@dataclass
class Trigger:
    symbol: str
    kind: str
    side: str
    level: float
    note: str = ""

    @property
    def text(self) -> str:
        return f"{self.symbol} {self.kind} {self.side} {self.level:g}"

    def met(self, price: float, drawdown_pct: float) -> bool:
        value = price if self.kind == "price" else drawdown_pct
        return value > self.level if self.side == "above" else value < self.level


@dataclass
class Holding:
    symbol: str
    name: str
    reason: str = ""
    kind: str = "etf"  # etf, stock or reit
    amount_sgd: float | None = None
    currency: str | None = None
    dates: list = field(default_factory=list)
    announcements: str = ""
    gearing: dict | None = None
    interest_cover: dict | None = None


@dataclass
class Portfolio:
    holdings: list
    triggers: list
    index: str
    cash_rate: float
    cash_source: str
    cash_date: date
    sources: dict = field(default_factory=lambda: dict.fromkeys(SOURCES, True))


def parse_trigger(text: str) -> Trigger:
    match = TRIGGER.match(text)
    if not match:
        raise ConfigError(f'bad trigger {text!r}; use: SYMBOL price|drawdown above|below NUMBER "note"')
    symbol, kind, side, level, note = match.groups()
    return Trigger(symbol, kind, side, float(level), note or "")


def need(condition, where: str, problem: str):
    if not condition:
        raise ConfigError(f"{where}: {problem}")


def is_date(value) -> bool:
    return type(value) is date


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_link(value) -> bool:
    return isinstance(value, str) and value.startswith(("http://", "https://"))


def parse_holding(raw, number: int) -> Holding:
    where = f"holding {number}"
    need(isinstance(raw, dict), where, "must be a [[holding]] block")
    need(isinstance(raw.get("symbol"), str) and raw["symbol"].strip(), f"{where}.symbol", "is missing")
    where = f"holding {raw['symbol']}"
    unknown = set(raw) - HOLDING_KEYS
    need(not unknown, f"{where}.{min(unknown, default='')}", "is not a known field (check spelling)")
    need(raw.get("kind", "etf") in KINDS, f"{where}.kind", f"must be one of {KINDS}")
    amount = raw.get("amount_sgd")
    need(amount is None or (is_number(amount) and amount > 0), f"{where}.amount_sgd",
         "must be a number above zero")
    link = raw.get("announcements", "")
    need(link == "" or is_link(link), f"{where}.announcements", "must start with http:// or https://")
    dates = []
    for entry in raw.get("dates", []):
        need(isinstance(entry, dict) and is_date(entry.get("date")), f"{where}.dates.date",
             "must be YYYY-MM-DD without quotes")
        label = entry.get("label")
        need(isinstance(label, str), f"{where}.dates.label", "is missing")
        kind = entry.get("type") or next((k for k in DATE_TYPES if label.lower().startswith(k)), "other")
        need(kind in DATE_TYPES, f"{where}.dates.type", f"must be one of {DATE_TYPES}")
        dates.append({"date": entry["date"], "label": label, "type": kind})
    for name in ("gearing", "interest_cover"):
        value = raw.get(name)
        if value is not None:
            need(raw.get("kind") == "reit", f"{where}.{name}", "is for REITs only")
            need(isinstance(value, dict) and is_number(value.get("value")) and is_date(value.get("date")),
                 f"{where}.{name}", "must look like { value = 38.5, date = 2026-09-30 }")
    return Holding(**{"name": raw["symbol"], **raw, "dates": dates})


def parse(raw: dict) -> Portfolio:
    unknown = set(raw) - TOP_KEYS
    need(not unknown, min(unknown, default=""), "is not a known section (check spelling)")
    need(isinstance(raw.get("holding"), list), "holding", "add at least one [[holding]] block")
    holdings = [parse_holding(h, i) for i, h in enumerate(raw["holding"], 1)]
    symbols = [h.symbol for h in holdings]
    need(0 < len(symbols) <= MAX_NAMES, "holding", f"list 1 to {MAX_NAMES} names")
    twice = sorted({s for s in symbols if symbols.count(s) > 1})
    need(not twice, "holding", f"{twice} listed twice")
    need(isinstance(raw.get("index"), str), "index", "is missing")
    cash = raw.get("cash")
    need(isinstance(cash, dict), "cash", "section is missing")
    need(is_number(cash.get("rate_percent")), "cash.rate_percent", "must be a number")
    need(isinstance(cash.get("source"), str), "cash.source", "is missing")
    need(is_date(cash.get("date")), "cash.date", "must be YYYY-MM-DD without quotes")
    switches = raw.get("sources", {})
    for key, value in switches.items():
        need(key in SOURCES, f"sources.{key}", f"is not a source; choose from {SOURCES}")
        need(isinstance(value, bool), f"sources.{key}", "must be true or false")
    need(isinstance(raw.get("triggers", []), list), "triggers", "must be a list in [ ]")
    triggers = [parse_trigger(t) for t in raw.get("triggers", [])]
    extra = sorted({t.symbol for t in triggers} - set(symbols))
    need(not extra, "triggers", f"for names not listed: {extra}")
    return Portfolio(holdings, triggers, raw["index"], cash["rate_percent"] / 100,
                     cash["source"], cash["date"], dict.fromkeys(SOURCES, True) | switches)


DEMO = {
    "index": "SYN00",
    "cash": {"rate_percent": 2.0, "source": "made-up demo figure", "date": date(2025, 12, 1)},
    "holding": [
        {"symbol": "SYN01", "name": "Demo fund A", "reason": "Demo: broad growth",
         "amount_sgd": 8000, "currency": "USD"},
        {"symbol": "SYN02", "name": "Demo REIT B", "reason": "Demo: income", "kind": "reit",
         "amount_sgd": 4000, "currency": "USD",
         "dates": [{"date": date(2026, 1, 9), "label": "results (made up)"}]},
        {"symbol": "SYN03", "name": "Demo stock C", "reason": "Demo: turnaround",
         "kind": "stock", "currency": "USD"},
    ],
    "triggers": ['SYN01 price above 1 "demo trigger"', 'SYN02 drawdown above 25 "review income case"'],
}


def path_for(mode: str) -> Path:
    """Demo edits go with demo data, so trying the demo never changes your file."""
    if mode == "demo":
        return Path(os.environ.get("MARKETECHO_DATA_DIR", "var")) / "demo" / "portfolio.toml"
    return Path(os.environ.get("MARKETECHO_CONFIG", "config/portfolio.toml"))


def load(mode: str) -> Portfolio:
    path = path_for(mode)
    if mode == "demo" and not path.exists():
        return parse(DEMO)
    if not path.exists():
        raise ConfigError(f"{path} not found; copy config/portfolio.example.toml and edit it")
    try:
        raw = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path} is not valid TOML: {exc}") from exc
    return parse(raw)
