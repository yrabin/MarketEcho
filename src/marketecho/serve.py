"""Local web page and weekly scheduler in one process."""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import facts, page, store, weekly

SGT = timezone(timedelta(hours=8))
RETRY = timedelta(hours=1)
ALLOWED_HOSTS = {"localhost", "127.0.0.1"}


def last_due(now: datetime) -> datetime:
    """Most recent Saturday 10:00 Singapore time at or before `now`."""
    local = now.astimezone(SGT)
    due = (local - timedelta(days=(local.weekday() - 5) % 7)).replace(
        hour=10, minute=0, second=0, microsecond=0)
    return due if due <= local else due - timedelta(days=7)


def should_run(db, now: datetime) -> bool:
    good = db.execute("SELECT MAX(started_at) FROM jobs WHERE ok = 1").fetchone()[0]
    if good and datetime.fromisoformat(good) >= last_due(now):
        return False
    bad = db.execute("SELECT MAX(started_at) FROM jobs WHERE ok = 0").fetchone()[0]
    return not (bad and now - datetime.fromisoformat(bad) < RETRY)


def database(mode: str):
    return store.connect(weekly.data_dir(mode) / "weekly" / "weekly.sqlite")


def scheduler(mode: str):
    while True:
        try:
            if should_run(database(mode), datetime.now(timezone.utc)):
                print(f"run finished: {weekly.run(mode)}", flush=True)
        except Exception as exc:  # already logged in the job table
            print(f"run failed: {exc}", flush=True)
        time.sleep(60)


def current_page(mode: str) -> str:
    db = database(mode)
    job = db.execute("SELECT finished_at, ok, message FROM jobs ORDER BY id DESC LIMIT 1").fetchone()
    status = "No run yet." if not job else (
        f"Last run {job[0][:16].replace('T', ' ')} UTC: {'' if job[1] else 'FAILED, '}{job[2]}.")
    digests = sorted((weekly.data_dir(mode) / "weekly" / "digests").glob("*.json"))
    if not digests:
        return f"<!doctype html><title>MarketEcho</title><p>{page.escape(status)} Reload shortly.</p>"
    checks = store.checks(db)
    changes = {s: facts.since_review(db, s, c["recorded_at"]) for s, c in checks.items()}
    return page.render(json.loads(digests[-1].read_text()), store.reviews(db), status, form=True,
                       checks=checks, changes=changes)


def handler(mode: str):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body="", kind="text/html", headers=()):
            content = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Frame-Options", "DENY")
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(content)

        def local(self) -> bool:
            """Refuse other host names and cross-site form posts."""
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin")
            return (urlsplit(f"//{host}").hostname in ALLOWED_HOSTS
                    and (origin is None or urlsplit(origin).netloc == host))

        def do_GET(self):
            if not self.local():
                return self.reply(403, "forbidden", "text/plain")
            if self.path == "/health":
                database(mode).execute("SELECT 1")
                return self.reply(200, "ok", "text/plain")
            if self.path == "/":
                return self.reply(200, current_page(mode))
            self.reply(404, "not found", "text/plain")

        def do_POST(self):
            if not self.local() or self.path != "/review":
                return self.reply(403, "forbidden", "text/plain")
            length = min(int(self.headers.get("Content-Length") or 0), 4000)
            fields = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode()).items()}
            try:
                decision, view = fields.get("decision", ""), fields.get("view", "")
                as_of, symbol = fields["as_of"], fields["symbol"]
                note, link = fields.get("note", ""), fields.get("link", "").strip()
                valid = ((decision or view) and (not decision or decision in store.DECISIONS)
                         and (not view or view in store.VIEWS)
                         and (not link or link.startswith(("http://", "https://"))))
                if not valid:
                    raise ValueError("nothing valid to record")
                db = database(mode)
                if decision:
                    store.review(db, as_of, symbol, decision, note)
                if view:
                    store.check(db, as_of, symbol, view, note, link)
            except (KeyError, ValueError):
                return self.reply(400, "bad request", "text/plain")
            self.reply(303, headers=[("Location", "/")])

    return Handler


def serve(mode: str, host: str, port: int):
    threading.Thread(target=scheduler, args=(mode,), daemon=True).start()
    print(f"MarketEcho ({mode}) on port {port}", flush=True)
    ThreadingHTTPServer((host, port), handler(mode)).serve_forever()
