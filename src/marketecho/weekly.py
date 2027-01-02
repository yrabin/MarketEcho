"""Fetch, check, flag and summarise the user's names for one week."""
from __future__ import annotations

import fcntl
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import advise, data, demo, facts, fetch as web, news, page, portfolio, risk, settings, store
from .universe import DEMO_UNIVERSE, FX_SYMBOL, LIVE_UNIVERSE

US_REFERENCE, SG_REFERENCE = "SPY", "ES3.SI"
FIELDS = {"calendar": {"results", "results_status", "ex_dividend"}, "dividends": {"payments"},
          "company": set(facts.COMPANY["stock"])}
REVISION = 0.005
STALE_SESSIONS = 3
CASH_MAX_AGE = 45


def data_dir(mode: str) -> Path:
    return Path(os.environ.get("MARKETECHO_DATA_DIR", "var")) / mode


def fx_symbol(currency: str) -> str | None:
    if currency == "SGD":
        return None
    return FX_SYMBOL if currency == "USD" else f"{currency}SGD=X"


def universe_for(mode: str) -> list:
    return DEMO_UNIVERSE if mode == "demo" else LIVE_UNIVERSE


def fetcher(mode: str):
    """A function symbol -> (frame, currency)."""
    if mode == "demo":
        frame = data.SyntheticSource().fetch()

        def fetch(symbol):
            part = frame[frame.symbol == symbol]
            if part.empty:
                raise data.SourceError(f"{symbol}: unknown demo symbol")
            return part.copy(), "USD"
    else:
        source = data.YahooSource([], retries=3)

        def fetch(symbol):
            part = source.fetch_one(symbol)
            return part, part.attrs.get("currency")
    return fetch


def refresh(mode: str, book: portfolio.Portfolio, directory: Path, fetch=None,
            today: pd.Timestamp | None = None):
    """Update stored prices. A failed or revised series is reported, never invented."""
    fetch = fetch or fetcher(mode)
    today = today or pd.Timestamp(datetime.now(timezone.utc).date())
    directory.mkdir(parents=True, exist_ok=True)
    store_path, meta_path = directory / "prices.parquet", directory / "currencies.json"
    old = pd.read_parquet(store_path) if store_path.exists() else pd.DataFrame(columns=data.COLUMNS)
    currencies = json.loads(meta_path.read_text()) if meta_path.exists() else {}

    own = [h.symbol for h in book.holdings]
    reference = [book.index] if mode == "demo" else [US_REFERENCE, SG_REFERENCE, book.index]
    wanted = list(dict.fromkeys(own + reference + list(universe_for(mode))))
    frames, failed, revised = {}, [], []

    def get(symbol):
        try:
            part, currency = fetch(symbol)
        except Exception as exc:
            failed.append((symbol, str(exc)[:200]))
            frames[symbol] = old[old.symbol == symbol]
            return
        good = (part.date < today) & np.isfinite(part.close.astype(float)) & (part.close > 0)
        part = part[good].drop_duplicates("date", keep="last")[data.COLUMNS]
        before = old[old.symbol == symbol].set_index("date").raw_close.astype(float)
        after = part.set_index("date").raw_close.astype(float)
        both = before.index.intersection(after.index)
        if len(both) and ((after[both] / before[both] - 1).abs() > REVISION).any():
            revised.append(symbol)
        frames[symbol] = part
        if currency:
            currencies[symbol] = currency

    for symbol in wanted:
        get(symbol)
    for holding in book.holdings:
        if holding.currency:
            currencies[holding.symbol] = holding.currency
    needed = {fx_symbol(currencies[s]) for s in own + [book.index] + list(universe_for(mode))
              if s in currencies}
    for symbol in sorted(needed - {None}):
        get(symbol)

    frame = pd.concat([f for f in frames.values() if len(f)], ignore_index=True)
    frame.to_parquet(store_path.with_suffix(".tmp"), index=False)
    store_path.with_suffix(".tmp").replace(store_path)
    meta_path.write_text(json.dumps(currencies, indent=2))
    return frame, currencies, failed, revised


def series_of(frame: pd.DataFrame, symbol: str) -> pd.DataFrame:
    return frame[frame.symbol == symbol].set_index("date").sort_index()


def to_sgd(frame, currencies, symbol: str, column: str) -> pd.Series | None:
    """Price series in SGD; NaN where no recent exchange rate exists."""
    own = series_of(frame, symbol)
    if own.empty or symbol not in currencies:
        return None
    pair = fx_symbol(currencies[symbol])
    values = own[column].astype(float)
    if pair is None:
        return values
    rate = series_of(frame, pair).close.astype(float)
    if rate.empty:
        return None
    joined = rate.reindex(values.index.union(rate.index)).ffill(limit=3)
    return values * joined.reindex(values.index)


