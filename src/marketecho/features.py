"""Point-in-time features and forward outcomes on the benchmark calendar."""
from __future__ import annotations

import numpy as np
import pandas as pd

FEATURES = ["mom_1m", "mom_3m", "mom_6m", "mom_12_1", "vol_1m", "vol_3m",
            "drawdown_12m", "trend_200d", "rel_3m"]
HORIZONS = {"1m": 21, "3m": 63, "6m": 126, "12m": 252}


def price_matrix(frame: pd.DataFrame, symbols, benchmark: str) -> pd.DataFrame:
    wide = frame.pivot(index="date", columns="symbol", values="close")
    calendar = wide[benchmark].dropna().index
    return wide.reindex(index=calendar, columns=[s for s in symbols if s in wide])


def month_ends(calendar: pd.DatetimeIndex) -> np.ndarray:
    """Positions of the last session of each completed month."""
    months = calendar.to_period("M")
    return np.flatnonzero(months[:-1] != months[1:])


def build_panel(prices: pd.DataFrame, benchmark: str, fx: pd.Series | None = None):
    """One row per (decision date, symbol): features and forward outcomes."""
    filled = prices.ffill(limit=3)
    daily = filled.pct_change(fill_method=None)
    vol_1m = daily.rolling(21).std() * np.sqrt(252)
    vol_3m = daily.rolling(63).std() * np.sqrt(252)
    high = filled.rolling(252).max()
    average = filled.rolling(200).mean()
    ret_3m = filled / filled.shift(63) - 1
    wide = {
        "mom_1m": filled / filled.shift(21) - 1,
        "mom_3m": ret_3m,
        "mom_6m": filled / filled.shift(126) - 1,
        "mom_12_1": filled.shift(21) / filled.shift(252) - 1,
        "vol_1m": vol_1m,
        "vol_3m": vol_3m,
        "drawdown_12m": filled / high - 1,
        "trend_200d": filled / average - 1,
        "rel_3m": ret_3m.sub(ret_3m[benchmark], axis=0),
    }

    calendar = prices.index
    values = prices.to_numpy(float)
    bench = list(prices.columns).index(benchmark)
    rates = None if fx is None else fx.reindex(calendar).ffill().to_numpy(float)
    rows = []
    for month, i in enumerate(month_ends(calendar)):
        block = pd.DataFrame({name: w.iloc[i] for name, w in wide.items()})
        block = block[prices.iloc[i].notna()].dropna()
        if block.empty:
            continue
        columns = prices.columns.get_indexer(block.index)
        block.insert(0, "symbol", block.index)
        block.insert(0, "month", month)
        block.insert(0, "date", calendar[i])
        entry = i + 1
        for label, h in HORIZONS.items():
            exit_ = entry + h
            out = {k: np.full(len(columns), np.nan) for k in ("ret", "excess", "mae", "mdd", "sgd")}
            if exit_ < len(calendar):
                path = values[entry:exit_ + 1][:, columns]
                out["ret"] = path[-1] / path[0] - 1
                out["excess"] = out["ret"] - (values[exit_, bench] / values[entry, bench] - 1)
                series = pd.DataFrame(path).ffill()
                out["mae"] = np.array(series.min().to_numpy() / path[0] - 1)
                out["mdd"] = np.array((series / series.cummax() - 1).min().to_numpy())
                invalid = np.isnan(out["ret"])
                out["mae"][invalid] = np.nan
                out["mdd"][invalid] = np.nan
                if rates is not None:
                    out["sgd"] = (1 + out["ret"]) * rates[exit_] / rates[entry] - 1
            for key, value in out.items():
                block[f"{key}_{label}"] = value
            block[f"end_{label}"] = calendar[exit_] if exit_ < len(calendar) else pd.NaT
        rows.append(block)
    return pd.concat(rows, ignore_index=True)
