"""Append-only records for the weekly check."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, finished_at TEXT NOT NULL,
    ok INTEGER NOT NULL, as_of TEXT, message TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS states (
    as_of TEXT NOT NULL, key TEXT NOT NULL, active INTEGER NOT NULL, UNIQUE (as_of, key));
CREATE TABLE IF NOT EXISTS flags (
    as_of TEXT NOT NULL, symbol TEXT NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL,
    message TEXT NOT NULL, UNIQUE (as_of, key));
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY, recorded_at TEXT NOT NULL, as_of TEXT NOT NULL,
    symbol TEXT NOT NULL, decision TEXT NOT NULL, note TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS checks (
    id INTEGER PRIMARY KEY, recorded_at TEXT NOT NULL, as_of TEXT NOT NULL,
    symbol TEXT NOT NULL, view TEXT NOT NULL, note TEXT NOT NULL, link TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY, fetched_at TEXT NOT NULL, symbol TEXT NOT NULL,
    source TEXT NOT NULL, field TEXT NOT NULL, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL,
    body TEXT NOT NULL, published TEXT, first_seen TEXT NOT NULL, source TEXT NOT NULL,
    UNIQUE (symbol, url));
CREATE TABLE IF NOT EXISTS reads (
    id INTEGER PRIMARY KEY, at TEXT NOT NULL, source TEXT NOT NULL, problem TEXT NOT NULL,
    found INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS spend (
    id INTEGER PRIMARY KEY, month TEXT NOT NULL, symbol TEXT NOT NULL, kind TEXT NOT NULL,
    cost REAL NOT NULL);
CREATE TABLE IF NOT EXISTS replies (key TEXT PRIMARY KEY, reply TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY, day TEXT NOT NULL, symbol TEXT NOT NULL, model TEXT NOT NULL,
    call TEXT NOT NULL, confidence TEXT NOT NULL, price REAL, evidence TEXT NOT NULL,
    key TEXT NOT NULL, at TEXT NOT NULL, UNIQUE (symbol, key));
CREATE TABLE IF NOT EXISTS marks (
    id INTEGER PRIMARY KEY, at TEXT NOT NULL, symbol TEXT NOT NULL, kind TEXT NOT NULL,
    ref TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS blind (
    call_id INTEGER PRIMARY KEY, at TEXT NOT NULL, choice TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS source_runs (
    id INTEGER PRIMARY KEY, at TEXT NOT NULL, source TEXT NOT NULL,
    failed TEXT NOT NULL, empty TEXT NOT NULL, succeeded INTEGER NOT NULL);
"""
TRIGGERS = "".join(
    f"CREATE TRIGGER IF NOT EXISTS {t}_no_{a} BEFORE {a.upper()} ON {t} "
    f"BEGIN SELECT RAISE(ABORT, '{t} is append-only'); END;\n"
    for t in ("jobs", "states", "flags", "reviews", "checks", "facts", "source_runs",
              "items", "reads", "spend", "replies", "calls", "marks", "blind") for a in ("update", "delete"))
DECISIONS = ("keep", "change", "exit", "did nothing")
VIEWS = ("no concern", "concern", "unsure")


def connect(path) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30)
    db.executescript(SCHEMA + TRIGGERS)
    return db


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def job(db, started: str, ok: bool, as_of, message: str):
    with db:
        db.execute("INSERT INTO jobs (started_at, finished_at, ok, as_of, message) VALUES (?,?,?,?,?)",
                   (started, now(), int(ok), as_of, message))


def crossed(db, as_of: str, key: str, active: bool) -> bool:
    """Record the condition; True only when it is newly true since an earlier date."""
    before = db.execute("SELECT active FROM states WHERE key = ? AND as_of < ? "
                        "ORDER BY as_of DESC LIMIT 1", (key, as_of)).fetchone()
    with db:
        db.execute("INSERT OR IGNORE INTO states VALUES (?, ?, ?)", (as_of, key, int(active)))
    return active and not (before and before[0])


def flag(db, as_of: str, symbol: str, kind: str, key: str, message: str):
    with db:
        db.execute("INSERT OR IGNORE INTO flags VALUES (?,?,?,?,?)", (as_of, symbol, kind, key, message))


def flags(db, as_of: str) -> list[dict]:
    rows = db.execute("SELECT symbol, kind, message FROM flags WHERE as_of = ? "
                      "ORDER BY kind != 'trigger', symbol, key", (as_of,)).fetchall()
    return [dict(zip(("symbol", "kind", "message"), r)) for r in rows]


def review(db, as_of: str, symbol: str, decision: str, note: str):
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}")
    with db:
        db.execute("INSERT INTO reviews (recorded_at, as_of, symbol, decision, note) VALUES (?,?,?,?,?)",
                   (now(), as_of, symbol, decision, note[:500]))


def reviews(db) -> dict:
    """Latest review per symbol."""
    rows = db.execute("SELECT symbol, decision, note, recorded_at FROM reviews ORDER BY id").fetchall()
    return {r[0]: {"decision": r[1], "note": r[2], "recorded_at": r[3]} for r in rows}


def check(db, as_of: str, symbol: str, view: str, note: str, link: str, at: str | None = None):
    """The user's own view of news and fundamentals. Only the page form writes this."""
    if view not in VIEWS:
        raise ValueError(f"view must be one of {VIEWS}")
    if link and not link.startswith(("http://", "https://")):
        raise ValueError("link must start with http:// or https://")
    with db:
        db.execute("INSERT INTO checks (recorded_at, as_of, symbol, view, note, link) VALUES (?,?,?,?,?,?)",
                   (at or now(), as_of, symbol, view, note[:500], link[:500]))


def checks(db) -> dict:
    """Latest check per symbol."""
    rows = db.execute("SELECT symbol, view, note, link, recorded_at FROM checks ORDER BY id").fetchall()
    return {r[0]: dict(zip(("view", "note", "link", "recorded_at"), r[1:])) for r in rows}


def mark(db, symbol: str, kind: str, ref: str):
    """'read' marks an item; 'wrong' marks a recommendation."""
    if kind not in ("read", "wrong"):
        raise ValueError("unknown mark")
    with db:
        db.execute("INSERT INTO marks (at, symbol, kind, ref) VALUES (?,?,?,?)", (now(), symbol, kind, ref))


def marked(db, kind: str) -> set:
    return {(s, r) for s, r in db.execute("SELECT symbol, ref FROM marks WHERE kind = ?", (kind,))}
