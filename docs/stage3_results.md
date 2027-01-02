# Stage 3 results

## Live coverage, sample portfolio, 2 January 2027
| Name | Results date | Ex-dividend date | Dividends | Company figures |
|---|---|---|---|---|
| SPY, QQQ, EWS | not applicable | not applicable | yes | not applicable |
| GLD | not applicable | not applicable | none returned | not applicable |
| D05.SI, O39.SI | yes | unknown (no future date) | yes | 3 |
| C38U.SI, A17U.SI | yes | unknown (no future date) | yes | 2 |

This run was outside Docker on one day. Yahoo's fields can disappear without notice.
Figures were not checked against company filings.

## Acceptance
| Criterion | State |
|---|---|
| 1 Missing, failed, mixed currency, short history, expiry, switched-off source | Automated tests |
| 2 No fetch creates a review | Automated test |
| 3 Ten bad config entries name the field | Automated tests |
| 4 A review survives restart | Container check, see commit |
| 5 On your Mac: add a holding, record a review, see which fields fill | **Yours to do** |

## Not detected
News, rights issues, dividend cuts and trading halts.
