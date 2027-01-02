# MarketEcho

A private weekly risk check on the names you hold or follow, plus the stage 1 research study.
Personal use only. Not investment advice.

## Requirements
Docker Engine or Docker Desktop with Compose v2. Live mode also needs internet access to
`query1.finance.yahoo.com`, `query2.finance.yahoo.com` and `fc.yahoo.com`.

## Try the demo (made-up data)
```bash
cp .env.example .env
```
```bash
docker compose up --build -d
```
Open http://localhost:8080. The first page can take a minute or two; reload.

## Use your own names
```bash
cp config/portfolio.example.toml config/portfolio.toml
```
You can edit `config/portfolio.toml` (up to 20 names; it is ignored by git, keep it private).
The example is a made-up sample portfolio and runs as it is; its cash rate is not real. Set `MARKETECHO_MODE=live` in `.env`, then:
```bash
docker compose up -d
```

## Sources and your own checks
Optional facts come from Yahoo and can be switched off under `[sources]` in the config file:
results and ex-dividend dates, dividend payments and company figures. The page lists when each
source last worked and what failed.

The app does not read news or judge fundamentals. After you check them yourself, choose
**no concern**, **concern** or **unsure** under a name, add a note and link, and press Save.
The review is marked out of date after 90 days or once a results date passes.

Add `announcements = "https://..."` to a holding for a link on its card. Other optional fields
(your own dates, REIT gearing and interest cover) are shown in the sample config.

## Running it
The app checks every Saturday at 10:00 Singapore time. If the computer was off, it runs at the
next start. To run now:
```bash
docker compose exec app python -m marketecho weekly
```
Dated copies of each page are kept in `/data/<mode>/weekly/digests/`.

## Health and logs
```bash
docker compose ps
```
```bash
docker compose logs -f app
```
The page shows when the last run happened and whether it failed. A failed download keeps the
last good data and flags the name.

## Replay a past period
Uses the data already downloaded:
```bash
docker compose exec app python -m marketecho replay --from 2020-01-01 --to 2020-06-30
```

## Tests
```bash
docker compose run --rm study pytest -q -p no:cacheprovider
```

## Stage 1 study
```bash
docker compose run --rm study marketecho all
```

## Backup and restore
```bash
docker compose exec -T app tar -C /data -cz . > marketecho-backup.tar.gz
```
Restore into an empty volume with the app stopped:
```bash
docker compose run --rm -T --entrypoint tar study -C /data -xz < marketecho-backup.tar.gz
```
Back up `config/portfolio.toml` separately.

## Upgrade
```bash
git pull
```
```bash
docker compose up --build -d
```

## Troubleshooting
- "config not found": create `config/portfolio.toml`.
- Download failures: check the three Yahoo hosts are reachable; Yahoo may throttle.
- Port 8080 in use (another page opens, or "port is already allocated"): add `MARKETECHO_PORT=8090` to `.env`, run `docker compose up -d`, open http://localhost:8090.

## Stop and reset
`docker compose down` keeps the data. **The next command permanently deletes all stored data,
including your review log:**
```bash
docker compose down --volumes
```

## Documents
`docs/stage3_requirement.md`, `docs/stage3_results.md`,
`docs/stage2_requirement.md`, `docs/stage2_protocol.md`, `docs/stage2_results.md`,
`docs/stage1_results.md`, `docs/requirement_debate.md`, `docs/BRD_v1.0.md`,
`docs/data_sources.md`.
