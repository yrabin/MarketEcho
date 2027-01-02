"""Best-effort dates, dividends and company figures. Never blocks the weekly page."""
from __future__ import annotations

import json
import time
from datetime import date, timedelta

from .portfolio import SOURCES

OLD_DAYS, HIDE_DAYS = 14, 120
DUE_DAYS, REVIEW_DAYS = 14, 90
DIVIDEND_HISTORY_DAYS = 730
COMPANY = {"stock": {"trailingPE": "Price to earnings", "priceToBook": "Price to book",
                     "payoutRatio": "Payout ratio", "debtToEquity": "Debt to equity (Yahoo, %)"},
           "reit": {"priceToBook": "Price to book", "payoutRatio": "Payout ratio"},
           "etf": {}}


def applies(source: str, kind: str) -> bool:
    return source == "dividends" or kind != "etf"


class YahooFacts:
    """yfinance. Fields appear and disappear without notice."""

    def calendar(self, symbol):
        import yfinance as yf

        raw = yf.Ticker(symbol).calendar or {}
        out = {}
        results = raw.get("Earnings Date") or []
        if results:
            out["results"] = min(results).isoformat()
            estimate = raw.get("Is Earnings Date Estimate")
            out["results_status"] = {True: "estimated", False: "confirmed"}.get(estimate, "unconfirmed")
        if raw.get("Ex-Dividend Date"):
            out["ex_dividend"] = raw["Ex-Dividend Date"].isoformat()
        return out

    def dividends(self, symbol, currency):
        import yfinance as yf

        series = yf.Ticker(symbol).dividends
        payments = [[d.date().isoformat(), float(v), currency] for d, v in series.items() if v > 0]
        return {"payments": payments[-24:]} if payments else {}

    def company(self, symbol):
        import yfinance as yf

        info = yf.Ticker(symbol).info or {}
        keys = set(COMPANY["stock"])
        return {k: float(info[k]) for k in keys if isinstance(info.get(k), (int, float))}


class DemoFacts:
    """Made-up facts for demo mode."""

    def calendar(self, symbol):
        return {"results": "2026-02-12", "results_status": "estimated", "ex_dividend": "2026-02-20"}

    def dividends(self, symbol, currency):
        return {"payments": [[f"{y}-{m:02d}-15", 1.0 + (y - 2024) * 0.1, currency]
                             for y in (2024, 2025) for m in (3, 9)]}

    def company(self, symbol):
        return {"trailingPE": 12.0, "priceToBook": 1.1, "payoutRatio": 0.6, "debtToEquity": 55.0}


def collect(db, client, book, currencies: dict, at: str, pause: float = 1.0):
    """Fetch switched-on sources. Failed or empty results store nothing."""
    for source in SOURCES:
        if not book.sources[source]:
            continue
        failed, empty, succeeded = [], [], 0
        for holding in book.holdings:
            if not applies(source, holding.kind):
                continue
            symbol = holding.symbol
            for attempt in (1, 2):
                try:
                    call = getattr(client, source)
                    values = (call(symbol, currencies.get(symbol, "?")) if source == "dividends"
                              else call(symbol))
                    break
                except Exception:
                    values = None
                    if attempt == 1:
                        time.sleep(pause)
            if values is None:
                failed.append(symbol)
            elif not values:
                empty.append(symbol)
            else:
                succeeded += 1
                with db:
                    db.executemany(
                        "INSERT INTO facts (fetched_at, symbol, source, field, value) VALUES (?,?,?,?,?)",
                        [(at, symbol, source, k, json.dumps(v)) for k, v in values.items()])
        with db:
            db.execute("INSERT INTO source_runs (at, source, failed, empty, succeeded) VALUES (?,?,?,?,?)",
                       (at, source, json.dumps(failed), json.dumps(empty), succeeded))


def latest(db, symbol: str, until: str | None = None) -> dict:
    """field -> (value, fetched date), as known now or at `until`."""
    query = "SELECT field, value, fetched_at FROM facts WHERE symbol = ?"
    args = [symbol]
    if until:
        query += " AND fetched_at <= ?"
        args.append(until)
    return {f: (json.loads(v), at[:10]) for f, v, at in db.execute(query + " ORDER BY id", args)}


