# Stage 3 requirement: sources and checks (FROZEN)

**Purpose:** show where every figure comes from, fetch the facts that can be fetched, and record
what you checked yourself. The app never declares news or fundamentals fine.

## Scope
1. **Config file** (`config/portfolio.toml`): holdings, optional amounts, each source on or off,
   an announcements link per name, optional manual dates (results, ex-dividend, rights) and
   optional dated REIT gearing and interest cover. A bad entry gives an error naming the field.
2. **Automatic fetch** (Yahoo, best effort): next results and ex-dividend dates, dividend
   payments, and company figures where available. Missing shows "unknown", "not available" or
   "not applicable". A failed fetch never overwrites a good value or stops the page.
3. **Dividends:** each payment listed, with totals for the last 365 days and the 365 before,
   by ex-date. No arrow or flag. No total if currencies are mixed or history is under 730 days.
4. **Company figures:** dated and uncoloured. No P/E or debt/equity for REITs; none for ETFs.
   Marked old after 14 days, hidden after 120. Panel removed if it fills under half of your
   stocks and REITs.
5. **Review on the page**, in the same form as keep/change/exit: no concern, concern or unsure,
   a note and an optional source link. Shown as "you marked no concern on <date>".
6. **Since your last review:** changed dates, new dividend payments, changed figures.
7. **Flags**, only two new: results due within 14 days, and review out of date (over 90 days,
   or a results date has passed). The page says rights issues, dividend cuts and halts are
   not detected.
8. **Source table:** last success, last failure and missing fields for each source.

**Later:** headlines, SEC/SGX/GDELT feeds, AI summaries, add-investment form.

## Acceptance
1. Tests with made-up data cover missing fields, failed fetches, mixed currency, short history,
   both out-of-date rules, and that a switched-off source is never called.
2. No fetched data can create a review.
3. Ten bad config entries each give an error naming the field.
4. A recorded review survives a restart.
5. On your Mac: you add a holding in under 5 minutes, record a review, and the app reports
   which fields filled for each name.

## BRD note
This delivers only part of FR-E01 and FR-E02. Data remains for personal use only.

## Definitions fixed at freeze
- Sources that can be switched: `calendar`, `dividends`, `company`. Prices are always on.
- A name with no earlier review shows "not reviewed" and gets no out-of-date flag.
- "A results date has passed": a date you entered, or the last date the source gave before it
  arrived, falls after your review and on or before the data date.
- A date you enter overrides the fetched one.
- ETFs: dividends only; dates and company figures show "not applicable".
- Fetched facts are not used in replays, because they cannot be reconstructed for the past.
