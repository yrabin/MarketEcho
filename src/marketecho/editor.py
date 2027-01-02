"""Edit the portfolio and settings files from the page, keeping comments."""
from __future__ import annotations

import hashlib
import re
import threading
import time
import tomllib
from datetime import date
from pathlib import Path

import tomlkit

from . import portfolio, settings
from .portfolio import ConfigError

KEEP = 20
LOCK = threading.Lock()
STARTER = """# Your investments. This file is not committed to git.
index = "VT"   # fund to compare against
triggers = []

[cash]
rate_percent = 0.0   # the interest your cash earns now
source = "not set"
date = {today}
"""
SYMBOL = re.compile(r"^[A-Z0-9.\-=^]{1,15}$")


class Config:
    """One TOML file with backups. `kind` is 'portfolio' or 'settings'."""

    def __init__(self, mode: str, kind: str, backups: Path):
        self.kind = kind
        module = portfolio if kind == "portfolio" else settings
        self.path = module.path_for(mode)
        self.default = module.DEMO if mode == "demo" else {}
        self.validate = module.parse
        self.backups = backups

    def text(self) -> str:
        if self.path.exists():
            return self.path.read_text()
        return tomlkit.dumps(self.default) if self.default else ""

    def version(self) -> str:
        return hashlib.sha256(self.text().encode()).hexdigest()[:16]

    def document(self):
        try:
            return tomlkit.parse(self.text())
        except Exception as exc:
            raise ConfigError(f"{self.path} is not valid TOML: {exc}") from exc

    def history(self) -> list:
        return sorted(self.backups.glob(f"{self.kind}-*.toml"))

    def _write(self, text: str):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(text)
            temporary.replace(self.path)
        except OSError as exc:
            raise ConfigError(f"could not write {self.path} ({type(exc).__name__}); check that the "
                              "config folder can be written to") from exc

    def save(self, change, version: str):
        """Apply `change(document) -> document`. Nothing is written unless it validates."""
        with LOCK:
            if version != self.version():
                raise ConfigError("the file changed since you opened this page; reload and try again")
            document = change(self.document())
            text = tomlkit.dumps(document)
            try:
                self.validate(tomllib.loads(text))
            except tomllib.TOMLDecodeError as exc:
                raise ConfigError(f"that change would break the file: {exc}") from exc
            self.backups.mkdir(parents=True, exist_ok=True)
            # An empty backup means the file did not exist.
            before = self.path.read_text() if self.path.exists() else ""
            backup = self.backups / f"{self.kind}-{time.time_ns()}.toml"
            backup.write_text(before)
            try:
                self._write(text)
            except ConfigError:
                backup.unlink()
                raise
            for old in self.history()[:-KEEP]:
                old.unlink()

    def undo(self, version: str):
        with LOCK:
            if version != self.version():
                raise ConfigError("the file changed since you opened this page; reload and try again")
            history = self.history()
            if not history:
                raise ConfigError("nothing to undo")
            previous = history[-1].read_text()
            if previous:
                self._write(previous)
            else:
                self.path.unlink(missing_ok=True)
            history[-1].unlink()


def lines(text: str) -> list:
    return [line.strip() for line in text.replace("\r", "").split("\n") if line.strip()]


def number(text: str, field: str) -> float:
    try:
        return float(text.replace(",", ""))
    except ValueError:
        raise ConfigError(f"{field}: must be a number") from None


