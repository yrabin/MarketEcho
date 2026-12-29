# MarketEcho

Investment research tool. **Stage 1** tests one question: do historical twins help judge
ETFs better than simple alternatives? There is no web interface yet.

Not investment advice. Results are not forecasts.

## Requirements
Docker Engine or Docker Desktop with Compose v2. Live mode also needs internet access to
`query1.finance.yahoo.com`, `query2.finance.yahoo.com` and `fc.yahoo.com`.

## Run
```bash
cp .env.example .env
```
```bash
docker compose up --build
```
This runs demo mode: ingest, study, record signals, mature outcomes. It takes a few minutes
and then exits; that is expected.

For real data (personal use only):
```bash
MARKETECHO_MODE=live docker compose up --build
```

## Single steps
```bash
docker compose run --rm study marketecho ingest --mode live
```
```bash
docker compose run --rm study marketecho study --mode live
```
```bash
docker compose run --rm study marketecho record --mode live
```
```bash
docker compose run --rm study marketecho mature --mode live
```
A failed download stores nothing and keeps the last good data. Live mode never uses
synthetic data.

## Read the report
```bash
docker compose run --rm --entrypoint sh study -c 'cat /data/demo/reports/*.md'
```
Use `/data/live/reports/` for live mode.

## Tests
```bash
docker compose run --rm study pytest -q -p no:cacheprovider
```

## Logs
```bash
docker compose logs study
```

## Backup and restore
```bash
docker compose run --rm -T --entrypoint tar study -C /data -cz . > marketecho-backup.tar.gz
```
```bash
docker compose run --rm -T --entrypoint tar study -C /data -xz < marketecho-backup.tar.gz
```
Restore into an empty volume.

## Stop and reset
`docker compose down` keeps the data. **This next command permanently deletes all stored
data and the signal log:**
```bash
docker compose down --volumes
```

## Without Docker
```bash
pip install -e '.[test]' && pytest -q && python -m marketecho all --mode demo
```

## Documents
- `docs/stage1_results.md`: what the study found
- `docs/evaluation_protocol.md`: rules fixed before the data was seen
- `docs/stage1_requirement.md`, `docs/requirement_debate.md`, `docs/BRD_v1.0.md`
- `docs/data_sources.md`: licences and limits

## Not in stage 1
Web UI, scheduler and worker service, health checks, news and event data, single stocks,
REITs, crypto. `DEP-02` and related BRD items are due from stage 2.