def universe_table(mode, frame, currencies) -> pd.DataFrame:
    columns = {s: to_sgd(frame, currencies, s, "close") for s in universe_for(mode)}
    prices = pd.DataFrame({s: v for s, v in columns.items() if v is not None}).sort_index()
    return risk.outcome_table(prices)


def estimate(prices: pd.Series, table, date, passed: bool) -> float | None:
    """The '1 in 10' 3-month loss as known at `date`."""
    known = prices[prices.index <= date].dropna()
    if len(known) < risk.MIN_HISTORY:
        return None
    if not passed:
        returns = (known / known.shift(risk.H) - 1).dropna()
        return float(max(0.0, -returns.quantile(0.10)))
    z, daily = risk.z_at(table, date), risk.sigma(known).iloc[-1]
    return None if z is None or not daily > 0 else risk.loss_from(z, daily)


def test_passed() -> bool:
    path = Path(__file__).with_name("downside_result.json")
    return path.exists() and bool(json.loads(path.read_text())["pass"])


def evaluate(mode, book, frame, currencies, failed, revised, db, as_of, table=None,
             today=None, with_facts=True, conf=None, service=None) -> dict:
    """Build the digest for `as_of`, logging flags. Uses only data up to that date."""
    frame = frame[frame.date <= as_of]
    table = universe_table(mode, frame, currencies) if table is None else table
    passed, day = test_passed(), str(as_of.date())
    failed_symbols = {s for s, _ in failed}
    reference_us = series_of(frame, book.index if mode == "demo" else US_REFERENCE).index
    reference_sg = reference_us if mode == "demo" else series_of(frame, SG_REFERENCE).index
    names = []
    index_sgd = to_sgd(frame, currencies, book.index, "close")

    for holding in book.holdings:
        symbol = holding.symbol
        own = series_of(frame, symbol)
        item = {"symbol": symbol, "name": holding.name, "reason": holding.reason,
                "kind": holding.kind, "amount_sgd": holding.amount_sgd, "notes": [],
                "validated": holding.kind == "etf" and symbol in universe_for(mode)}
        names.append(item)
        item["announcements"] = holding.announcements
        item["manual"] = {k: {"value": v["value"], "date": str(v["date"])}
                          for k, v in (("Gearing %", holding.gearing),
                                       ("Interest cover", holding.interest_cover)) if v}
        if with_facts:
            add_facts(db, book, holding, item, frame, as_of, today or datetime.now(timezone.utc).date())
        if symbol in failed_symbols:
            store.flag(db, day, symbol, "data", f"failed:{symbol}",
                       "Download failed; showing the last good data.")
        if own.empty:
            store.flag(db, day, symbol, "data", f"missing:{symbol}", "No price data for this name.")
            continue
        reference = reference_sg if symbol.endswith(".SI") else reference_us
        suppressed = False
        missed = int((reference > own.index[-1]).sum())
        if missed >= STALE_SESSIONS:
            suppressed = True
            store.flag(db, day, symbol, "data", f"stale:{symbol}",
                       f"Data is stale: last close {own.index[-1].date()}. Price alerts are off.")
        if symbol in revised:
            suppressed = True
            store.flag(db, day, symbol, "data", f"revised:{symbol}",
                       "Price history was revised by the source. Price alerts are off this week.")
        recent = reference[(reference >= own.index[0]) & (reference <= own.index[-1])][-risk.WINDOW:]
        gaps = int((~recent.isin(own.index)).sum())
        if gaps:
            store.flag(db, day, symbol, "data", f"gap:{symbol}",
                       f"{gaps} trading day(s) missing from the last {risk.WINDOW}.")

        raw = own.raw_close.astype(float)
        price = float(raw.iloc[-1])
        drawdown = float((1 - price / raw.iloc[-252:].max()) * 100)
        item |= {"currency": currencies.get(symbol, "?"), "price": price,
                 "price_date": str(own.index[-1].date()), "drawdown_pct": drawdown,
                 "sessions": len(own)}

        if not suppressed:
            for trigger in (t for t in book.triggers if t.symbol == symbol):
                active = trigger.met(price, drawdown)
                if store.crossed(db, day, f"trigger:{trigger.text}", active):
                    note = f" Your note: {trigger.note}" if trigger.note else ""
                    store.flag(db, day, symbol, "trigger", f"trigger:{trigger.text}",
                               f"Your trigger fired: {trigger.kind} {trigger.side} {trigger.level:g}.{note}")
                elif active:
                    item["notes"].append(f"Trigger still true: {trigger.text}")

        sgd = to_sgd(frame, currencies, symbol, "close")
        if sgd is None or pd.isna(sgd.iloc[-1]):
            item["notes"].append("SGD figures unavailable: no recent exchange rate.")
            continue
        clean = sgd.dropna()
        if len(clean) > 252:
            item["past_year"] = float(clean.iloc[-1] / clean.iloc[-253] - 1)
        item["loss"] = estimate(clean, table, as_of, passed)
        if len(clean) > risk.H:
            item["worst"] = float(min(0.0, (clean / clean.shift(risk.H) - 1).min()))
            item["history_from"] = str(clean.index[0].date())

        price_sgd = to_sgd(frame, currencies, symbol, "raw_close").dropna()
        if not suppressed and len(price_sgd) >= risk.MIN_HISTORY:
            then = price_sgd.index[-risk.WINDOW - 1]
            bar = estimate(clean, table, then, passed)
            if bar:
                fall = float(price_sgd.iloc[-1] / price_sgd.iloc[-risk.WINDOW - 1:].max() - 1)
                new = store.crossed(db, day, f"fall:{symbol}", -fall > bar)
                if -fall > bar and not new:
                    item["notes"].append(f"Still down {-fall:.0%} from its 3-month high in SGD "
                                         "(flagged in an earlier week).")
                if new:
                    store.flag(db, day, symbol, "fall", f"fall:{symbol}",
                               f"Down {-fall:.0%} from its 3-month high in SGD, more than the "
                               f"'1 in 10' figure of {bar:.0%} set 3 months ago.")

        shown = ("results", "ex-dividend") if with_facts else ()  # these have their own rows
        future = sorted((d for d in holding.dates if d["date"] >= as_of.date() and d["type"] not in shown),
                        key=lambda d: d["date"])
        if future:
            item["next_date"] = f"{future[0]['date']}: {future[0]['label']}"

    if with_facts:
        company = [n for n in names if n["kind"] != "etf"]
        filled = sum(1 for n in company if n["company"])
        if company and filled * 2 < len(company):
            for n in company:
                n["company"] = []
    today = today or datetime.now(timezone.utc).date()
    if conf is not None:
        for holding, item in zip(book.holdings, names):
            add_news(db, conf, service, holding, item, today, day)
    total = sum(h.amount_sgd or 0 for h in book.holdings)
    for item in names:
        if item["amount_sgd"]:
            item["share"] = item["amount_sgd"] / total
    age = (as_of.date() - book.cash_date).days
    index_year = None
    if index_sgd is not None and len(index_sgd.dropna()) > 252:
        clean = index_sgd.dropna()
        index_year = float(clean.iloc[-1] / clean.iloc[-253] - 1)
    listed = {h.symbol for h in book.holdings}
    ai = None
    if conf is not None:
        ai = {"enabled": conf.ai["enabled"], "limit": conf.ai["monthly_limit"],
              "spent": advise.month_spend(db, today.strftime("%Y-%m"))}
    return {
        "ai": ai,
        "as_of": day, "synthetic": mode == "demo", "names": names, "flags": [f for f in store.flags(db, day) if f["symbol"] in listed],
        "index": book.index, "index_past_year": index_year, "cash_rate": book.cash_rate,
        "cash_source": book.cash_source, "cash_date": str(book.cash_date),
        "cash_old": age > CASH_MAX_AGE, "estimate_validated": passed,
        "sources": facts.source_table(db, book) if with_facts else [],
        "current": sum(1 for n in names if "price_date" in n
                       and not any(f["symbol"] == n["symbol"] and f["kind"] == "data"
                                   for f in store.flags(db, day))),
    }