def day(text: str, field: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ConfigError(f"{field}: must be YYYY-MM-DD") from None


def dates_text(table) -> str:
    return "\n".join(f"{d['date']} {d.get('type', 'other')} {d.get('label', '')}".strip()
                     for d in table.get("dates", []))


def triggers_text(document, symbol: str) -> str:
    out = []
    for text in document.get("triggers", []):
        trigger = portfolio.parse_trigger(str(text))
        if trigger.symbol == symbol:
            out.append(str(text)[len(symbol):].strip())
    return "\n".join(out)


def pair_text(table, key: str) -> str:
    value = table.get(key)
    return f"{value['value']} {value['date']}" if value else ""


def find(document, symbol: str):
    return next((h for h in document.get("holding", []) if h.get("symbol") == symbol), None)


def holding_change(form: dict):
    """A change function built from the holding form."""
    original = form.get("original", "")
    symbol = form.get("symbol", "").strip().upper()
    if not SYMBOL.match(symbol):
        raise ConfigError("symbol: use a Yahoo symbol such as AAPL or D05.SI")

    def change(document):
        if not len(document):  # no file yet: start one the checks will accept
            document = tomlkit.parse(STARTER.format(today=date.today().isoformat()))
        if "triggers" not in document:  # must sit above the first section
            document = tomlkit.parse("triggers = []\n" + tomlkit.dumps(document))
        existing = find(document, original) if original else None
        if original and existing is None:
            raise ConfigError(f"{original} is no longer in the file")
        if symbol != original and find(document, symbol) is not None:
            raise ConfigError(f"{symbol} is already listed")
        table = existing if existing is not None else tomlkit.table()

        def put(key, value):
            if value in ("", None, []):
                table.pop(key, None)
            elif table.get(key) != value:
                table[key] = value

        table["symbol"] = symbol
        table["name"] = form.get("name", "").strip() or symbol
        put("reason", form.get("reason", "").strip())
        table["kind"] = form.get("kind", "etf")
        amount = form.get("amount_sgd", "").strip()
        put("amount_sgd", number(amount, "amount_sgd") if amount else None)
        put("announcements", form.get("announcements", "").strip())
        if "dates" in form and lines(form["dates"]) != lines(dates_text(table)):
            entries = []
            for line in lines(form["dates"]):
                parts = line.split(maxsplit=2)
                if len(parts) < 2 or parts[1] not in portfolio.DATE_TYPES:
                    raise ConfigError(f"dates: write YYYY-MM-DD type label, type one of "
                                      f"{', '.join(portfolio.DATE_TYPES)}")
                entry = tomlkit.inline_table()
                entry.update({"date": day(parts[0], "dates"), "type": parts[1],
                              "label": parts[2] if len(parts) > 2 else parts[1]})
                entries.append(entry)
            array = tomlkit.array()
            for entry in entries:
                array.append(entry)
            put("dates", array if entries else None)
        for key in ("gearing", "interest_cover"):
            if key in form and form[key].strip() != pair_text(table, key):
                parts = form[key].split()
                if not parts:
                    table.pop(key, None)
                    continue
                if len(parts) != 2:
                    raise ConfigError(f"{key}: write a number and a date, such as 38.5 2026-09-30")
                value = tomlkit.inline_table()
                value.update({"value": number(parts[0], key), "date": day(parts[1], key)})
                table[key] = value
        if existing is None:
            if "holding" not in document:
                document["holding"] = tomlkit.aot()
            document["holding"].append(table)

        triggers = document["triggers"]
        wanted = lines(form.get("triggers", ""))
        if symbol != original or wanted != lines(triggers_text(document, original)):
            for index in range(len(triggers) - 1, -1, -1):
                if portfolio.parse_trigger(str(triggers[index])).symbol in (original, symbol):
                    del triggers[index]
            for line in wanted:
                triggers.append(f"{symbol} {line}")
            triggers.multiline(True)
        return document

    return change


def remove_holding(symbol: str):
    def change(document):
        holdings = document.get("holding", [])
        index = next((i for i, h in enumerate(holdings) if h.get("symbol") == symbol), None)
        if index is None:
            raise ConfigError(f"{symbol} is not in the file")
        del holdings[index]
        triggers = document.get("triggers", [])
        for i in range(len(triggers) - 1, -1, -1):
            if portfolio.parse_trigger(str(triggers[i])).symbol == symbol:
                del triggers[i]
        return document

    return change


def source_change(form: dict):
    original = form.get("original", "")

    def change(document):
        if "source" not in document:
            document["source"] = tomlkit.aot()
        sources = document["source"]
        table = next((s for s in sources if original and s.get("name") == original), None)
        new = table is None
        table = tomlkit.table() if new else table
        table["name"] = form.get("name", "").strip()
        table["url"] = form.get("url", "").strip()
        table["type"] = form.get("type", "rss")
        table["holdings"] = [s.strip().upper() if s.strip() != "*" else "*"
                             for s in form.get("holdings", "*").split(",") if s.strip()] or ["*"]
        table["enabled"] = form.get("enabled") == "on"
        if form.get("link_contains", "").strip():
            table["link_contains"] = form["link_contains"].strip()
        else:
            table.pop("link_contains", None)
        if new:
            sources.append(table)
        return document

    return change


def remove_source(name: str):
    def change(document):
        sources = document.get("source", [])
        index = next((i for i, s in enumerate(sources) if s.get("name") == name), None)
        if index is None:
            raise ConfigError(f"{name} is not in the file")
        del sources[index]
        return document

    return change


def section_change(section: str, form: dict):
    """The AI or search settings."""
    defaults = settings.AI_DEFAULTS if section == "ai" else settings.SEARCH_DEFAULTS

    def change(document):
        if section not in document:
            document[section] = tomlkit.table()
        for key, default in defaults.items():
            text = form.get(key, "").strip()
            if isinstance(default, bool):
                value = text == "on"
            elif isinstance(default, int):
                value = int(number(text or str(default), f"{section}.{key}"))
            elif isinstance(default, float):
                value = number(text or "0", f"{section}.{key}")
            elif isinstance(default, list):
                value = [v.strip() for v in text.split(",") if v.strip()]
            else:
                value = text
            document[section][key] = value
        return document

    return change
