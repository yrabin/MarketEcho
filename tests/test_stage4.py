import json
import threading
from datetime import date, timedelta
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlencode

import pytest

from marketecho import advise, editor, fetch, news, portfolio, serve, settings, store, weekly

TODAY = date(2027, 1, 2)


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETECHO_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MARKETECHO_CONFIG", str(tmp_path / "cfg" / "portfolio.toml"))
    monkeypatch.setenv("MARKETECHO_SETTINGS", str(tmp_path / "cfg" / "settings.toml"))
    for name in ("AI_API_KEY", "SEARCH_API_KEY", "http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


@pytest.fixture
def db(tmp_path):
    return store.connect(tmp_path / "t.sqlite")


def server(handler):
    instance = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=instance.serve_forever, daemon=True).start()
    return instance


def holding(symbol="D05.SI", name="DBS Group"):
    return portfolio.Holding(symbol=symbol, name=name)


def feed(*entries):
    return "<rss><channel>" + "".join(
        f"<item><title>{t}</title><link>{u}</link><description>{d}</description>"
        f"<pubDate>{p}</pubDate></item>" for t, u, d, p in entries) + "</channel></rss>"


LONG = "This is a made-up announcement used only for testing the reader. " * 5


class Pages:
    def __init__(self, pages):
        self.pages = pages

    def get(self, url):
        if url not in self.pages:
            raise fetch.FetchError("site returned 404")
        return self.pages[url]


# --- settings ---

def test_settings_reject_bad_values():
    for raw, word in (
            ({"source": [{"name": "a", "url": "ftp://x"}]}, "url"),
            ({"source": [{"name": "a", "url": "https://x.test", "password": "1"}]}, "password"),
            ({"ai": {"enabled": True, "url": "http://remote.test/v1", "model": "m"}}, "ai.url"),
            ({"ai": {"api_key": "secret"}}, "api_key"),
            ({"ai": {"monthly_limit": -1}}, "monthly_limit")):
        with pytest.raises(portfolio.ConfigError, match=word):
            settings.parse(raw)
    assert settings.parse({}).ai["enabled"] is False


# --- fetching ---

@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254",
                                     "172.17.0.1", "::1", "fd00::1", "0.0.0.0"])
def test_private_addresses_are_refused(address):
    with pytest.raises(fetch.FetchError, match="private"):
        fetch.Fetcher(resolver=lambda h, p: [address]).get("https://news.example.test/")


def test_other_ports_and_schemes_are_refused():
    use = fetch.Fetcher(resolver=lambda h, p: ["93.184.216.34"])
    for url in ("https://example.test:8080/", "file:///etc/passwd"):
        with pytest.raises(fetch.FetchError):
            use.get(url)


def test_redirect_size_and_robots():
    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/loop":
                self.send_response(302)
                self.send_header("Location", "/loop")
                return self.end_headers()
            body = {"/robots.txt": b"User-agent: *\nDisallow: /private", "/big": b"x" * 2_000_001,
                    "/ok": b"hello"}.get(self.path, b"")
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            try:
                self.wfile.write(body)
            except OSError:
                pass

        def log_message(self, *args):
            pass

    site = server(Site)
    base = f"http://127.0.0.1:{site.server_port}"
    use = fetch.Fetcher(allow_private=True)
    try:
        assert use.get(base + "/ok") == "hello"
        for path, word in (("/loop", "redirects"), ("/big", "2 MB"), ("/private", "robots")):
            with pytest.raises(fetch.FetchError, match=word):
                use.get(base + path)
    finally:
        site.shutdown()


# --- reading sources ---

