# MarketEcho: requirement debate and development approach

Status: proposal for your approval. No code written. Based on BRD v1.0.

## 1. Who debated

- **Business SME:** argued for features and their usefulness, then answered the challenges.
- **Sceptic:** a Singapore retail investor who already uses Moomoo, screeners, news and ChatGPT.
- **Quant, data and architecture reviewer:** tested validity, data rights, testability and design.
- **Moderator (Claude):** this summary and recommendation.

All are AI agents built on the same model. Their agreement is not market validation.

## 2. The debate

### Round 1: SME's opening case
Build a weekly research shortlist that shows its losses and keeps score on itself. Screeners answer "what matches my filters" and news answers "what happened". Neither reliably answers "when conditions looked like this before, how often did it go wrong?"
Build first: discovery over about 200 liquid instruments, historical twins, upside/downside view, simple ranking, signal history, change digest, Singapore net return.

### Round 2: challenges

| Challenge | Raised by |
|---|---|
| A ranking over 200 well-known names is not discovery | Sceptic |
| Upside figures read as forecasts and drive position size | Sceptic |
| Without news or fundamentals, a deteriorating S-REIT looks like a recovery opportunity | Sceptic |
| Picking today's large names builds survivorship bias into every result | Quant |
| Ten years holds only 10 separate 12-month periods | Quant |
| Proving a ranking edge on live signals could take about 5 to 15 years (rough, assumption-based estimate) | Quant |
| Deferring events conflicts with several Must requirements | Quant |
| Which decision changes if the ranking cannot be proven for years? | Quant to SME |

### Round 3: SME's reply
- **The decision question:** whether to buy now, how much, whether to keep holding, and which vehicle is cheaper. These are risk and discipline decisions, not proof of better picks.
- **Conceded:** no score, rank or upside figure until out-of-sample results pass a rule fixed in advance.
- **Conceded:** no historical-twin output for single stocks or S-REITs until news and fundamentals support it.
- **Conceded:** test the core idea before building the app around it.
- **Defended:** showing failed calls and loss rates, and testing a hand-made digest with 5 to 10 real users alongside the statistical study.

## 3. Feature scorecard

| Feature | Verdict |
|---|---|
| Study: do historical twins work at all? | Stage 1 |
| Immutable signal log | Stage 1 onwards |
| Weekly "what changed" digest and watchlist | Stage 2 |
| Downside risk and cash/index comparison | Stage 2 |
| User-written "what would prove me wrong" triggers | Stage 2 |
| Headlines, scheduled events, "why this could be wrong now" | Stage 2 |
| Data freshness and job status | Stage 2 |
| Singapore fees, FX, tax and fund-domicile notes | Stage 2, after checking current rules |
| CSV export | Stage 2 if cheap |
| Historical twins shown to users | Only where stage 1 passes |
| Ranking, upside estimate, asymmetric finder | Hidden until earned |
| Market-wide discovery, more markets | Later |
| Rotation, overreaction, sleeping giant, deep event history | Later |
| Alerts, compare | Later |
| Ripple effect | Drop for now |

## 4. Unresolved
1. Is a risk-and-discipline tool worth building if the ranking never proves itself?
2. Main test horizon: the quant suggests 1 month (more samples); the SME wants to lead with 3 and 6 months (more useful).
3. The sceptic wants sizing against actual holdings; BRD v1.0 excludes portfolio management. Recommendation: keep it excluded.

## 5. Proposed BRD changes (v1.1)

| Item | Change |
|---|---|
| Product promise (§1) | Research and risk digest first; opportunity ranking is experimental until it passes the test |
| FR-S01 | Keep the daily run; make weekly review the main screen; add a Must for the change digest |
| FR-S03, FR-S04, FR-E04 | Hide score, rank and upside until the pass rule is met |
| FR-E03, FR-H05 | Define effective sample size and a minimum; below it show "insufficient evidence" |
| FR-H07 | Require momentum, trend, equal-weight and random (placebo) comparisons |
| §6.1 thresholds | Replace fixed 8/15/25/40% with volatility-adjusted percentiles |
| FR-E01, E02, H04 | Stage 2 delivers headlines and scheduled events only; historical linkage moves to Should |
| FR-H02 | Visible survivorship warning wherever delisted data is missing |
| FR-E05 | Should to Could |
| NFR-08, FR-E04, FR-S03 | Name the reference machine and replace "plausible" and "confidence" with measurable definitions |
| AC-11 | State pass/fail; "no edge" is a valid result and blocks ranking |

## 6. Development approach

Each stage: agents debate the requirement, you approve, it is frozen, we build and test, you see a demo. New ideas wait for the next stage.

