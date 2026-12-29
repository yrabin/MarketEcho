"""Command line for the stage 1 study and the stage 2 weekly check."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd

from . import (MODEL_VERSION, data, evaluate, features, ledger, portfolio,
               report, serve, twins, weekly)
from .universe import (BENCHMARK, DEMO_BENCHMARK, DEMO_UNIVERSE, FX_SYMBOL,
                       LIVE_UNIVERSE)


def settings(mode: str):
    root = Path(os.environ.get("MARKETECHO_DATA_DIR", "var")) / mode
    if mode == "demo":
        return root, DEMO_UNIVERSE, DEMO_BENCHMARK, data.SyntheticSource
    return root, LIVE_UNIVERSE, BENCHMARK, data.YahooSource


def prepare(mode: str):
    root, universe, benchmark, _ = settings(mode)
    frame, meta = data.load(root)
    if meta["synthetic"] != (mode == "demo"):
        raise data.SourceError(f"{root} holds the wrong kind of data for {mode} mode")
    prices = features.price_matrix(frame, universe, benchmark)
    fx = frame[frame.symbol == FX_SYMBOL].set_index("date")["close"]
    meta["model"] = MODEL_VERSION
    return root, benchmark, prices, fx, meta


def study(mode: str) -> Path:
    root, benchmark, prices, fx, meta = prepare(mode)
    panel = features.build_panel(prices, benchmark, fx if len(fx) else None)
    results = evaluate.run(panel)
    out = root / "reports"
    out.mkdir(parents=True, exist_ok=True)
    stem = f"study-{meta['data_hash'][:16]}-{MODEL_VERSION}"
    (out / f"{stem}.json").write_text(json.dumps(
        {"data_hash": meta["data_hash"], "model": MODEL_VERSION, **results}, indent=2, default=float))
    path = out / f"{stem}.md"
    path.write_text(report.render(results, meta))
    return path


def record_signals(mode: str) -> int:
    """Log twin and momentum scores for the latest completed month end."""
    root, benchmark, prices, fx, meta = prepare(mode)
    panel = features.build_panel(prices, benchmark)
    latest = panel.date.max()
    after = prices.index[prices.index > latest]
    today = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    late = bool(len(after) and today > after[0])  # recorded after the entry session
    ordered = panel.sort_values(["date", "symbol"]).reset_index(drop=True)
    base = {"model": MODEL_VERSION, "data_hash": meta["data_hash"],
            "synthetic": int(meta["synthetic"]), "decision_date": str(latest.date()),
            "recorded_at": ledger.now(), "late": int(late)}
    rows = []
    for horizon in features.HORIZONS:
        scores, _ = twins.score(panel, horizon, dates=[latest])
        for s in scores.itertuples():
            common = base | {"symbol": s.symbol, "horizon": horizon}
            rows.append(common | {"method": "twin", "score": None if pd.isna(s.score) else float(s.score),
                                  "downside": None if pd.isna(s.downside) else float(s.downside),
                                  "effective_months": int(s.effective_months)})
            rows.append(common | {"method": "momentum", "score": float(ordered.at[s.row, "mom_12_1"]),
                                  "downside": None, "effective_months": None})
    return ledger.record(ledger.connect(root / "ledger.sqlite"), rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="marketecho")
    parser.add_argument("command", choices=["ingest", "study", "record", "mature", "all",
                                            "weekly", "serve", "replay"])
    parser.add_argument("--mode", choices=["demo", "live"],
                        default=os.environ.get("MARKETECHO_MODE", "demo"))
    parser.add_argument("--from", dest="start", default="2020-01-01")
    parser.add_argument("--to", dest="end", default="2020-06-30")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)
    root, _, benchmark, source = settings(args.mode)
    if args.mode == "demo":
        print("DEMO MODE: synthetic data, not market data.")
    try:
        if args.command == "serve":
            serve.serve(args.mode, args.host, args.port)
        if args.command == "weekly":
            print(f"page: {weekly.run(args.mode)}")
        if args.command == "replay":
            print(weekly.replay(args.mode, args.start, args.end))
        if args.command in ("ingest", "all"):
            meta = data.ingest(source(), root, benchmark)
            print(f"ingested {len(meta['quality']['symbols'])} series, hash {meta['data_hash'][:16]}")
        if args.command in ("study", "all"):
            print(f"report: {study(args.mode)}")
        if args.command in ("record", "all"):
            print(f"recorded {record_signals(args.mode)} new signals")
        if args.command in ("mature", "all"):
            _, benchmark, prices, _, _ = prepare(args.mode)
            added = ledger.mature(ledger.connect(root / "ledger.sqlite"), prices, benchmark)
            print(f"added {added} outcomes")
    except (data.SourceError, portfolio.ConfigError, RuntimeError) as exc:
        print(f"ERROR: {exc}")
        return 1
    return 0