def add_facts(db, book, holding, item, frame, as_of, today):
    """Attach fetched facts to a name and raise the two reminders."""
    symbol, day, when = holding.symbol, str(as_of.date()), as_of.date()
    known = facts.latest(db, symbol)
    off = {s for s, on in book.sources.items() if not on}
    item["off"] = sorted(off)
    for name in ("calendar", "dividends", "company"):
        if name in off:
            known = {k: v for k, v in known.items() if k not in FIELDS[name]}
    results = facts.next_date(holding, known, "results", "results", when)
    item["results"] = results
    item["ex_dividend"] = facts.next_date(holding, known, "ex-dividend", "ex_dividend", when)
    own = series_of(frame, symbol)
    history = (when - own.index[0].date()).days if len(own) else 0
    item["dividends"] = facts.dividend_view(known, when, history)
    item["company"] = facts.company_view(known, holding.kind, today)
    if results and (date.fromisoformat(results[0]) - when).days <= facts.DUE_DAYS:
        if store.crossed(db, day, f"due:{symbol}:{results[0]}", True):
            store.flag(db, day, symbol, "reminder", f"due:{symbol}",
                       f"Results due {results[0]} ({results[1]}).")
    last = store.checks(db).get(symbol)
    if last:
        reviewed = date.fromisoformat(last["recorded_at"][:10])
        passed = sorted(d for d in facts.results_dates(db, holding) if reviewed < d <= when)
        old = (when - reviewed).days > facts.REVIEW_DAYS
        if store.crossed(db, day, f"outdated:{symbol}:{last['recorded_at']}", bool(passed) or old):
            reason = f"results date {passed[-1]} has passed" if passed else "over 90 days old"
            store.flag(db, day, symbol, "reminder", f"outdated:{symbol}",
                       f"Your news and fundamentals review is out of date: {reason}.")