def test_feed_page_and_entity_attack():
    items = news.parse_feed(feed(("A &amp; B", "/x#frag", "<b>text</b>", "Fri, 01 Jan 2027 08:00:00 GMT"),
                                 ("bad", "javascript:alert(1)", "", "")), "https://s.test/feed")
    assert items == [{"url": "https://s.test/x", "title": "A & B", "text": "text", "published": "2027-01-01"}]
    with pytest.raises(fetch.FetchError):
        news.parse_feed('<!DOCTYPE r [<!ENTITY a "aaaa">]><rss>&a;</rss>', "https://s.test")
    page = ("<nav><a href='/menu'>A very long navigation menu link here</a></nav>"
            "<a href='/news/1'>DBS announces a made-up rights issue today</a><a href='/n'>short</a>")
    assert [i["url"] for i in news.parse_page(page, "https://s.test/", "/news/")] == ["https://s.test/news/1"]


def test_collect_matches_dedups_flags_keywords_and_records_failures(db):
    conf = settings.parse({"source": [
        {"name": "general", "url": "https://s.test/feed"},
        {"name": "broken", "url": "https://s.test/none"}]})
    book = portfolio.Portfolio([holding(), holding("O39.SI", "OCBC Bank")], [], "VT", 0.02, "test", TODAY)
    pages = Pages({"https://s.test/feed": feed(
        ("DBS Group announces rights issue", "https://s.test/1", LONG, "2027-01-01"),
        ("Unrelated company news", "https://s.test/2", LONG, "2027-01-01"))})
    for _ in range(2):
        news.collect(db, pages, conf, book, TODAY, "at")
    found = news.items_for(db, "D05.SI", TODAY, 14)
    assert [(i["url"], i["read_now"]) for i in found] == [("https://s.test/1", True)]
    assert news.items_for(db, "O39.SI", TODAY, 14) == []
    assert news.status(db, conf, "D05.SI")["failed"] == ["broken: site returned 404"]


@pytest.mark.parametrize("text", ["proposes a rights issue", "shares halted", "trading suspension",
                                  "to cut its dividend", "DPU reduction expected", "lowers distribution"])
def test_keywords(text):
    assert news.KEYWORDS.search(text)


# --- AI, against a local stand-in service ---

QUOTE = "made-up announcement used only for testing"


class Stand(BaseHTTPRequestHandler):
    seen, reply, usage, code = [], "", {"prompt_tokens": 100, "completion_tokens": 50}, 200

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Stand.seen.append((self.path, self.headers["Authorization"], body))
        if self.path == "/search":
            out = {"results": [
                {"url": "https://allowed.test/a", "title": "DBS item", "content": LONG},
                {"url": "https://blocked.test/b", "title": "spam", "content": LONG}]}
        else:
            out = {"choices": [{"message": {"content": Stand.reply}}], "usage": Stand.usage}
        self.send_response(Stand.code)
        if Stand.code == 302:
            self.send_header("Location", "http://127.0.0.1:1/steal")
        self.end_headers()
        self.wfile.write(json.dumps(out).encode())

    def log_message(self, *args):
        pass


@pytest.fixture
def stand(monkeypatch):
    Stand.seen, Stand.code = [], 200
    Stand.reply = json.dumps({"recommendation": "hold", "next_step": "check", "reasons": [
        {"text": "r", "evidence": 1, "quote": QUOTE, "supports": "hold"}]})
    instance = server(Stand)
    monkeypatch.setenv("AI_API_KEY", "sk-test")
    monkeypatch.setenv("SEARCH_API_KEY", "search-test")
    yield f"http://127.0.0.1:{instance.server_port}"
    instance.shutdown()


def conf_for(base, limit=1.0, search=False):
    return settings.parse({
        "ai": {"enabled": True, "url": base + "/v1", "model": "m", "input_price_per_million": 10.0,
               "output_price_per_million": 20.0, "monthly_limit": limit},
        "search": {"enabled": search, "url": base + "/search", "price_per_search": 0.01,
                   "block": ["blocked.test"]}})


def add_item(db, url="https://news.test/1", title="DBS update", published="2027-01-01"):
    db.execute("INSERT INTO items (symbol, url, title, body, published, first_seen, source) "
               "VALUES ('D05.SI', ?, ?, ?, ?, '2027-01-02', 's')", (url, title, LONG, published))


def run_advice(db, conf, failed=()):
    return advise.advise(db, advise.Service(conf), holding(), list(failed), TODAY, 100.0, "at")