def results_dates(db, holding) -> set:
    """Dates you entered, plus fetched dates that were still current when they arrived."""
    dates = {d["date"] for d in holding.dates if d["type"] == "results"}
    history = [(at[:10], json.loads(v)) for at, v in db.execute(
        "SELECT fetched_at, value FROM facts WHERE symbol = ? AND field = 'results' ORDER BY id",
        (holding.symbol,))]
    for _, value in history:
        before = [v for at, v in history if at <= value]
        if before and before[-1] == value:
            dates.add(date.fromisoformat(value))
    return dates


def next_date(holding, known: dict, kind: str, field: str, as_of: date):
    """(date, how we know it) or None. Your own entry wins."""
    own = sorted(d["date"] for d in holding.dates if d["type"] == kind and d["date"] >= as_of)
    if own:
        return own[0].isoformat(), "entered by you"
    if field in known:
        value, fetched = known[field]
        if date.fromisoformat(value) >= as_of:
            status = known.get("results_status", ("unconfirmed",))[0] if field == "results" else "unconfirmed"
            return value, f"Yahoo, {status}, fetched {fetched}"
    return None


def dividend_view(known: dict, as_of: date, history_days: int) -> dict | None:
    if "payments" not in known:
        return None
    payments, fetched = known["payments"]
    year = timedelta(days=365)
    recent = [p for p in payments if as_of - year < date.fromisoformat(p[0]) <= as_of]
    before = [p for p in payments if as_of - 2 * year < date.fromisoformat(p[0]) <= as_of - year]
    view = {"fetched": fetched, "recent": recent, "before": before, "totals": None, "why_no_total": ""}
    currencies = {p[2] for p in recent + before}
    if history_days < DIVIDEND_HISTORY_DAYS:
        view["why_no_total"] = "less than two years of history"
    elif len(currencies) > 1 or "?" in currencies:
        view["why_no_total"] = "currency is mixed or unknown"
    elif currencies:
        view["totals"] = [sum(p[1] for p in recent), sum(p[1] for p in before), currencies.pop()]
    return view


def company_view(known: dict, kind: str, today: date) -> list:
    rows = []
    for key, label in COMPANY[kind].items():
        if key not in known:
            continue
        value, fetched = known[key]
        age = (today - date.fromisoformat(fetched)).days
        if age > HIDE_DAYS:
            continue
        text = f"{value:.0%}" if key == "payoutRatio" else f"{value:,.1f}"
        rows.append([label, text, fetched, age > OLD_DAYS])
    return rows


def source_table(db, book) -> list:
    rows = []
    for source in SOURCES:
        on = book.sources[source]
        runs = db.execute("SELECT at, failed, empty, succeeded FROM source_runs WHERE source = ? "
                          "ORDER BY id", (source,)).fetchall()
        good = [r[0][:10] for r in runs if r[3]]
        bad = [r[0][:10] for r in runs if json.loads(r[1])]
        rows.append({"source": source, "on": on,
                     "last_success": good[-1] if good else None,
                     "last_failure": bad[-1] if bad else None,
                     "failed_now": json.loads(runs[-1][1]) if runs and on else [],
                     "empty_now": json.loads(runs[-1][2]) if runs and on else []})
    return rows


def since_review(db, symbol: str, reviewed_at: str) -> list:
    """What the stored facts show differently from the time of your review."""
    then, now = latest(db, symbol, reviewed_at), latest(db, symbol)
    changes = []
    for key, label in (("results", "Results date"), ("ex_dividend", "Ex-dividend date")):
        if key in then and key in now and then[key][0] != now[key][0]:
            changes.append(f"{label}: {then[key][0]} is now {now[key][0]}")
    if "payments" in then and "payments" in now:
        seen = {p[0] for p in then["payments"][0]}
        changes += [f"New dividend {p[1]:g} {p[2]}, ex-date {p[0]}"
                    for p in now["payments"][0] if p[0] not in seen and p[0] > max(seen, default="")]
    for key, label in COMPANY["stock"].items():
        if key in then and key in now and round(then[key][0], 2) != round(now[key][0], 2):
            changes.append(f"{label}: {then[key][0]:.2f} is now {now[key][0]:.2f}")
    return changes
