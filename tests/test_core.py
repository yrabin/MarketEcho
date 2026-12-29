import sqlite3

import numpy as np
import pandas as pd
import pytest

from marketecho import data, evaluate, features, ledger, twins


@pytest.fixture(scope="module")
def market():
    symbols = [f"S{i:02d}" for i in range(22)]
    source = data.SyntheticSource(symbols, start="2004-01-01", end="2012-12-31")
    frame, _ = data.validate(source.fetch(), "S00")
    return frame, symbols


@pytest.fixture(scope="module")
def panel(market):
    frame, symbols = market
    return features.build_panel(features.price_matrix(frame, symbols, "S00"), "S00")


def test_returns_drawdown_and_fx_match_hand_calculation():
    dates = pd.bdate_range("2010-01-01", "2011-06-30")
    prices = pd.DataFrame({"A": 100.0, "B": 100.0}, index=dates)
    end = features.month_ends(dates)
    i = end[end >= 260][0]
    prices.iloc[i + 1:i + 5, 0] = [100, 120, 90, 110]  # entry is session i+1
    prices.iloc[i + 5:, 0] = 110
    fx = pd.Series(1.0, index=dates)
    fx.iloc[i + 22:] = 1.1
    panel = features.build_panel(prices, "B", fx)
    row = panel[(panel.date == dates[i]) & (panel.symbol == "A")].iloc[0]
    assert row.ret_1m == pytest.approx(0.10)
    assert row.excess_1m == pytest.approx(0.10)
    assert row.mae_1m == pytest.approx(-0.10)
    assert row.mdd_1m == pytest.approx(90 / 120 - 1)
    assert row.sgd_1m == pytest.approx(1.1 * 1.1 - 1)
    assert row.end_1m == dates[i + 22]


def test_future_data_cannot_change_a_score(market):
    frame, symbols = market
    prices = features.price_matrix(frame, symbols, "S00")
    cut = prices.index[features.month_ends(prices.index)[70]]
    altered = prices.copy()
    rng = np.random.default_rng(1)
    future = altered.index > cut
    altered.loc[future] *= rng.uniform(0.2, 3.0, (future.sum(), altered.shape[1]))
    for horizon in features.HORIZONS:
        a, _ = twins.score(features.build_panel(prices, "S00"), horizon, dates=[cut])
        b, _ = twins.score(features.build_panel(altered, "S00"), horizon, dates=[cut])
        assert len(a) and a.score.notna().any() or horizon == "12m"
        pd.testing.assert_frame_equal(a, b)


def test_twin_selection_limits_months_and_overlap():
    months = np.repeat(np.arange(20), 10)
    symbols = np.tile(np.arange(10), 20)
    picks = twins.select(np.arange(200.0), months, symbols, spacing=3, k=100)
    assert pd.Series(months[picks]).value_counts().max() <= twins.PER_MONTH
    for symbol in range(10):
        chosen = np.sort(months[picks][symbols[picks] == symbol])
        assert (np.diff(chosen) >= 3).all()


def test_validation_drops_and_counts_bad_rows():
    dates = pd.bdate_range("2020-01-01", periods=6)
    good = pd.DataFrame({"symbol": "A", "date": dates, "close": 10.0, "raw_close": 10.0, "volume": 1})
    other = good.assign(symbol="B").drop(index=2)
    frame = pd.concat([good, other, good.iloc[[0]],
                       good.iloc[[1]].assign(symbol="B", close=-1.0, date=dates[2])])
    clean, report = data.validate(frame, "A", today=dates[5])
    assert report["dropped_duplicate"] == 1
    assert report["dropped_invalid"] == 1
    assert report["dropped_incomplete"] == 2
    assert report["symbols"]["B"]["missing_sessions"] == 1
    assert (clean.date < dates[5]).all()


def test_failed_fetch_keeps_last_good_data(tmp_path):
    source = data.SyntheticSource(["A", "B"], start="2020-01-01", end="2020-03-31")
    first = data.ingest(source, tmp_path, "A")
    assert data.ingest(source, tmp_path, "A")["data_hash"] == first["data_hash"]
    calls = []

    def broken(symbol):
        calls.append(symbol)
        raise TimeoutError("timed out")

    with pytest.raises(data.SourceError):
        data.ingest(data.YahooSource(["A"], retries=3, pause=0, downloader=broken), tmp_path, "A")
    assert len(calls) == 3
    assert data.load(tmp_path)[1]["data_hash"] == first["data_hash"]


def test_ledger_is_append_only_and_matures_locked_signals(tmp_path):
    dates = pd.bdate_range("2020-01-01", periods=40)
    prices = pd.DataFrame({"A": np.arange(100.0, 140.0), "B": 50.0}, index=dates)
    db = ledger.connect(tmp_path / "ledger.sqlite")
    signal = {"model": "m", "data_hash": "h", "synthetic": 1, "decision_date": str(dates[0].date()),
              "symbol": "A", "horizon": "1m", "method": "twin", "score": 0.01, "downside": -0.05,
              "effective_months": 40, "recorded_at": ledger.now(), "late": 0}
    assert ledger.record(db, [signal]) == 1
    assert ledger.record(db, [signal | {"score": 0.99}]) == 0
    assert db.execute("SELECT score FROM signals").fetchone()[0] == 0.01
    assert ledger.mature(db, prices.iloc[:10], "B") == 0
    assert ledger.mature(db, prices, "B") == 1
    assert ledger.mature(db, prices, "B") == 0
    assert db.execute("SELECT total_return FROM outcomes").fetchone()[0] == pytest.approx(122 / 101 - 1)
    for statement in ("UPDATE signals SET score = 1", "DELETE FROM signals",
                      "UPDATE outcomes SET total_return = 1", "DELETE FROM outcomes"):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(statement)


def summary(**changes):
    base = {"ic_twin": 0.05, "twin_minus_momentum": 0.02, "placebo_95th": 0.01,
            "difference_interval_90": [0.005, 0.04], "loss_twin": 1.0, "loss_vol": 2.0}
    return base | changes


def test_pass_rules():
    assert evaluate.verdict(summary(), summary())["ranking"] == "pass"
    weak = summary(difference_interval_90=[-0.01, 0.04])
    assert evaluate.verdict(weak, summary())["ranking"] == "weak pass"
    for bad in (summary(twin_minus_momentum=-0.01), summary(ic_twin=0.005), summary(ic_twin=-0.1)):
        assert evaluate.verdict(summary(), bad)["ranking"] == "fail"
    assert evaluate.verdict(summary(loss_twin=3.0), summary())["downside"] == "fail"


def test_study_runs_and_random_data_does_not_pass(panel):
    results = evaluate.run(panel, placebo_runs=40)
    assert results["verdict"]["ranking"] in ("fail", "weak pass")
    assert results == evaluate.run(panel, placebo_runs=40)
