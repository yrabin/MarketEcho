"""Local web pages and weekly scheduler in one process."""
from __future__ import annotations

import json
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import advise, demo, editor, facts, fetch, forms, news, page, portfolio, settings, store, weekly

SGT = timezone(timedelta(hours=8))
RETRY = timedelta(hours=1)
ALLOWED_HOSTS = {"localhost", "127.0.0.1"}
MAX_FORM = 20000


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


def run_once(mode: str):
    try:
        print(f"run finished: {weekly.run(mode)}", flush=True)
    except Exception as exc:  # already logged in the job table
        print(f"run failed: {exc}", flush=True)


def scheduler(mode: str):
    while True:
        try:
            if should_run(database(mode), datetime.now(timezone.utc)):
                run_once(mode)
        except Exception as exc:
            print(f"scheduler: {exc}", flush=True)
        time.sleep(60)


class Refresher:
    """One background run at a time; a request made during a run is served by one more run."""

    def __init__(self, job):
        self.job, self.lock, self.wanted, self.thread = job, threading.Lock(), False, None

    def __call__(self):
        with self.lock:
            self.wanted = True
            if self.thread is None:
                self.thread = threading.Thread(target=self.work, daemon=True)
                self.thread.start()

    def work(self):
        while True:
            with self.lock:
                if not self.wanted:
                    self.thread = None
                    return
                self.wanted = False
            self.job()


def current_page(mode: str, token: str = "") -> str:
    db = database(mode)
    job = db.execute("SELECT finished_at, ok, message FROM jobs ORDER BY id DESC LIMIT 1").fetchone()
    status = "No run yet." if not job else (
        f"Last run {job[0][:16].replace('T', ' ')} UTC: {'' if job[1] else 'FAILED, '}{job[2]}.")
    digests = sorted((weekly.data_dir(mode) / "weekly" / "digests").glob("*.json"))
    if not digests:
        return forms.shell("Weekly check", f"<p>{escape(status)} Reload shortly.</p>")
    checks = store.checks(db)
    changes = {s: facts.since_review(db, s, c["recorded_at"]) for s, c in checks.items()}
    return page.render(json.loads(digests[-1].read_text()), store.reviews(db), status, form=True,
                       checks=checks, changes=changes, token=token,
                       read=store.marked(db, "read"), wrong=store.marked(db, "wrong"))


def configs(mode: str, kind: str):
    return editor.Config(mode, kind, weekly.data_dir(mode) / "backups")


