# Stage 2 results

## Downside test: pass
The "about 1 in 10" 3-month figure was exceeded **8.3%** of the time (band 7-13%) across
56 funds in SGD, July 2008 to August 2026.

- 2008: 43%. It fails badly at the start of a crash.
- Several calm years were under 5%. Broad funds were 6.8%, just below the band.
- The method was designed after seeing stage 1, so the period was not untouched.
- Not validated for single stocks or REITs.

## Replay of January-June 2020
See `results/stage2_replay_2020.md`, run with the example watchlist.
- Most falls were first flagged by 28 February.
- Each condition is flagged once. Deeper falls afterwards appear only as a "still down" note.
- The GLD price trigger in the example is arbitrary.

## Acceptance
| Criterion | State |
|---|---|
| 1 Docker demo and live, health, persistence, backup | See below |
| 2 Hand-calculated fixtures, repeatable, no duplicates | Automated tests |
| 3 Injected faults flagged, clean data not | Automated tests |
| 4 Downside test | Pass |
| 5 Selloff replay | Done |
| 6 No ranking or upside on the page | Automated test (demo page) |
| 7 Under 5 minutes, two useful reviews | **Yours to do** |

Container checks: demo mode verified (build, health, page, review, restart, backup and
restore). Live mode was run outside Docker, not inside it.

## Readings you may want to change at the next stage
- Triggers are judged on the latest close at each weekly run, not on every daily close.
- A normal dividend is not treated as revised data.
- The Singapore cost notes cite official pages found by search; confirm them before relying on them.
