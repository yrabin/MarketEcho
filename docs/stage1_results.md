# Stage 1 results

Run on 29 December 2026 data, model `twin-knn-1`, 1-month decisions from April 2009 to
October 2026. Full tables: `results/stage1_study_report.md`.

## Verdict under the frozen rules
- **Ranking: weak pass.**
- **Downside estimate: pass.**

## What the numbers mean
| Measure (1 month) | Result |
|---|---|
| Twin rank IC (0 = no skill) | 0.021 |
| Momentum rank IC | 0.018 |
| Difference, 90% interval | +0.003 (-0.030 to +0.035) |
| Placebo 95th percentile | 0.020 |
| Twin rank IC, 2021 onward | -0.008 |
| Downside loss, twins vs recent volatility | 0.01143 vs 0.01164 (about 2% better) |

- Twins cleared the placebo by 0.001 and are indistinguishable from momentum.
- They showed no skill from 2021 onward.
- At 3 and 6 months momentum did better over the full sample.
- The top fifth returned 0.93% a month, momentum 0.87%, all ETFs 0.78%. These are before
  FX costs, not tested for significance, and from a list with survivorship bias.
- A pass may reflect which ETFs usually earn more, not when to buy them.

## Check on the pass rule
On 40 simulated markets with nothing to find, the ranking rule passed 2 times (5%). This
was run before the real study (`tools/null_calibration.py`). It does not cover survivorship bias.

## Recommendation
Treat the ranking as **not demonstrated** and keep it hidden. Build stage 2 (weekly change
digest, downside risk, comparison with cash and index), using the twin downside estimate
only for 1 and 3 months and showing recent volatility beside it. Keep logging signals so
the live record builds up.
