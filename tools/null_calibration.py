"""False-pass rate of the frozen ranking rule on data with no predictable edge."""
import sys
from multiprocessing import Pool
import numpy as np, pandas as pd
from marketecho import evaluate, features, twins

def one(seed):
    rng = np.random.default_rng(1000 + seed)
    dates = pd.bdate_range("2004-01-01", "2025-12-31")
    n = len(dates)
    market = rng.normal(0.0003, 0.010, n)
    prices = {f"S{i:02d}": 100*np.exp(np.cumsum(market + rng.normal(0, rng.uniform(.004,.015), n))) for i in range(40)}
    panel = features.build_panel(pd.DataFrame(prices, index=dates), "S00")
    scores, fake = twins.score(panel, "1m", placebo_runs=100)
    months, placebo = evaluate.monthly_table(panel, scores, fake, "1m")
    keep = (months.date.dt.year != 2020).to_numpy()
    full = evaluate.summarise(months, placebo)
    v = evaluate.verdict(full, evaluate.summarise(months[keep], placebo[keep]))
    return seed, v["ranking"], full["ic_twin"], full["twin_minus_momentum"], full["placebo_95th"]

if __name__ == "__main__":
    out = []
    with Pool(4) as pool:
        for r in pool.imap_unordered(one, range(40)):
            out.append(r); print(r, flush=True)
    d = pd.DataFrame(out, columns=["seed","ranking","ic","diff","p95"])
    print(d.ranking.value_counts().to_dict())
    print("twin IC sd", round(d.ic.std(),4), "mean", round(d.ic.mean(),4), "mean placebo95", round(d.p95.mean(),4), "share IC>p95", (d.ic>d.p95).mean())
