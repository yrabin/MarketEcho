import json
import sqlite3
import threading
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from urllib.parse import urlencode

import numpy as np
import pandas as pd
import pytest

from marketecho import data, page, portfolio, risk, serve, store, weekly


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETECHO_DATA_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture(scope="module")
def synthetic():
    return data.SyntheticSource().fetch()


def fetcher(frame):
    def fetch(symbol):
        part = frame[frame.symbol == symbol]
        if part.empty:
            raise data.SourceError(symbol)
        return part.copy(), "USD"
    return fetch


def digest_of(path):
    return json.loads(path.with_suffix(".json").read_text())


def test_trigger_grammar_and_config_checks():
    t = portfolio.parse_trigger('D05.SI drawdown above 15 "why"')
    assert (t.symbol, t.kind, t.side, t.level, t.note) == ("D05.SI", "drawdown", "above", 15, "why")
    assert t.met(price=1, drawdown_pct=16) and not t.met(price=99, drawdown_pct=15)
    with pytest.raises(portfolio.ConfigError):
        portfolio.parse_trigger("D05.SI falls 15")
    with pytest.raises(portfolio.ConfigError):
        portfolio.parse(portfolio.DEMO | {"triggers": ["ZZZ price above 1"]})


def test_example_config_is_valid(monkeypatch):
    monkeypatch.setenv("MARKETECHO_CONFIG", "config/portfolio.example.toml")
    assert len(portfolio.load("live").holdings) == 8


def test_live_mode_without_config_fails_clearly(monkeypatch, tmp_path):
    monkeypatch.setenv("MARKETECHO_CONFIG", str(tmp_path / "none.toml"))
    with pytest.raises(portfolio.ConfigError):
        portfolio.load("live")


def test_trigger_fires_once_and_rearms():
    db = store.connect(":memory:")
    seen = [store.crossed(db, f"2020-01-{day:02d}", "k", active)
            for day, active in ((3, True), (10, True), (17, False), (24, True))]
    assert seen == [True, False, False, True]
    assert store.crossed(db, "2020-01-24", "k", True)  # rerun of a week gives the same answer


def test_same_data_gives_same_page_without_duplicates(synthetic):
    first = weekly.run("demo", fetcher(synthetic))
    html = first.read_text()
    assert weekly.run("demo", fetcher(synthetic)).read_text() == html
    db = store.connect(first.parents[1] / "weekly.sqlite")
    assert db.execute("SELECT COUNT(*) FROM flags").fetchone()[0] == len(digest_of(first)["flags"])
    assert any(f["kind"] == "trigger" and f["symbol"] == "SYN01" for f in digest_of(first)["flags"])
    for word in ("score", "rank", "upside"):
        assert word not in html.lower()


def test_page_figures_match_hand_calculation(synthetic):
    digest = digest_of(weekly.run("demo", fetcher(synthetic)))
    close = synthetic[synthetic.symbol == "SYN01"].set_index("date").close
    fx = synthetic[synthetic.symbol == "SGD=X"].set_index("date").close
    sgd = close * fx
    item = digest["names"][0]
    assert item["past_year"] == pytest.approx(sgd.iloc[-1] / sgd.iloc[-253] - 1)
    assert item["worst"] == pytest.approx(min(sgd.iloc[i] / sgd.iloc[i - 63] - 1
                                              for i in range(63, len(sgd))))
    assert item["share"] == pytest.approx(8000 / 12000)


def clean_data_flags(digest):
    return [f for f in digest["flags"] if f["kind"] == "data"]


@pytest.mark.parametrize("fault, word", [
    ("split", "revised"), ("restatement", "revised"), ("dividend_applied_to_price", "revised"),
    ("gap", "missing"), ("stale", "stale"), ("failed", "failed")])
def test_injected_faults_are_flagged_and_clean_data_is_not(synthetic, fault, word):
    assert clean_data_flags(digest_of(weekly.run("demo", fetcher(synthetic)))) == []
    bad = synthetic.copy()
    own = bad.symbol == "SYN01"
    if fault == "split":
        bad.loc[own, ["close", "raw_close"]] /= 2
    elif fault == "restatement":
        bad.loc[own & (bad.date == "2025-06-30"), ["close", "raw_close"]] *= 1.02
    elif fault == "dividend_applied_to_price":
        bad.loc[own & (bad.date < "2025-06-01"), ["close", "raw_close"]] *= 0.98
    elif fault == "gap":
        bad = bad[~(own & (bad.date == "2025-12-15"))]
    elif fault == "stale":
        bad = bad[~(own & (bad.date > "2025-12-20"))]

    def fetch(symbol):
        if fault == "failed" and symbol == "SYN01":
            raise TimeoutError("timed out")
        return fetcher(bad)(symbol)

    digest = digest_of(weekly.run("demo", fetch))
    messages = [f["message"].lower() for f in clean_data_flags(digest) if f["symbol"] == "SYN01"]
    assert any(word in m for m in messages)
    assert digest["names"][0]["price"] > 0  # last good data is still shown


