# Evaluation protocol, model `twin-knn-1`

Committed before any real price data was downloaded. Changing a parameter after
seeing real results creates a new model version, and its results are exploratory.

## Timing
- Prices are dividend- and split-adjusted daily closes.
- Decision date: last session of each completed calendar month (benchmark calendar).
- Entry: close of the next session. Exit: 21, 63, 126 or 252 sessions after entry.

## Features (known at the decision date)
Momentum 1, 3, 6 months and 12-1 months; volatility 21 and 63 sessions; drawdown from
the 252-session high; distance from the 200-session average; 3-month return relative
to SPY. Each is standardised with the mean and standard deviation of all feature rows
up to that date, and clipped to +/-4.

## Twins
- Pool: past rows of any ETF whose outcome had closed **before** the decision date.
- Nearest 100 by Euclidean distance, taking at most 5 per historical month and keeping
  rows of the same ETF at least one horizon apart.
- Effective sample = distinct historical months. Below 30: "insufficient evidence".
- Score = mean forward return in excess of SPY over the twins.
- Downside = 10th percentile of the twins' forward total return.

## Comparisons
- Momentum: 12-1 month momentum.
- Trend: distance from the 200-session average.
- Placebo: 200 runs that draw the same number of twins at random from the pool
  (without the month and spacing limits).
- Equal weight: buy every ETF (portfolio comparison only).

## Measures
- Rank IC: Spearman correlation across ETFs between score and realised return, per
  decision date; only dates with at least 20 scored ETFs. All methods use the same ETFs.
- Uncertainty: moving block bootstrap over months, block 12, 5,000 samples, seed 7.

## Pass rules (1-month horizon, all evaluated decision dates)
Ranking passes only if **all** hold, both with and without 2020 decision dates:
1. mean twin IC > 0;
2. mean (twin IC - momentum IC) > 0;
3. mean twin IC above the 95th percentile of the placebo mean ICs.

If the 90% bootstrap interval of (twin - momentum) includes zero, a pass is labelled
**weak**.

Downside passes if the twin estimate has a lower mean 10% pinball loss than the
baseline `-1.2816 x 63-session volatility x sqrt(horizon/252)`.

## Reported, not decisive
Periods 2008-2016, 2017-2020 and 2021 onward; the other horizons; top-fifth portfolio
return after a 0.20% round-trip cost; downside coverage.

## Known limitations
- The ETF list was chosen today, so funds that closed are missing (survivorship bias).
- ETFs overlap heavily and are not independent observations.
- Adjusted prices are restated over time; each run records a hash of its data.
- Results say nothing about single stocks, REITs or crypto.
