# MarketEcho stage 1 study report

- Source: yahoo-yfinance; ingested 2026-12-29T16:56:39+00:00
- Data hash: `f8c883eb1f44b7bd`; model `twin-knn-1`
- Series: 56; rows dropped: 0 invalid, 0 duplicate, 56 incomplete

## Verdict (1 month)

- **Ranking: WEAK PASS**
- **Downside estimate: PASS**

| Check | Met |
|---|---|
| twin IC above zero (all dates) | yes |
| twins beat momentum (all dates) | yes |
| twins beat placebo (95th percentile) (all dates) | yes |
| twin IC above zero (without 2020) | yes |
| twins beat momentum (without 2020) | yes |
| twins beat placebo (95th percentile) (without 2020) | yes |

## Rank IC (0 means no skill)

| Horizon | Sample | Months | Twins | Momentum | Trend | Twins - momentum (90% interval) |
|---|---|---|---|---|---|---|
| 1m | all | 195 | +0.021 | +0.018 | +0.005 | +0.003 (-0.030 to +0.035) |
| 1m | without 2020 | 183 | +0.022 | +0.013 | -0.005 | +0.009 (-0.022 to +0.040) |
| 1m | 2008-2016 | 77 | +0.044 | +0.050 | +0.022 | -0.006 (-0.058 to +0.027) |
| 1m | 2017-2020 | 48 | +0.025 | +0.036 | +0.017 | -0.010 (-0.110 to +0.059) |
| 1m | 2021 onward | 70 | -0.008 | -0.029 | -0.022 | +0.021 (-0.036 to +0.057) |
| 3m | all | 190 | +0.009 | +0.023 | +0.023 | -0.014 (-0.070 to +0.035) |
| 3m | 2008-2016 | 74 | +0.007 | +0.068 | +0.053 | -0.061 (-0.153 to -0.016) |
| 3m | 2017-2020 | 48 | +0.020 | +0.036 | +0.067 | -0.017 (-0.156 to +0.080) |
| 3m | 2021 onward | 68 | +0.004 | -0.035 | -0.042 | +0.039 (-0.050 to +0.106) |
| 6m | all | 185 | +0.022 | +0.048 | +0.059 | -0.026 (-0.087 to +0.026) |
| 6m | 2008-2016 | 72 | +0.035 | +0.103 | +0.098 | -0.068 (-0.177 to -0.009) |
| 6m | 2017-2020 | 48 | -0.002 | +0.055 | +0.096 | -0.057 (-0.208 to +0.051) |
| 6m | 2021 onward | 65 | +0.024 | -0.019 | -0.012 | +0.043 (-0.039 to +0.114) |
| 12m | all | 175 | +0.040 | +0.036 | +0.046 | +0.005 (-0.063 to +0.073) |
| 12m | 2008-2016 | 68 | +0.062 | +0.143 | +0.113 | -0.081 (-0.187 to +0.013) |
| 12m | 2017-2020 | 48 | +0.091 | +0.072 | +0.066 | +0.019 (-0.140 to +0.143) |
| 12m | 2021 onward | 59 | -0.027 | -0.118 | -0.048 | +0.091 (+0.012 to +0.177) |

Placebo 95th percentile (1 month, all dates): +0.020. Evaluated 2009-04-30 to 2026-10-30.

## Average return per holding period, top fifth after 0.20% cost

Intervals overlap for horizons above 1 month, so do not compound these.

| Horizon | Twins | Momentum | Trend | All ETFs | All ETFs in SGD |
|---|---|---|---|---|---|
| 1m | 0.93% | 0.87% | 0.81% | 0.78% | 0.70% |
| 3m | 2.81% | 2.95% | 2.74% | 2.59% | 2.49% |
| 6m | 5.68% | 6.22% | 6.09% | 5.29% | 5.21% |
| 12m | 12.85% | 12.74% | 12.41% | 11.40% | 11.27% |

## Downside estimate (10th percentile)

A good estimate is breached about 10% of the time; lower loss is better.

| Horizon | Twin loss | Volatility loss | Twin breached | Volatility breached |
|---|---|---|---|---|
| 1m | 0.01143 | 0.01164 | 10.87% | 8.39% |
| 3m | 0.01988 | 0.02036 | 9.86% | 6.11% |
| 6m | 0.02848 | 0.02774 | 8.49% | 5.39% |
| 12m | 0.03892 | 0.04038 | 5.98% | 3.64% |

## Limitations

- The ETF list was chosen today, so closed funds are missing (survivorship bias).
- ETFs move together and are not independent observations.
- A 1-month result says nothing about other horizons.
- Results say nothing about single stocks, REITs or crypto.
- Past results are not forecasts. This is not investment advice.