def test_advice_logged_cached_and_charged(db, stand):
    add_item(db)
    conf = conf_for(stand)
    first = run_advice(db, conf)
    assert (first["call"], first["confidence"]) == ("hold", "low")
    spent = advise.month_spend(db, "2027-01")
    assert spent == pytest.approx(100 * 10e-6 + 50 * 20e-6)
    assert run_advice(db, conf)["call"] == "hold"
    assert len(Stand.seen) == 1 and advise.month_spend(db, "2027-01") == spent
    assert db.execute("SELECT COUNT(*) FROM calls").fetchone()[0] == 1
    path, auth, body = Stand.seen[0]
    assert path == "/v1/chat/completions" and auth == "Bearer sk-test" and body["model"] == "m"
    assert advise.past_calls(db, "D05.SI", 110.0)[0]["since"] == pytest.approx(0.1)


def test_only_public_text_and_name_are_sent(db, stand):
    add_item(db)
    private = portfolio.Holding(symbol="D05.SI", name="DBS Group", reason="my secret reason", amount_sgd=12345)
    advise.advise(db, advise.Service(conf_for(stand)), private, [], TODAY, 1.0, "at")
    sent = json.dumps(Stand.seen[0][2])
    assert "secret" not in sent and "12345" not in sent


def test_confidence_rules(db, stand):
    for n, site in enumerate(("a.test", "b.test", "c.test"), 1):
        add_item(db, f"https://{site}/x")
    Stand.reply = json.dumps({"recommendation": "reduce", "reasons": [
        {"evidence": n, "quote": QUOTE, "supports": "reduce"} for n in (1, 2, 3)]})
    assert run_advice(db, conf_for(stand))["confidence"] == "high"
    assert run_advice(db, conf_for(stand), failed=["x: down"])["confidence"] == "medium"


@pytest.mark.parametrize("reply", [
    "not json", '{"recommendation": "buy", "reasons": []}',
    '{"recommendation": "buy", "reasons": [{"evidence": 1, "quote": "words that are nowhere in it at all"}]}',
    '{"recommendation": "buy", "reasons": [{"evidence": 0, "quote": "%s"}]}' % QUOTE,
    '{"recommendation": "buy", "reasons": [{"evidence": 9, "quote": "%s"}]}' % QUOTE,
    '{"recommendation": "sell everything", "reasons": [{"evidence": 1, "quote": "%s"}]}' % QUOTE])
def test_unverified_replies_give_no_call(db, stand, reply):
    add_item(db)
    Stand.reply = reply
    assert run_advice(db, conf_for(stand))["call"] == advise.NONE


def test_limit_key_and_failures(db, stand, monkeypatch):
    add_item(db)
    assert "limit" in run_advice(db, conf_for(stand, limit=0.0))["notes"][0]
    assert Stand.seen == []
    Stand.code = 302  # a redirect must not carry the key elsewhere
    note = run_advice(db, conf_for(stand))["notes"][0]
    assert "failed" in note and "sk-test" not in note and len(Stand.seen) == 1
    assert advise.month_spend(db, "2027-01") > 0  # a failed call stays counted
    monkeypatch.delenv("AI_API_KEY")
    assert "No AI key" in run_advice(db, conf_for(stand))["notes"][0]
    assert len(Stand.seen) == 1


def test_web_search_blocks_sites_and_stays_in_limit(db, stand):
    result = run_advice(db, conf_for(stand, search=True))
    assert [w["url"] for w in result["web"]] == ["https://allowed.test/a"]
    assert result["call"] == "hold"
    assert sum(path == "/search" for path, _, _ in Stand.seen) == 2
    other = store.connect(":memory:")
    result = run_advice(other, conf_for(stand, limit=0.001, search=True))
    assert any("limit" in n for n in result["notes"])


# --- editing files ---

PORTFOLIO = '''# keep this comment
index = "VT"
triggers = [
  'SPY drawdown above 10 "core"',  # why
]
cash = { rate_percent = 2.0, source = "test", date = 2027-01-01 }

[[holding]]
symbol = "SPY"   # my core fund
name = "S&P 500"
kind = "etf"
'''


