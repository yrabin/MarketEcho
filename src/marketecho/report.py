"""Markdown study report."""
from __future__ import annotations


def pct(value):
    return "n/a" if value != value else f"{value * 100:.2f}%"


def num(value):
    return f"{value:+.3f}"


def render(results: dict, meta: dict) -> str:
    lines = ["# MarketEcho stage 1 study report", ""]
    if meta["synthetic"]:
        lines += ["> **SYNTHETIC DEMO DATA. These numbers say nothing about real markets.**", ""]
    quality = meta["quality"]
    lines += [
        f"- Source: {meta['source']}; ingested {meta['ingested_at']}",
        f"- Data hash: `{meta['data_hash'][:16]}`; model `{meta['model']}`",
        f"- Series: {len(quality['symbols'])}; rows dropped: {quality['dropped_invalid']} invalid, "
        f"{quality['dropped_duplicate']} duplicate, {quality['dropped_incomplete']} incomplete",
        "",
    ]
    if "verdict" not in results:
        return "\n".join(lines + ["Not enough history to evaluate the 1-month horizon.", ""])
    verdict = results["verdict"]
    lines += ["## Verdict (1 month)", "",
              f"- **Ranking: {verdict['ranking'].upper()}**",
              f"- **Downside estimate: {verdict['downside'].upper()}**", "",
              "| Check | Met |", "|---|---|"]
    lines += [f"| {k} | {'yes' if v else 'no'} |" for k, v in verdict["checks"].items()]
    lines += ["", "## Rank IC (0 means no skill)", "",
              "| Horizon | Sample | Months | Twins | Momentum | Trend | Twins - momentum (90% interval) |",
              "|---|---|---|---|---|---|---|"]
    for horizon, entry in results["horizons"].items():
        samples = [("all", entry["all"])]
        if "without_2020" in entry:
            samples.append(("without 2020", entry["without_2020"]))
        samples += list(entry["periods"].items())
        for name, s in samples:
            low, high = s["difference_interval_90"]
            lines.append(
                f"| {horizon} | {name} | {s['months']} | {num(s['ic_twin'])} | {num(s['ic_momentum'])} "
                f"| {num(s['ic_trend'])} | {num(s['twin_minus_momentum'])} ({num(low)} to {num(high)}) |")
    one = results["horizons"]["1m"]
    lines += ["", f"Placebo 95th percentile (1 month, all dates): {num(one['all']['placebo_95th'])}. "
              f"Evaluated {one['first']} to {one['last']}.", "",
              "## Average return per holding period, top fifth after 0.20% cost", "",
              "Intervals overlap for horizons above 1 month, so do not compound these.", "",
              "| Horizon | Twins | Momentum | Trend | All ETFs | All ETFs in SGD |", "|---|---|---|---|---|---|"]
    for horizon, entry in results["horizons"].items():
        s = entry["all"]
        lines.append(f"| {horizon} | {pct(s['top_twin'])} | {pct(s['top_momentum'])} | {pct(s['top_trend'])} "
                     f"| {pct(s['top_equal_weight'])} | {pct(s['equal_weight_sgd'])} |")
    lines += ["", "## Downside estimate (10th percentile)", "",
              "A good estimate is breached about 10% of the time; lower loss is better.", "",
              "| Horizon | Twin loss | Volatility loss | Twin breached | Volatility breached |",
              "|---|---|---|---|---|"]
    for horizon, entry in results["horizons"].items():
        s = entry["all"]
        lines.append(f"| {horizon} | {s['loss_twin']:.5f} | {s['loss_vol']:.5f} "
                     f"| {pct(s['cover_twin'])} | {pct(s['cover_vol'])} |")
    lines += ["", "## Limitations", "",
              "- The ETF list was chosen today, so closed funds are missing (survivorship bias).",
              "- ETFs move together and are not independent observations.",
              "- A 1-month result says nothing about other horizons.",
              "- Results say nothing about single stocks, REITs or crypto.",
              "- Past results are not forecasts. This is not investment advice.", ""]
    return "\n".join(lines)