def test_normal_dividend_is_not_a_fault(synthetic):
    weekly.run("demo", fetcher(synthetic))
    paid = synthetic.copy()
    paid.loc[(paid.symbol == "SYN01") & (paid.date < "2025-06-01"), "close"] *= 0.98
    assert clean_data_flags(digest_of(weekly.run("demo", fetcher(paid)))) == []


def test_estimate_needs_history_and_uses_no_future(synthetic):
    prices = synthetic.pivot(index="date", columns="symbol", values="close")[[f"SYN{i:02d}" for i in range(10)]]
    table = risk.outcome_table(prices)
    date = prices.index[2000]
    series = prices.SYN01
    a = weekly.estimate(series, table, date, True)
    changed = prices.copy()
    changed.loc[changed.index > date] *= np.linspace(0.3, 3, (changed.index > date).sum())[:, None]
    assert weekly.estimate(changed.SYN01, risk.outcome_table(changed), date, True) == pytest.approx(a)
    assert weekly.estimate(series.iloc[-400:], table, series.index[-1], True) is None
    assert 0 < weekly.estimate(series, table, date, False) < 1


def test_replay_lists_flags(synthetic):
    weekly.run("demo", fetcher(synthetic))
    text = weekly.replay("demo", "2025-01-01", "2025-03-31")
    assert "weeks" in text and "SYN01" in text


def test_schedule_is_saturday_10am_singapore():
    now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    assert serve.last_due(now).isoformat() == "2026-12-26T10:00:00+08:00"
    before = datetime(2026, 12, 26, 1, 59, tzinfo=timezone.utc)
    assert serve.last_due(before).isoformat() == "2026-12-19T10:00:00+08:00"
    db = store.connect(":memory:")
    assert serve.should_run(db, now)
    store.job(db, "2026-12-27T00:00:00+00:00", True, "x", "ok")
    assert not serve.should_run(db, now)


def test_log_is_append_only():
    db = store.connect(":memory:")
    store.review(db, "2020-01-03", "A", "keep", "")
    with pytest.raises(ValueError):
        store.review(db, "2020-01-03", "A", "buy more", "")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM reviews")


def test_web_page_health_review_and_cross_site_refusal(synthetic):
    weekly.run("demo", fetcher(synthetic))
    server = ThreadingHTTPServer(("127.0.0.1", 0), serve.handler("demo", token="t", refresh=lambda: None))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(method, path, body=None, headers={}):
        connection = HTTPConnection("127.0.0.1", server.server_port)
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        return response.status, response.read().decode()

    form = urlencode({"token": "t", "symbol": "SYN01", "as_of": "2025-12-31", "decision": "did nothing",
                      "note": "<script>x</script>"})
    assert call("GET", "/health")[0] == 200
    assert call("GET", "/", headers={"Host": "evil.example"})[0] == 403
    assert call("POST", "/review", form, {"Origin": "http://evil.example"})[0] == 403
    assert call("POST", "/review", form)[0] == 303
    status, body = call("GET", "/")
    assert status == 200 and "Last review: did nothing" in body and "<script>" not in body
    server.shutdown()


def test_continuing_fall_stays_visible(synthetic):
    book = portfolio.parse(portfolio.DEMO)
    frame = synthetic.copy()
    hit = (frame.symbol == "SYN01") & (frame.date > "2025-11-14")
    frame.loc[hit, ["close", "raw_close"]] *= 0.5
    db = store.connect(":memory:")
    first, second = (weekly.evaluate("demo", book, frame, dict.fromkeys(frame.symbol, "USD"),
                                     [], [], db, pd.Timestamp(day))
                     for day in ("2025-11-21", "2025-11-28"))
    assert any(f["kind"] == "fall" and f["symbol"] == "SYN01" for f in first["flags"])
    assert not any(f["kind"] == "fall" and f["symbol"] == "SYN01" for f in second["flags"])
    assert any("Still down" in n for n in second["names"][0]["notes"])