def form(**values):
    return {"original": "", "symbol": "QQQ", "name": "Nasdaq", "kind": "etf", "amount_sgd": "5,000",
            "triggers": 'drawdown above 15 "tech"', "dates": "2027-02-01 results full year",
            "gearing": "", "interest_cover": ""} | values


def config(tmp_path, text=PORTFOLIO):
    made = editor.Config("live", "portfolio", tmp_path / "backups")
    made.path.parent.mkdir(parents=True, exist_ok=True)
    made.path.write_text(text)
    return made


def test_add_edit_remove_keeps_comments_and_undo(tmp_path):
    cfg = config(tmp_path)
    cfg.save(editor.holding_change(form()), cfg.version())
    text = cfg.path.read_text()
    assert "# keep this comment" in text and "# my core fund" in text
    book = portfolio.load("live")
    assert [h.symbol for h in book.holdings] == ["SPY", "QQQ"]
    assert book.holdings[1].amount_sgd == 5000 and book.holdings[1].dates[0]["label"] == "full year"
    assert len(book.triggers) == 2
    cfg.save(editor.holding_change(form(original="QQQ", symbol="QQQM", name="Nasdaq mini")), cfg.version())
    assert {t.symbol for t in portfolio.load("live").triggers} == {"SPY", "QQQM"}
    cfg.save(editor.remove_holding("QQQM"), cfg.version())
    assert {t.symbol for t in portfolio.load("live").triggers} == {"SPY"}
    for _ in range(3):
        cfg.undo(cfg.version())
    assert cfg.path.read_text() == PORTFOLIO


def test_bad_or_stale_saves_change_nothing(tmp_path):
    cfg = config(tmp_path)
    version = cfg.version()
    for bad in (form(symbol="SPY"), form(amount_sgd="lots"), form(triggers="price sideways 1"),
                form(dates="soon results"), form(announcements="javascript:x")):
        with pytest.raises(portfolio.ConfigError):
            cfg.save(editor.holding_change(bad), version)
    cfg.path.write_text(PORTFOLIO + "\n# changed elsewhere\n")
    with pytest.raises(portfolio.ConfigError, match="changed since"):
        cfg.save(editor.holding_change(form()), version)
    assert cfg.history() == []


def test_first_investment_without_a_file(tmp_path):
    cfg = editor.Config("live", "portfolio", tmp_path / "backups")
    cfg.save(editor.holding_change(form()), cfg.version())
    assert [h.symbol for h in portfolio.load("live").holdings] == ["QQQ"]


def test_first_save_creates_file_and_undo_removes_it(tmp_path):
    cfg = editor.Config("live", "settings", tmp_path / "backups")
    cfg.save(editor.source_change({"name": "n", "url": "https://s.test/f", "holdings": "d05.si, *",
                                   "enabled": "on"}), cfg.version())
    assert settings.load("live").sources[0].holdings == ["D05.SI", "*"]
    ai = {"enabled": "on", "url": "https://ai.test/v1", "model": "m", "monthly_limit": "5"}
    with pytest.raises(portfolio.ConfigError, match="price"):
        cfg.save(editor.section_change("ai", ai), cfg.version())
    cfg.save(editor.section_change("ai", ai | {"input_price_per_million": "1",
                                               "output_price_per_million": "2"}), cfg.version())
    assert settings.load("live").ai["monthly_limit"] == 5
    cfg.undo(cfg.version())
    cfg.undo(cfg.version())
    assert not cfg.path.exists()


# --- the whole demo, through the web pages ---

