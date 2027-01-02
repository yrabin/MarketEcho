import json
from datetime import date

import pytest

from marketecho import facts, page, portfolio, store, weekly

from test_weekly import digest_of, fetcher, isolated, synthetic  # noqa: F401


def book(**changes):
    return portfolio.parse(portfolio.DEMO | changes)


class Client(facts.DemoFacts):
    def __init__(self, fail=(), empty=()):
        self.calls, self.fail, self.empty = [], set(fail), set(empty)

    def _do(self, source, symbol, *args):
        self.calls.append((source, symbol))
        if source in self.fail:
            raise RuntimeError("429")
        return {} if source in self.empty else getattr(facts.DemoFacts, source)(self, symbol, *args)

    def calendar(self, symbol):
        return self._do("calendar", symbol)

    def dividends(self, symbol, currency):
        return self._do("dividends", symbol, currency)

    def company(self, symbol):
        return self._do("company", symbol)


def collected(client, at="2026-01-01T00:00:00+00:00", db=None, b=None):
    db = db or store.connect(":memory:")
    facts.collect(db, client, b or book(), {f"SYN0{i}": "USD" for i in range(4)}, at, pause=0)
    return db


def test_switched_off_source_is_never_called_and_etfs_are_skipped():
    client = Client()
    collected(client, b=book(sources={"company": False}))
    assert not any(source == "company" for source, _ in client.calls)
    assert ("calendar", "SYN01") not in client.calls  # an ETF
    assert ("dividends", "SYN01") in client.calls


def test_failed_or_empty_fetch_keeps_the_last_value_and_is_reported():
    db = collected(Client())
    before = facts.latest(db, "SYN02")
    failing = Client(fail={"company"}, empty={"calendar"})
    collected(failing, "2026-01-08T00:00:00+00:00", db)
    after = facts.latest(db, "SYN02")
    assert after["trailingPE"] == before["trailingPE"] == (12.0, "2026-01-01")
    assert after["results"] == before["results"]
    table = {row["source"]: row for row in facts.source_table(db, book())}
    assert table["company"]["last_failure"] == "2026-01-08"
    assert table["company"]["last_success"] == "2026-01-01"
    assert "SYN02" in table["calendar"]["empty_now"]
    assert failing.calls.count(("company", "SYN02")) == 2  # one retry


def test_company_figures_age_and_hide():
    known = {"priceToBook": (1.0, "2026-01-01")}
    assert facts.company_view(known, "reit", date(2026, 1, 15))[0][3] is False
    assert facts.company_view(known, "reit", date(2026, 1, 16))[0][3] is True
    assert facts.company_view(known, "reit", date(2026, 5, 1))
    assert facts.company_view(known, "reit", date(2026, 5, 2)) == []
    assert facts.company_view({"trailingPE": (9, "2026-01-01")}, "reit", date(2026, 1, 2)) == []


def test_dividend_windows_mixed_currency_and_short_history():
    payments = [["2024-06-01", 1.0, "SGD"], ["2025-03-01", 2.0, "SGD"], ["2025-09-01", 3.0, "SGD"]]
    known = {"payments": (payments, "2026-01-01")}
    view = facts.dividend_view(known, date(2025, 12, 31), 2000)
    assert view["totals"] == [5.0, 1.0, "SGD"] and len(view["recent"]) == 2
    assert facts.dividend_view(known, date(2025, 12, 31), 700)["totals"] is None
    mixed = {"payments": (payments + [["2025-10-01", 1.0, "USD"]], "2026-01-01")}
    assert facts.dividend_view(mixed, date(2025, 12, 31), 2000)["totals"] is None


def test_entered_date_overrides_and_past_date_is_unknown():
    holding = book().holdings[1]
    known = {"results": ("2026-02-12", "2026-01-01")}
    assert facts.next_date(holding, known, "results", "results", date(2025, 12, 31))[1] == "entered by you"
    assert facts.next_date(holding, known, "results", "results", date(2026, 1, 20))[0] == "2026-02-12"
    assert facts.next_date(holding, known, "results", "results", date(2026, 3, 1)) is None


