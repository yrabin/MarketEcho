# MarketEcho

A private weekly check on the names you hold or follow: risk figures, news from pages you choose
and an optional AI recommendation. Also holds the stage 1 research study.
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

## Edit on the page
- **Investments:** add, change or remove names, alerts and dates. Remove needs the tick box.
- **Settings:** news sources, AI service and web search.
- **Undo last change** restores the file as it was. Comments in the files are kept.

The files stay on your computer in `config/`. On Linux, if saving reports that it could not
write, run `sudo chown -R 1000:1000 config`.

## News sources
Under **Settings**, add a page by name and address. Choose `rss` for RSS or Atom feeds, or `page`
for an ordinary web page (use "Only links containing" to keep just the article links). Press
**Test this source** to see what was read. Logins, paywalls, PDFs and pages that need scripts do
not work, and the app follows each site's robots rules. Check that a site's terms allow this.

A source for one investment lists all its items there. A source for several, or `*`, lists an
item only where the name or symbol is mentioned, so enter names as news writers use them.
Rights issues, halts, suspensions and dividend cuts are marked **Read now** by keyword.
**Check now** reads the sources again.

## AI recommendation (optional)
1. Put the key in `.env` as `AI_API_KEY=...`, then run `docker compose up -d`.
2. Under **Settings**, tick **Use AI** and fill in the address (ending in `/v1`), model, both
   token prices and the monthly limit, all from your provider.
3. Also set a spending limit in your provider's account.

Each name then shows buy, hold, reduce or not enough information, with a confidence level,
quotes and links. It is not licensed advice and it can be wrong. Confidence reflects how much
evidence there is, not the chance of being right. Public page text and the security name are
sent to your provider; amounts and notes are not.

**Web search** needs a separate search address and `SEARCH_API_KEY`. The service must accept
`{"query", "max_results"}` and return `results` with `url`, `title` and `content`.

**Blind check** shows you the evidence before the AI's call: do 20, then about 5 a week.

Nothing here has been tried against a real AI or search service yet. Start with a low limit.

## Sources of facts and your own checks
Optional facts come from Yahoo and can be switched off under `[sources]` in the config file:
results and ex-dividend dates, dividend payments and company figures. The page lists when each
source last worked and what failed.

After you check news and fundamentals yourself, you can choose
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
Back up `config/portfolio.toml` and `config/settings.toml` separately.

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
`docs/stage4_requirement.md`, `docs/stage4_results.md`,
`docs/stage3_requirement.md`, `docs/stage3_results.md`,
`docs/stage2_requirement.md`, `docs/stage2_protocol.md`, `docs/stage2_results.md`,
`docs/stage1_results.md`, `docs/requirement_debate.md`, `docs/BRD_v1.0.md`,
`docs/data_sources.md`.
