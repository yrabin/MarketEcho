"""Price sources, validation and dated local storage.

Every source returns rows of: symbol, date, close (adjusted), raw_close, volume.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .universe import DEMO_UNIVERSE, FX_SYMBOL, LIVE_UNIVERSE

COLUMNS = ["symbol", "date", "close", "raw_close", "volume"]


class SourceError(RuntimeError):
    pass


class SyntheticSource:
    """Seeded random prices with one shared market factor. NOT market data.

    Every series has the same expected return, so there is no edge to find.
    """

    name = "synthetic"

    def __init__(self, symbols=None, start="2004-01-01", end="2025-12-31", seed=11):
        self.symbols = list(symbols or DEMO_UNIVERSE)
        self.dates = pd.bdate_range(start, end)
        self.seed = seed

    def fetch(self) -> pd.DataFrame:
        rng = np.random.default_rng(self.seed)
        n = len(self.dates)
        market = rng.normal(0.0003, 0.010, n)
        frames = []
        for symbol in self.symbols:
            returns = market + rng.normal(0, rng.uniform(0.004, 0.015), n)
            price = 100 * np.exp(np.cumsum(returns))
            frames.append(pd.DataFrame({
                "symbol": symbol, "date": self.dates, "close": price,
                "raw_close": price, "volume": rng.integers(1e5, 1e7, n),
            }))
        fx = 1.35 * np.exp(np.cumsum(rng.normal(0, 0.002, n)))
        frames.append(pd.DataFrame({"symbol": FX_SYMBOL, "date": self.dates,
                                    "close": fx, "raw_close": fx, "volume": 0}))
        return pd.concat(frames, ignore_index=True)[COLUMNS]


class YahooSource:
    """yfinance. Personal prototype use only; see docs/data_sources.md."""

    name = "yahoo-yfinance"

    def __init__(self, symbols=None, start="2005-01-01", retries=4, pause=2.0,
                 downloader=None):
        self.symbols = list(symbols or LIVE_UNIVERSE + [FX_SYMBOL])
        self.start = start
        self.retries = retries
        self.pause = pause
        self.downloader = downloader or self._download

    def _download(self, symbol: str) -> pd.DataFrame:
        import yfinance as yf

        ticker = yf.Ticker(symbol)
        raw = ticker.history(start=self.start, auto_adjust=False,
                             actions=False, raise_errors=True)
        raw.attrs["currency"] = (ticker.history_metadata or {}).get("currency")
        return raw

    def fetch_one(self, symbol: str) -> pd.DataFrame:
        error = None
        for attempt in range(self.retries):
            try:
                raw = self.downloader(symbol)
                if raw is None or raw.empty:
                    raise SourceError("empty response")
                dates = pd.DatetimeIndex(raw.index)
                if dates.tz is not None:
                    dates = dates.tz_localize(None)
                out = pd.DataFrame({
                    "symbol": symbol, "date": dates.normalize(),
                    "close": raw["Adj Close"].to_numpy(),
                    "raw_close": raw["Close"].to_numpy(),
                    "volume": raw["Volume"].to_numpy(),
                })
                out.attrs["currency"] = raw.attrs.get("currency")
                return out
            except Exception as exc:  # provider errors vary by version
                error = exc
                time.sleep(self.pause * 2 ** attempt)
        raise SourceError(f"{symbol}: {error}")

    def fetch(self) -> pd.DataFrame:
        frames, failed = [], []
        for symbol in self.symbols:
            try:
                frames.append(self.fetch_one(symbol))
            except SourceError as exc:
                failed.append(str(exc))
        if failed:
            # Never replace a good dataset with a partial one, never fabricate.
            raise SourceError(f"{len(failed)} symbols failed: " + "; ".join(failed[:5]))
        return pd.concat(frames, ignore_index=True)[COLUMNS]


def validate(frame: pd.DataFrame, benchmark: str, today: pd.Timestamp | None = None):
    """Return (clean rows, quality report). Bad rows are dropped and counted."""
    today = today or pd.Timestamp(datetime.now(timezone.utc).date())
    frame = frame.copy()
    incomplete = frame["date"] >= today
    invalid = ~(np.isfinite(frame["close"]) & (frame["close"] > 0))
    frame = frame[~incomplete & ~invalid]
    duplicate = frame.duplicated(["symbol", "date"], keep="last")
    frame = frame[~duplicate].sort_values(["symbol", "date"]).reset_index(drop=True)

    calendar = frame.loc[frame.symbol == benchmark, "date"]
    if calendar.empty:
        raise SourceError(f"benchmark {benchmark} has no data")
    symbols = {}
    for symbol, group in frame.groupby("symbol"):
        expected = calendar[(calendar >= group.date.min()) & (calendar <= group.date.max())]
        symbols[symbol] = {
            "rows": len(group),
            "first": str(group.date.min().date()),
            "last": str(group.date.max().date()),
            "missing_sessions": int((~expected.isin(group.date)).sum()),
            "large_moves": int((group.close.pct_change().abs() > 0.4).sum()),
            "stale": bool((calendar > group.date.max()).sum() > 3),
        }
    report = {
        "dropped_incomplete": int(incomplete.sum()),
        "dropped_invalid": int((invalid & ~incomplete).sum()),
        "dropped_duplicate": int(duplicate.sum()),
        "symbols": symbols,
    }
    return frame, report


def data_hash(frame: pd.DataFrame) -> str:
    text = frame[COLUMNS].to_csv(index=False, float_format="%.8f", date_format="%Y-%m-%d")
    return hashlib.sha256(text.encode()).hexdigest()


def ingest(source, directory: Path, benchmark: str) -> dict:
    """Fetch, validate and store. A failed fetch leaves existing files untouched."""
    frame, report = validate(source.fetch(), benchmark)
    digest = data_hash(frame)
    meta = {
        "source": source.name,
        "synthetic": source.name == "synthetic",
        "ingested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_hash": digest,
        "quality": report,
    }
    snapshots = directory / "snapshots"
    snapshots.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(snapshots / f"{digest[:16]}.parquet", index=False)
    tmp = directory / "meta.json.tmp"
    tmp.write_text(json.dumps(meta, indent=2))
    tmp.replace(directory / "meta.json")
    return meta


def load(directory: Path):
    path = directory / "meta.json"
    if not path.exists():
        raise SourceError(f"no data in {directory}; run ingest first")
    meta = json.loads(path.read_text())
    frame = pd.read_parquet(directory / "snapshots" / f"{meta['data_hash'][:16]}.parquet")
    return frame, meta