def test_reminders_fire_once_for_due_results_and_outdated_reviews(synthetic):
    first = digest_of(weekly.run("demo", fetcher(synthetic)))
    due = [f for f in first["flags"] if f["kind"] == "reminder"]
    assert [f["symbol"] for f in due] == ["SYN02"] and "2026-01-09" in due[0]["message"]
    again = digest_of(weekly.run("demo", fetcher(synthetic)))
    assert again["flags"] == first["flags"]

    frame = synthetic
    currencies = dict.fromkeys(frame.symbol.unique(), "USD")
    for reviewed, reason in (("2025-06-01", "over 90 days"), ("2025-12-01", "has passed")):
        db = store.connect(":memory:")
        b = book()
        if reason == "has passed":
            b.holdings[2].dates = [{"date": date(2025, 12, 10), "label": "results", "type": "results"}]
        store.check(db, reviewed, "SYN03", "no concern", "", "", at=f"{reviewed}T00:00:00+00:00")
        digest = weekly.evaluate("demo", b, frame, currencies, [], [], db,
                                 frame.date.max(), today=date(2026, 1, 1))
        message = [f["message"] for f in digest["flags"] if f["symbol"] == "SYN03" and f["kind"] == "reminder"]
        assert message and reason in message[0]


def test_fetching_never_creates_a_review_and_changes_show_after_one():
    db = collected(Client())
    assert store.checks(db) == {} and store.reviews(db) == {}
    store.check(db, "2025-12-31", "SYN02", "unsure", "n", "https://example.com",
                at="2026-01-02T00:00:00+00:00")

    class Later(Client):
        def calendar(self, symbol):
            return {"results": "2026-02-19", "results_status": "confirmed"}

        def dividends(self, symbol, currency):
            old = facts.DemoFacts.dividends(self, symbol, currency)["payments"]
            return {"payments": old + [["2026-01-05", 0.4, "USD"]]}

    collected(Later(), "2026-01-09T00:00:00+00:00", db)
    text = " ".join(facts.since_review(db, "SYN02", "2026-01-02T00:00:00+00:00"))
    assert "2026-02-19" in text and "0.4 USD" in text
    with pytest.raises(ValueError):
        store.check(db, "x", "SYN02", "fine", "", "")
    with pytest.raises(ValueError):
        store.check(db, "x", "SYN02", "unsure", "", "javascript:alert(1)")


def test_page_words_and_review_wording(synthetic):
    digest = digest_of(weekly.run("demo", fetcher(synthetic)))
    plain = page.render(digest)
    assert "not reviewed by you" in plain and "Not checked" not in plain
    marked = page.render(digest, checks={"SYN02": {"view": "no concern", "note": "", "link": "",
                                                   "recorded_at": "2026-01-02"}})
    assert "you marked no concern on 2026-01-02" in marked
    for word in ("score", "rank", "upside"):
        assert word not in marked.lower()


def test_source_failure_still_builds_the_page(synthetic):
    path = weekly.run("demo", fetcher(synthetic), client=Client(fail={"calendar", "dividends", "company"}))
    text = path.read_text()
    assert "not available" in text and "failed for" in text


BASE = portfolio.DEMO
ONE = {"symbol": "A", "kind": "reit"}


@pytest.mark.parametrize("changes, field", [
    ({"triger": []}, "triger"),
    ({"holding": [{"name": "x"}]}, "symbol"),
    ({"holding": [ONE | {"amout_sgd": 1}]}, "amout_sgd"),
    ({"holding": [ONE | {"kind": "bond"}]}, "kind"),
    ({"holding": [ONE | {"amount_sgd": "100"}]}, "amount_sgd"),
    ({"holding": [ONE | {"announcements": "www.sgx.com"}]}, "announcements"),
    ({"holding": [ONE | {"dates": [{"date": "2027-01-01", "label": "x"}]}]}, "dates.date"),
    ({"holding": [ONE | {"gearing": {"value": 1}}]}, "gearing"),
    ({"sources": {"news": True}}, "sources.news"),
    ({"cash": {"rate_percent": "2", "source": "s", "date": date(2026, 1, 1)}}, "rate_percent"),
])
def test_bad_config_names_the_field(changes, field):
    with pytest.raises(portfolio.ConfigError, match=field):
        portfolio.parse(BASE | {"triggers": []} | changes)


def test_stage2_config_still_loads():
    old = {k: v for k, v in portfolio.DEMO.items()}
    old["holding"] = [{"symbol": "SYN01", "name": "n", "kind": "etf",
                       "dates": [{"date": date(2027, 1, 1), "label": "results (x)"}]}]
    old["triggers"] = []
    parsed = portfolio.parse(old)
    assert parsed.holdings[0].dates[0]["type"] == "results" and all(parsed.sources.values())


def test_broken_toml_reports_the_line(tmp_path, monkeypatch):
    path = tmp_path / "p.toml"
    path.write_text('index = “VT”\n')
    monkeypatch.setenv("MARKETECHO_CONFIG", str(path))
    with pytest.raises(portfolio.ConfigError, match="line 1"):
        portfolio.load("live")
