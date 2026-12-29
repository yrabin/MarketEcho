"""Nearest historical twins, using only outcomes closed before the decision date."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .features import FEATURES, HORIZONS

K = 100
PER_MONTH = 5
MIN_MONTHS = 30
PLACEBO_RUNS = 200
MONTHS_APART = {"1m": 1, "3m": 3, "6m": 6, "12m": 12}


def select(distance, months, symbols, spacing, k=K, per_month=PER_MONTH):
    """Greedy nearest rows with a cap per month and spacing per symbol."""
    chosen, used_month, used_symbol = [], {}, {}
    for j in np.argsort(distance, kind="stable"):
        month, symbol = months[j], symbols[j]
        if used_month.get(month, 0) >= per_month:
            continue
        taken = used_symbol.setdefault(symbol, [])
        if any(abs(month - other) < spacing for other in taken):
            continue
        chosen.append(j)
        taken.append(month)
        used_month[month] = used_month.get(month, 0) + 1
        if len(chosen) == k:
            break
    return np.array(chosen, dtype=int)


def score(panel: pd.DataFrame, horizon: str, dates=None, placebo_runs=0, seed=7):
    """Twin score and downside for each row. Returns (scores, placebo scores).

    Placebo scores have shape (runs, len(scores)) and line up with the rows.
    """
    panel = panel.sort_values(["date", "symbol"]).reset_index(drop=True)
    features = panel[FEATURES].to_numpy(float)
    months = panel["month"].to_numpy()
    symbols = panel["symbol"].to_numpy()
    all_dates = panel["date"].to_numpy()
    excess = panel[f"excess_{horizon}"].to_numpy(float)
    total = panel[f"ret_{horizon}"].to_numpy(float)
    ends = panel[f"end_{horizon}"].to_numpy()
    rng = np.random.default_rng(seed)
    results, placebo = [], []

    wanted = np.unique(all_dates) if dates is None else np.array(dates, dtype=all_dates.dtype)
    for date in wanted:
        targets = np.flatnonzero(all_dates == date)
        pool = np.flatnonzero((ends < date) & ~np.isnan(excess) & ~np.isnan(total))
        if len(np.unique(months[pool])) < MIN_MONTHS:
            continue
        seen = features[all_dates <= date]
        mean, std = seen.mean(0), seen.std(0)
        std[std == 0] = 1
        z_pool = np.clip((features[pool] - mean) / std, -4, 4)
        for t in targets:
            z = np.clip((features[t] - mean) / std, -4, 4)
            distance = ((z_pool - z) ** 2).sum(1)
            picks = pool[select(distance, months[pool], symbols[pool], MONTHS_APART[horizon])]
            effective = len(np.unique(months[picks]))
            enough = effective >= MIN_MONTHS
            results.append({
                "row": t, "date": panel.at[t, "date"], "symbol": symbols[t],
                "horizon": horizon, "twins": len(picks), "effective_months": effective,
                "score": excess[picks].mean() if enough else np.nan,
                "downside": np.quantile(total[picks], 0.10) if enough else np.nan,
                "win_rate": (total[picks] > 0).mean() if enough else np.nan,
                "median": np.median(total[picks]) if enough else np.nan,
            })
        if placebo_runs:
            draws = rng.integers(0, len(pool), (placebo_runs, len(targets), K))
            placebo.append(excess[pool][draws].mean(2))

    out = pd.DataFrame(results)
    fake = np.concatenate(placebo, axis=1) if placebo else np.empty((0, len(out)))
    return out, fake