def handler(mode: str, symbols=None, reader=None, refresh=None, token=None):
    """`symbols`, `reader` and `refresh` can be replaced in tests."""
    token = token or secrets.token_hex(16)
    refresh = refresh or Refresher(lambda: run_once(mode))

    def check_symbol(symbol: str):
        fetcher = symbols or weekly.fetcher(mode)
        try:
            part, _ = fetcher(symbol)
            if part.empty:
                raise ValueError("no prices")
        except Exception:
            raise portfolio.ConfigError(f"no price data found for {symbol}; check the symbol") from None

    def settings_view(message="", test=""):
        today = datetime.now(timezone.utc).date()
        return forms.settings_page(configs(mode, "settings"), token, database(mode), today, message, test)

    def test_source(name: str) -> str:
        source = next((s for s in settings.load(mode).sources if s.name == name), None)
        if source is None:
            return "<p class=warn>Save the source first.</p>"
        use = reader or (demo.DemoFetcher() if mode == "demo" else fetch.Fetcher())
        try:
            items = news.read_source(use, source)
        except Exception as exc:
            return f"<p class=warn>Could not read {escape(name)}: {escape(str(exc))}</p>"
        rows = "".join(f"<li>{escape(i['title'])} <span class=muted>{i['published'] or 'date unknown'} "
                       f"{escape(i['url'])}</span></li>" for i in items[:10])
        return f"<p class=warn>{escape(name)}: {len(items)} item(s) read.</p><ul>{rows}</ul>"

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body="", kind="text/html", headers=()):
            content = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")
            self.send_header("Referrer-Policy", "same-origin")
            self.send_header("Cache-Control", "no-store")
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(content)

        def redirect(self, where):
            self.reply(303, headers=[("Location", where)])

        def local(self) -> bool:
            """Refuse other host names and cross-site form posts."""
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin")
            return (urlsplit(f"//{host}").hostname in ALLOWED_HOSTS
                    and (origin is None or urlsplit(origin).netloc == host))

        def do_GET(self):
            if not self.local():
                return self.reply(403, "forbidden", "text/plain")
            try:
                if self.path == "/health":
                    database(mode).execute("SELECT 1")
                    return self.reply(200, "ok", "text/plain")
                if self.path == "/":
                    return self.reply(200, current_page(mode, token))
                if self.path == "/edit":
                    return self.reply(200, forms.edit_page(configs(mode, "portfolio"), token))
                if self.path == "/settings":
                    return self.reply(200, settings_view())
                if self.path == "/blind":
                    return self.reply(200, forms.blind_page(database(mode), token))
            except portfolio.ConfigError as exc:
                return self.reply(200, forms.shell("Problem", "", str(exc)))
            self.reply(404, "not found", "text/plain")

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            if not self.local() or length > MAX_FORM * 4:
                return self.reply(403, "forbidden", "text/plain")
            fields = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode(),
                                                   keep_blank_values=True).items()}
            if not secrets.compare_digest(fields.get("token", ""), token):
                return self.reply(403, "reload the page and try again", "text/plain")
            try:
                self.post(fields)
            except portfolio.ConfigError as exc:
                if self.path.startswith("/edit"):
                    return self.reply(400, forms.edit_page(configs(mode, "portfolio"), token, str(exc)))
                if self.path.startswith("/settings"):
                    return self.reply(400, settings_view(str(exc)))
                return self.reply(400, forms.shell("Problem", "", str(exc)))
            except (KeyError, ValueError):
                return self.reply(400, "bad request", "text/plain")

        def post(self, fields):
            path = self.path
            if path.startswith("/edit/"):
                config = configs(mode, "portfolio")
                version = fields["version"]
                if path == "/edit/save":
                    change = editor.holding_change(fields)
                    symbol = fields["symbol"].strip().upper()
                    if symbol != fields.get("original"):
                        check_symbol(symbol)
                    config.save(change, version)
                elif path == "/edit/remove":
                    if fields.get("confirm") != "on":
                        raise portfolio.ConfigError("tick the box to confirm removing")
                    config.save(editor.remove_holding(fields["original"]), version)
                elif path == "/edit/undo":
                    config.undo(version)
                else:
                    raise KeyError(path)
                refresh()
                return self.redirect("/edit")
            if path.startswith("/settings/"):
                config = configs(mode, "settings")
                if path == "/settings/test":
                    return self.reply(200, settings_view(test=test_source(fields["original"])))
                version = fields["version"]
                if path == "/settings/source":
                    config.save(editor.source_change(fields), version)
                elif path == "/settings/remove":
                    config.save(editor.remove_source(fields["original"]), version)
                elif path in ("/settings/ai", "/settings/search"):
                    config.save(editor.section_change(path.rsplit("/", 1)[1], fields), version)
                elif path == "/settings/undo":
                    config.undo(version)
                else:
                    raise KeyError(path)
                return self.redirect("/settings")
            if path == "/run":
                refresh()
                return self.redirect("/")
            db = database(mode)
            if path == "/mark":
                store.mark(db, fields["symbol"], fields["kind"], fields["ref"])
                return self.redirect("/")
            if path == "/blind":
                if fields["choice"] not in (*advise.CALLS, advise.NONE):
                    raise ValueError("unknown choice")
                with db:
                    db.execute("INSERT OR IGNORE INTO blind VALUES (?, ?, ?)",
                               (int(fields["call_id"]), store.now(), fields["choice"]))
                return self.redirect("/blind")
            if path == "/review":
                decision, view = fields.get("decision", ""), fields.get("view", "")
                as_of, symbol = fields["as_of"], fields["symbol"]
                note, link = fields.get("note", ""), fields.get("link", "").strip()
                valid = ((decision or view) and (not decision or decision in store.DECISIONS)
                         and (not view or view in store.VIEWS)
                         and (not link or link.startswith(("http://", "https://"))))
                if not valid:
                    raise ValueError("nothing valid to record")
                if decision:
                    store.review(db, as_of, symbol, decision, note)
                if view:
                    store.check(db, as_of, symbol, view, note, link)
                return self.redirect("/")
            self.reply(404, "not found", "text/plain")

    return Handler


def serve(mode: str, host: str, port: int):
    threading.Thread(target=scheduler, args=(mode,), daemon=True).start()
    print(f"MarketEcho ({mode}) on port {port}", flush=True)
    ThreadingHTTPServer((host, port), handler(mode)).serve_forever()
