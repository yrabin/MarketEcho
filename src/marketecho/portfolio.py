"""The user's own names, reasons, triggers and dates."""
from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

MAX_NAMES = 20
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


@dataclass
class Portfolio:
    holdings: list
    triggers: list
    index: str
    cash_rate: float
    cash_source: str
    cash_date: date


def parse_trigger(text: str) -> Trigger:
    match = TRIGGER.match(text)
    if not match:
        raise ConfigError(f'bad trigger {text!r}; use: SYMBOL price|drawdown above|below NUMBER "note"')
    symbol, kind, side, level, note = match.groups()
    return Trigger(symbol, kind, side, float(level), note or "")


def parse(raw: dict) -> Portfolio:
    try:
        holdings = [Holding(**{"name": h["symbol"], **h}) for h in raw["holding"]]
        cash = raw["cash"]
        portfolio = Portfolio(
            holdings, [parse_trigger(t) for t in raw.get("triggers", [])], raw["index"],
            float(cash["rate_percent"]) / 100, cash["source"], cash["date"])
    except (KeyError, TypeError) as exc:
        raise ConfigError(f"config is missing or has a wrong field: {exc}") from exc
    symbols = [h.symbol for h in holdings]
    if not 0 < len(symbols) <= MAX_NAMES:
        raise ConfigError(f"list 1 to {MAX_NAMES} holdings")
    if len(set(symbols)) != len(symbols):
        raise ConfigError("a symbol is listed twice")
    unknown = {t.symbol for t in portfolio.triggers} - set(symbols)
    if unknown:
        raise ConfigError(f"triggers for names not listed: {sorted(unknown)}")
    if any(h.amount_sgd is not None and h.amount_sgd <= 0 for h in holdings):
        raise ConfigError("amount_sgd must be above zero")
    if not isinstance(portfolio.cash_date, date):
        raise ConfigError("cash date must be written as YYYY-MM-DD without quotes")
    return portfolio


DEMO = {
    "index": "SYN00",
    "cash": {"rate_percent": 2.0, "source": "made-up demo figure", "date": date(2025, 12, 1)},
    "holding": [
        {"symbol": "SYN01", "name": "Demo fund A", "reason": "Demo: broad growth",
         "amount_sgd": 8000, "currency": "USD"},
        {"symbol": "SYN02", "name": "Demo REIT B", "reason": "Demo: income", "kind": "reit",
         "amount_sgd": 4000, "currency": "USD",
         "dates": [{"date": date(2026, 1, 20), "label": "results (made up)"}]},
        {"symbol": "SYN03", "name": "Demo stock C", "reason": "Demo: turnaround",
         "kind": "stock", "currency": "USD"},
    ],
    "triggers": ['SYN01 price above 1 "demo trigger"', 'SYN02 drawdown above 25 "review income case"'],
}


def load(mode: str) -> Portfolio:
    if mode == "demo":
        return parse(DEMO)
    path = Path(os.environ.get("MARKETECHO_CONFIG", "config/portfolio.toml"))
    if not path.exists():
        raise ConfigError(f"{path} not found; copy config/portfolio.example.toml and edit it")
    return parse(tomllib.loads(path.read_text()))
