"""Append-only signal log. Signals and outcomes can never be edited or deleted."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .features import HORIZONS

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY,
    model TEXT NOT NULL, data_hash TEXT NOT NULL, synthetic INTEGER NOT NULL,
    decision_date TEXT NOT NULL, symbol TEXT NOT NULL, horizon TEXT NOT NULL,
    method TEXT NOT NULL, score REAL, downside REAL, effective_months INTEGER,
    recorded_at TEXT NOT NULL, late INTEGER NOT NULL,
    UNIQUE (model, decision_date, symbol, horizon, method)
);
CREATE TABLE IF NOT EXISTS outcomes (
    signal_id INTEGER PRIMARY KEY REFERENCES signals(id),
    entry_date TEXT NOT NULL, exit_date TEXT NOT NULL,
    total_return REAL NOT NULL, excess_return REAL NOT NULL, recorded_at TEXT NOT NULL
);
"""
TRIGGERS = "".join(
    f"CREATE TRIGGER IF NOT EXISTS {t}_no_{a} BEFORE {a.upper()} ON {t} "
    f"BEGIN SELECT RAISE(ABORT, '{t} is append-only'); END;\n"
    for t in ("signals", "outcomes") for a in ("update", "delete"))


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.executescript(SCHEMA + TRIGGERS)
    return db


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record(db, rows: list[dict]) -> int:
    """Insert new signals; existing ones are left exactly as first recorded."""
    before = db.total_changes
    with db:
        db.executemany(
            "INSERT OR IGNORE INTO signals (model, data_hash, synthetic, decision_date,"
            " symbol, horizon, method, score, downside, effective_months, recorded_at, late)"
            " VALUES (:model, :data_hash, :synthetic, :decision_date, :symbol, :horizon,"
            " :method, :score, :downside, :effective_months, :recorded_at, :late)", rows)
    return db.total_changes - before


def mature(db, prices: pd.DataFrame, benchmark: str) -> int:
    """Add outcomes for signals whose horizon has passed."""
    calendar = prices.index
    pending = db.execute(
        "SELECT id, decision_date, symbol, horizon FROM signals "
        "WHERE id NOT IN (SELECT signal_id FROM outcomes)").fetchall()
    done = []
    for signal_id, date, symbol, horizon in pending:
        entry = calendar.searchsorted(pd.Timestamp(date), side="right")
        exit_ = entry + HORIZONS[horizon]
        if exit_ >= len(calendar) or symbol not in prices:
            continue
        a, b = calendar[entry], calendar[exit_]
        ret = prices.at[b, symbol] / prices.at[a, symbol] - 1
        if pd.isna(ret):
            continue
        excess = ret - (prices.at[b, benchmark] / prices.at[a, benchmark] - 1)
        done.append((signal_id, str(a.date()), str(b.date()), float(ret), float(excess), now()))
    with db:
        db.executemany("INSERT INTO outcomes VALUES (?, ?, ?, ?, ?, ?)", done)
    return len(done)