def add_news(db, conf, service, holding, item, today, day):
    """Items, what could not be checked, and the recommendation for one name."""
    symbol = holding.symbol
    state = news.status(db, conf, symbol)
    items = news.items_for(db, symbol, today, news.SHOW_DAYS)
    item["news"] = state | {"items": [{k: i[k] for k in ("id", "url", "title", "published", "source",
                                                         "read_now", "headline_only")} for i in items]}
    for entry in items:
        if entry["read_now"] and store.crossed(db, day, f"news:{symbol}:{entry['url']}", True):
            store.flag(db, day, symbol, "news", f"news:{symbol}:{entry['url']}",
                       f"Read now: {entry['title']}")
    if service is not None:
        result = advise.advise(db, service, holding, state["failed"], today, item.get("price"), store.now())
        result.pop("evidence")
        item["advice"] = result
        item["past_calls"] = advise.past_calls(db, symbol, item.get("price"))


def run(mode: str, fetch=None, today=None, client=None, reader=None, service=None) -> Path:
    """One weekly run, protected against overlap. Failures are logged and re-raised."""
    directory = data_dir(mode) / "weekly"
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / "run.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("another run is in progress") from exc
        db = store.connect(directory / "weekly.sqlite")
        started = store.now()
        try:
            book = portfolio.load(mode)
            frame, currencies, failed, revised = refresh(mode, book, directory, fetch, today)
            market = book.index if mode == "demo" else US_REFERENCE
            calendar = series_of(frame, market).index
            if calendar.empty:
                raise data.SourceError(f"no data for the reference series {market}")
            as_of = calendar[-1]
            run_date = datetime.now(timezone.utc).date()
            client = client or (facts.DemoFacts() if mode == "demo" else facts.YahooFacts())
            facts.collect(db, client, book, currencies, store.now())
            try:
                conf, problem = settings.load(mode), ""
            except portfolio.ConfigError as exc:
                conf, problem = None, str(exc)
            if conf is not None:
                if mode == "demo":  # never the network or a key
                    reader = reader or demo.DemoFetcher()
                    service = service or demo.DemoService(conf)
                else:
                    reader = reader or web.Fetcher()
                    service = service or advise.Service(conf)
                news.collect(db, reader, conf, book, run_date, store.now())
            digest = evaluate(mode, book, frame, currencies, failed, revised, db, as_of,
                              today=run_date, conf=conf, service=service if conf else None)
            digest["settings_problem"] = problem
            digests = directory / "digests"
            digests.mkdir(exist_ok=True)
            (digests / f"{digest['as_of']}.json").write_text(json.dumps(digest, indent=2))
            html = digests / f"{digest['as_of']}.html"
            html.write_text(page.render(digest))
        except Exception as exc:
            store.job(db, started, False, None, f"{type(exc).__name__}: {exc}"[:500])
            raise
        message = f"{len(failed)} download(s) failed" if failed else "ok"
        store.job(db, started, True, digest["as_of"], message)
        return html


def replay(mode: str, start: str, end: str) -> str:
    """Weekly checks over a past period on stored data, in a throwaway log."""
    directory = data_dir(mode) / "weekly"
    book = portfolio.load(mode)
    frame = pd.read_parquet(directory / "prices.parquet")
    currencies = json.loads((directory / "currencies.json").read_text())
    market = book.index if mode == "demo" else US_REFERENCE
    calendar = series_of(frame, market).index
    calendar = calendar[(calendar >= pd.Timestamp(start)) & (calendar <= pd.Timestamp(end))]
    fridays = calendar.to_series().groupby(calendar.to_period("W-FRI")).max()
    table = universe_table(mode, frame, currencies)
    db = store.connect(":memory:")
    lines = [f"# Replay {start} to {end}", "",
             "Weekly checks on past data with today's watchlist. A replay of rules, not a forecast.",
             "", "| Week ending | Name | Flag |", "|---|---|---|"]
    weeks = empty = 0
    for as_of in fridays:
        digest = evaluate(mode, book, frame, currencies, [], [], db, as_of, table, with_facts=False)
        weeks += 1
        empty += not digest["flags"]
        lines += [f"| {digest['as_of']} | {f['symbol']} | {f['message']} |" for f in digest["flags"]]
    lines += ["", f"{weeks} weeks, {empty} with nothing flagged.", ""]
    return "\n".join(lines)
