"""3-month downside estimate in SGD, and its test (docs/stage2_protocol.md)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .evaluate import bootstrap_interval
from .features import month_ends
from .universe import BROAD, COUNTRY, METALS, SECTOR

H = 63
WINDOW = 63
TARGET = 0.90
WARMUP_MONTHS = 36
BAND = (0.07, 0.13)
MIN_HISTORY = 504
GROUPS = {s: g for g, names in (("broad", BROAD), ("sector", SECTOR),
                                ("country", COUNTRY), ("metals", METALS)) for s in names}


def sigma(series: pd.Series | pd.DataFrame):
    """Daily volatility of log returns over the last WINDOW sessions."""
    return np.log(series).diff().rolling(WINDOW).std()


def loss_from(z: float, daily_sigma: float) -> float:
    return float(1 - np.exp(-z * daily_sigma * np.sqrt(H)))


def outcome_table(prices_sgd: pd.DataFrame) -> pd.DataFrame:
    """One row per (month end, instrument): sigma, forward return, scaled loss u."""
    filled = prices_sgd.ffill(limit=3)
    vol = sigma(filled)
    calendar = prices_sgd.index
    rows = []
    for i in month_ends(calendar):
        if i + 1 + H >= len(calendar):
            break
        r = filled.iloc[i + 1 + H] / filled.iloc[i + 1] - 1
        block = pd.DataFrame({"sigma": vol.iloc[i], "ret": r}).dropna()
        block = block[block.sigma > 0]
        block["u"] = -np.log1p(block.ret) / (block.sigma * np.sqrt(H))
        rows.append(block.assign(date=calendar[i], end=calendar[i + 1 + H])
                    .rename_axis("symbol").reset_index())
    return pd.concat(rows, ignore_index=True)


def z_at(table: pd.DataFrame, date) -> float | None:
    """z from outcomes that ended before `date`, after the warm-up."""
    done = table[table.end < date]
    if done.date.nunique() < WARMUP_MONTHS:
        return None
    return float(done.u.quantile(TARGET))


def run_test(prices_sgd: pd.DataFrame) -> dict:
    table = outcome_table(prices_sgd)
    scored = []
    for date, block in table.groupby("date"):
        z = z_at(table, date)
        if z is None:
            continue
        threshold = -(1 - np.exp(-z * block.sigma * np.sqrt(H)))
        scored.append(block.assign(z=z, breach=block.ret < threshold))
    out = pd.concat(scored, ignore_index=True)
    by_month = out.groupby("date").breach.mean()
    pooled = float(out.breach.mean())
    return {
        "breach_rate": pooled,
        "pass": bool(BAND[0] <= pooled <= BAND[1]),
        "band": list(BAND),
        "monthly_mean_interval_90": list(bootstrap_interval(by_month.to_numpy())),
        "outcomes": len(out), "months": len(by_month),
        "first": str(out.date.min().date()), "last": str(out.date.max().date()),
        "by_year": {str(k): float(v) for k, v in out.groupby(out.date.dt.year).breach.mean().items()},
        "by_group": {k: float(v) for k, v in
                     out.groupby(out.symbol.map(GROUPS).fillna("other")).breach.mean().items()},
    }
