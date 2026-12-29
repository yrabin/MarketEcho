# Stage 2 requirement: weekly risk check (DRAFT, not yet frozen)

**Purpose:** in under five minutes a week, show what needs your attention in your own names.
No ranking, score or upside figure anywhere.

## Scope
1. **Weekly page**, served on localhost:8080 and saved as a dated HTML file. Runs Saturday
   10:00 SGT and catches up if a run was missed. Covers only names you hold or flag.
2. **Config file** (kept out of git): up to 20 names (ETFs, stocks, REITs), your reason,
   triggers, key dates, cash rate with its source and date, one comparison index ETF.
3. **Flags**
   - Your trigger fires: `SYMBOL price|drawdown above|below NUMBER "note"`. It fires once
     on crossing and re-arms on recrossing.
   - A fall from the 63-session high larger than that name's own "1 in 10" figure.
   - Data stale (no close for 3 expected sessions) or revised (history moved over 0.5%).
     Price flags for that name are then suppressed.
4. **Per name:** your reason; 3-month loss that about 1 in 10 periods exceed, and the worst
   actual 3-month fall, in % and SGD; cash and index comparison; next date you entered;
   "Not checked: news, fundamentals". Stocks and REITs are marked "not validated". Under
   504 sessions: no estimate and no automatic flag.
5. **Review record:** keep, change, exit or did nothing.
6. **Singapore cost and tax note**, static, verified against official sources, dated.
7. **Job status, freshness line, append-only log** of flags and reviews.

Not included: headlines, automatic event dates, macro calendar, email or Telegram, alerts,
export, ranking, twins, P&L, transactions, orders.

## Downside estimate and its test
`loss = 1 - exp(-z x daily volatility x sqrt(63))` on SGD-converted prices, with `z`
re-estimated each date to target 10%, using only outcomes already complete.

**Pass:** breached 7-13% of the time, pooled over all out-of-sample years; also reported by
year and asset class. If it fails, show only the historical range, drop the "1 in 10"
wording, and use the historical 10th percentile for the fall flag.

This test was designed after seeing stage 1, so the period is no longer untouched.

## Acceptance
1. Starts with Docker Compose in demo and live mode; health check; data survives restart;
   backup and restore work.
2. Hand-calculated fixtures: no missed trigger; the same data gives the same page; a second
   run adds no duplicates.
3. No false data flag on clean fixtures; every injected fault (split, dividend, restatement,
   gap, failed download) is flagged, and the last good data is kept.
4. Downside test run and reported as above.
5. A replay of a past selloff, showing what would have been flagged and when.
6. No ranking, score or upside figure on any page.
7. You read the page in under 5 minutes and record two reviews you found useful
   ("did nothing" counts).

## Changes to BRD v1.0 this stage needs
- Events (FR-E01, E02, D02 event source; catalyst and news in FR-S04, S05) are deferred.
- Ranked opportunities (FR-S01 to S03, market-wide dashboard) are deferred.
- Data is yfinance, so use is limited to you. No trial with other users.

## Open for your decision
1. **Your amounts:** allow optional position sizes, only to show losses in your dollars and
   each name's share? BRD v1.0 excludes portfolio management. Otherwise: per S$10,000.
2. **Delivery:** the sceptic wants email or Telegram; the SME says the page is enough for now.
3. **Where it runs:** which computer will run it each week? This cloud session cannot.
