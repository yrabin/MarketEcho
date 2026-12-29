"""Apply the frozen protocol in docs/evaluation_protocol.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import twins
from .features import HORIZONS

MIN_NAMES = 20
COST = 0.002
BLOCK = 12
SAMPLES = 5000
Z10 = 1.2816
PERIODS = {"2008-2016": (2008, 2016), "2017-2020": (2017, 2020), "2021 onward": (2021, 2100)}


def rank_ic(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = pd.Series(a).rank().to_numpy(), pd.Series(b).rank().to_numpy()
    if ra.std() == 0 or rb.std() == 0:
        return np.nan
    return float(np.corrcoef(ra, rb)[0, 1])


def bootstrap_interval(values, level=0.90, block=BLOCK, samples=SAMPLES, seed=7):
    """Moving block bootstrap interval of the mean."""
    values = np.asarray(values, float)
    n = len(values)
    block = min(block, n)
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n - block + 1, (samples, int(np.ceil(n / block))))
    index = (starts[:, :, None] + np.arange(block)).reshape(samples, -1)[:, :n]
    means = values[index].mean(1)
    tail = (1 - level) / 2
    return float(np.quantile(means, tail)), float(np.quantile(means, 1 - tail))


def pinball(actual, forecast, q=0.10):
    error = actual - forecast
    return np.maximum(q * error, (q - 1) * error)


def monthly_table(panel, scores, fake, horizon):
    """Per decision date: each method's rank IC and top-fifth return."""
    data = scores.join(
        panel.sort_values(["date", "symbol"]).reset_index(drop=True)[
            ["mom_12_1", "trend_200d", "vol_3m", f"ret_{horizon}", f"sgd_{horizon}"]],
        on="row")
    data["position"] = np.arange(len(data))
    data = data.dropna(subset=["score", f"ret_{horizon}"])
    rows, placebo = [], []
    for date, group in data.groupby("date"):
        if len(group) < MIN_NAMES:
            continue
        actual = group[f"ret_{horizon}"].to_numpy()
        top = max(1, len(group) // 5)
        base = -Z10 * group["vol_3m"].to_numpy() * np.sqrt(HORIZONS[horizon] / 252)
        row = {"date": date, "names": len(group)}
        for name, column in (("twin", "score"), ("momentum", "mom_12_1"), ("trend", "trend_200d")):
            row[f"ic_{name}"] = rank_ic(group[column].to_numpy(), actual)
            best = group.nlargest(top, column)[f"ret_{horizon}"]
            row[f"top_{name}"] = best.mean() - COST
        row["top_equal_weight"] = actual.mean() - COST
        row["equal_weight_sgd"] = group[f"sgd_{horizon}"].mean() - COST
        row["loss_twin"] = pinball(actual, group["downside"].to_numpy()).mean()
        row["loss_vol"] = pinball(actual, base).mean()
        row["cover_twin"] = (actual < group["downside"].to_numpy()).mean()
        row["cover_vol"] = (actual < base).mean()
        rows.append(row)
        if len(fake):
            placebo.append([rank_ic(run[group["position"]], actual) for run in fake])
    return pd.DataFrame(rows), np.array(placebo)


def summarise(months: pd.DataFrame, placebo: np.ndarray) -> dict:
    difference = months["ic_twin"] - months["ic_momentum"]
    low, high = bootstrap_interval(difference)
    result = {
        "months": len(months),
        "ic_twin": months["ic_twin"].mean(),
        "ic_momentum": months["ic_momentum"].mean(),
        "ic_trend": months["ic_trend"].mean(),
        "twin_minus_momentum": difference.mean(),
        "difference_interval_90": [low, high],
        "twin_interval_90": list(bootstrap_interval(months["ic_twin"])),
    }
    if len(placebo):
        result["placebo_95th"] = float(np.quantile(np.nanmean(placebo, axis=0), 0.95))
    for column in months.columns:
        if column.startswith(("top_", "loss_", "cover_", "equal_weight")):
            result[column] = months[column].mean()
    return result


def ranking_checks(summary: dict) -> dict:
    return {
        "twin IC above zero": summary["ic_twin"] > 0,
        "twins beat momentum": summary["twin_minus_momentum"] > 0,
        "twins beat placebo (95th percentile)": summary["ic_twin"] > summary["placebo_95th"],
    }


def verdict(full: dict, without_2020: dict) -> dict:
    checks = {f"{k} (all dates)": bool(v) for k, v in ranking_checks(full).items()}
    checks |= {f"{k} (without 2020)": bool(v) for k, v in ranking_checks(without_2020).items()}
    ranking = all(checks.values())
    weak = ranking and (full["difference_interval_90"][0] <= 0
                        or without_2020["difference_interval_90"][0] <= 0)
    return {
        "checks": checks,
        "ranking": ("weak pass" if weak else "pass") if ranking else "fail",
        "downside": "pass" if full["loss_twin"] < full["loss_vol"] else "fail",
    }


def run(panel: pd.DataFrame, placebo_runs=twins.PLACEBO_RUNS) -> dict:
    out = {"horizons": {}}
    for horizon in HORIZONS:
        runs = placebo_runs if horizon == "1m" else 0
        scores, fake = twins.score(panel, horizon, placebo_runs=runs)
        if scores.empty:
            continue
        months, placebo = monthly_table(panel, scores, fake, horizon)
        if months.empty:
            continue
        summary = summarise(months, placebo)
        entry = {"all": summary,
                 "first": str(months.date.min().date()), "last": str(months.date.max().date()),
                 "insufficient_rows": int(scores.score.isna().sum()), "periods": {}}
        year = months.date.dt.year
        for name, (start, end) in PERIODS.items():
            mask = ((year >= start) & (year <= end)).to_numpy()
            if mask.any():
                entry["periods"][name] = summarise(months[mask], placebo[mask] if len(placebo) else placebo)
        if horizon == "1m":
            mask = (year != 2020).to_numpy()
            entry["without_2020"] = summarise(months[mask], placebo[mask])
            out["verdict"] = verdict(summary, entry["without_2020"])
        out["horizons"][horizon] = entry
    return out
