# Stage 2 definitions and test protocol

Committed before the downside test was run.

## Downside test
- Instruments: the stage 1 ETF list, prices dividend-adjusted and converted to SGD.
- Dates: last session of each completed month, `t`.
- `sigma`: standard deviation of daily log returns over the 63 sessions to `t`.
- Outcome `r`: return from the close of `t+1` to the close 63 sessions later.
- `u = -log(1+r) / (sigma * sqrt(63))`.
- `z` at `t`: 90th percentile of `u` over all ETFs and dates whose outcome ended before `t`.
- Evaluation starts once 36 earlier months of completed outcomes exist.
- Breach: `r < -(1 - exp(-z * sigma * sqrt(63)))`.
- Pass: pooled breach rate between 7% and 13%. Year and asset-group rates and a 90%
  block-bootstrap interval are reported, not decisive.

## Readings of the frozen requirement
- **Fall flag:** the fall is measured from the 63-session high, and compared with the
  "1 in 10" figure as it stood 63 sessions earlier, so a fall does not raise its own bar.
- **Triggers:** judged on the latest close at each weekly run, not on daily closes between
  runs. Price is split-adjusted local currency. Drawdown is the percentage fall from the
  252-session high. A condition already true on first sight fires.
- **Revised data:** compares split-adjusted closes with the previous snapshot. A normal
  dividend changes only the dividend-adjusted series and is not a fault.
- **Gap:** any missing session in the last 63, against the market's reference series
  (SPY for US, ES3.SI for Singapore). Noted, but flags are not suppressed.