def test_demo_end_to_end(tmp_path):
    handler = serve.handler("demo", token="t", refresh=lambda: None)
    app = server(handler)

    def call(method, path, fields=None, token="t", origin=None):
        connection = HTTPConnection("127.0.0.1", app.server_port)
        headers = {"Origin": origin} if origin else {}
        body = None
        if fields is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            body = urlencode({"token": token} | fields)
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        return response.status, response.read().decode()

    try:
        weekly.run("demo")
        status, page_text = call("GET", "/")
        assert status == 200 and "AI recommendation" in page_text and "REDUCE" in page_text
        assert "Read now" in page_text and "made-up" in page_text
        version = editor.Config("demo", "portfolio", tmp_path / "x").version()
        add = form(symbol="SYN09", name="New name", triggers="", dates="") | {"version": version}
        assert call("POST", "/edit/save", add, token="wrong")[0] == 403
        assert call("POST", "/edit/save", add, origin="http://evil.test")[0] == 403
        assert call("POST", "/edit/save", add | {"symbol": "NOPE"})[0] == 400
        assert call("POST", "/edit/save", add)[0] == 303
        assert "SYN09" in call("GET", "/edit")[1]
        weekly.run("demo")
        assert "New name" in call("GET", "/")[1]
        assert "Demo announcements" in call("GET", "/settings")[1]
        status, tested = call("POST", "/settings/test", {"original": "Demo announcements"})
        assert status == 200 and "rights issue" in tested
        assert "SYN0" in call("GET", "/blind")[1]
        assert call("POST", "/blind", {"call_id": "1", "choice": "hold"})[0] == 303
        assert "of 1" in call("GET", "/blind")[1]
        assert call("POST", "/mark", {"symbol": "SYN02", "kind": "wrong", "ref": "reduce"})[0] == 303
        assert "marked this kind of call as wrong" in call("GET", "/")[1]
    finally:
        app.shutdown()


def test_live_mode_run_with_mock_data(tmp_path, stand):
    """Live code path: mock prices and pages, the real request code against a local AI stand-in."""
    from marketecho import data

    frame = data.SyntheticSource().fetch()

    def prices(symbol):
        return frame[frame.symbol == "SYN01"].assign(symbol=symbol), "USD"

    config(tmp_path)
    settings.path_for("live").write_text(
        '[[source]]\nname = "s"\nurl = "https://s.test/feed"\n\n[ai]\nenabled = true\n'
        f'url = "{stand}/v1"\nmodel = "m"\nmonthly_limit = 1.0\n'
        'input_price_per_million = 1.0\noutput_price_per_million = 2.0\n')
    today = date.today()
    pages = Pages({"https://s.test/feed": feed(("SPY notice", "https://s.test/1", LONG, today.isoformat()))})
    out = weekly.run("live", fetch=prices, client=False, reader=pages)
    assert "AI recommendation: <b>HOLD</b>" in out.read_text()
    assert len(Stand.seen) == 1


def test_change_during_a_run_is_not_lost():
    started, release, runs = threading.Event(), threading.Event(), []

    def job():
        runs.append(1)
        started.set()
        release.wait(5)

    refresh = serve.Refresher(job)
    refresh()
    assert started.wait(5)
    refresh()
    refresh()
    worker = refresh.thread
    release.set()
    worker.join(5)
    assert len(runs) == 2 and refresh.thread is None


def test_editing_the_sample_file_keeps_its_comments(tmp_path):
    from pathlib import Path

    sample = (Path(__file__).parents[1] / "config" / "portfolio.example.toml").read_text()
    cfg = config(tmp_path, sample)
    cfg.save(editor.holding_change(form(symbol="AAPL", name="Apple", kind="stock")), cfg.version())
    text = cfg.path.read_text()
    assert all(line in text for line in sample.splitlines() if line.lstrip().startswith("#"))
    assert "AAPL" in [h.symbol for h in portfolio.load("live").holdings]


def test_unwritable_folder_gives_a_message_and_no_undo_entry(tmp_path, monkeypatch):
    cfg = config(tmp_path)

    def refuse(*args, **kwargs):
        raise PermissionError

    monkeypatch.setattr(type(cfg.path), "replace", refuse)
    with pytest.raises(portfolio.ConfigError, match="could not write"):
        cfg.save(editor.holding_change(form()), cfg.version())
    assert cfg.history() == [] and cfg.path.read_text() == PORTFOLIO