| Stage | Build | Gate to pass |
|---|---|---|
| 0 | BRD v1.1 and pass/fail rules | You approve |
| 1 | Repo and Docker foundation, synthetic demo data, data adapters, signal log, twin study on 50 to 80 broad, sector and country ETFs | Rules fixed before results are seen; leakage test passes |
| 2 | Weekly digest, risk card, watchlist, events, Singapore notes, scheduled jobs, web UI | Acceptance tests; users open it in a trial |
| 3 | Twins and ranking where earned; single stocks, S-REITs, fundamentals | Same rules on new data |
| 4 | Wider markets and modules | Separate approval each |

**Stage 1 pass rules (proposed):** drop the ranking claim if twins do no better than momentum, if the gain disappears when one episode such as 2020 is removed, or if placebos do about as well. If twin-based downside estimates are no better than recent volatility, show recent volatility.

**Architecture (proposed):** Python in one Docker image, run as a web service and a scheduled worker; SQLite for records, Parquet/DuckDB for prices, server-rendered pages. This is simpler than the BRD's suggested PostgreSQL and React, which are not binding. It needs your acceptance that SQLite on a persistent volume meets DEP-02.

## 7. Data risks to check before stage 1
These come from the quant agent's web searches, mostly search snippets; I have not verified them myself.

- **FRED:** its [2024 API terms update](https://news.research.stlouisfed.org/2024/06/weve-updated-our-terms-of-use-action-requested/) reportedly bans storing data and using it for software or machine learning. This would conflict with the BRD's storage and reproducibility requirements.
- **yfinance:** its [README](https://raw.githubusercontent.com/ranaroussi/yfinance/main/README.md) says Yahoo's API is intended for personal use. Treat as prototype only.
- **Moomoo OpenAPI:** historical price requests are [quota-limited](https://openapi.moomoo.com/moomoo-api-doc/en/intro/authority.html); not suitable for bulk history.
- **EODHD:** about [US$20/month](https://eodhd.com/pricing) for end-of-day data including delisted tickers; Singapore coverage and retention rights unconfirmed.

## 8. Decisions for you
1. Accept study-first, with ranking hidden until it passes?
2. Personal use only, or distribution later?
3. Data budget: is about US$20/month acceptable?

---

# Stage 2 debate (after stage 1 results)

| Topic | SME opened with | Challenge | Outcome |
|---|---|---|---|
| Coverage | All 56 ETFs plus up to 20 own names | Sceptic: only what I hold or flag | SME conceded |
| Flags | 200-day crossing, volatility bands, 10/20% drawdown | Sceptic: whipsaw, read as trade signals, not scaled by asset | SME conceded; replaced by an asset-relative fall |
| "Could be wrong now" | Rule-based lines | Sceptic: implies news was checked | Replaced by "Not checked: news, fundamentals" |
| Downside test | 7-13% breach rate | Quant: stage 1 volatility estimate already at 6.1% | New walk-forward method, disclosed as post-hoc |
| Macro calendar | Hand-kept | Sceptic: not useful weekly | Dropped |
| Success measure | Open 6 of 8 issues, 2 changed decisions | Sceptic: measures habit, rewards trading | No missed or false flags, under 5 minutes, 2 useful reviews |
| Delivery | Web page | Sceptic: email or Telegram | Unresolved |
| Position sizes | Not proposed | Sceptic: needed for real-money losses | Sponsor decision |

The challengers did not review the SME's final fall-from-high flag.

---

# Stage 3 debate: sources and "not checked"

| Topic | SME opened with | Challenge | Outcome |
|---|---|---|---|
| What "checked" means | You looked, dated, with your conclusion | Sceptic: an opinion, not a check | "You marked no concern on <date>", no tick |
| Where reviews live | Config file | Sceptic: friction. Quant: two records would disagree | One click on the page, existing append-only log |
| Headlines | If they work | Sceptic: would not use. Quant: unverified | Dropped for now |
| Company figures | P/E, P/B, payout, debt/equity | Both: missing, unreliable, misleading for REITs | Trimmed; panel removed if mostly empty |
| Dividends | 12 months against the 12 before | Quant: specials, timing and stubs distort | Payments listed, totals, no arrow |
| Source settings in config | Yes | Sceptic: keep it small | Kept, because the sponsor asked |

Moderator's addition, not reviewed by the agents: the new review choice shares the existing
keep/change/exit form, so there is one Save.

---

# Stage 4 debate: editing, own sources, recommendations

| Topic | SME opened with | Challenge | Outcome |
|---|---|---|---|
| "Recommendation" | Reading priority, no buy/sell | Sceptic: only partly what was asked | Add reason and next step; ask the sponsor |
| "Nothing material found" | A label | Sceptic and quant: reads as safe | Removed; show what was checked |
| AI labels | Label per name | Quant: a real quote does not prove the label right | AI only sorts; every item listed; keyword matches cannot be lowered |
| Accuracy bar | 80% on 50 items | Quant: still allows many misses | Report counts, claim no reliability |
| Edit page | Save to the file | Quant: forged requests, lost comments, conflicts | Protections added |
| Order | 4a, 4b, 4c | Agreed | Unchanged |
