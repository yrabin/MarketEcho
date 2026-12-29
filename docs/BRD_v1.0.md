# MarketEcho Business Requirements Document

**Version:** 1.0 (proposed baseline)  
**Date:** 30 December 2026  
**Status:** Draft for review and implementation planning

## 1. Executive summary

MarketEcho shall be a cross-asset investment opportunity discovery and research application for retail investors. It shall systematically screen eligible markets and identify assets that may offer attractive risk-adjusted investment opportunities over holding periods of one, three, six and twelve months. Unlike a conventional screener that requires users to select criteria or individual stocks first, MarketEcho shall discover candidates and present a ranked research shortlist with supporting evidence.

The differentiating concept is to discover exceptional historical investment outcomes, reconstruct market conditions and events that preceded them, test whether similar circumstances also preceded unsuccessful outcomes, and assess whether comparable circumstances exist today. MarketEcho shall continuously collect permitted external data, generate its own research intelligence and evaluate the subsequent performance of its signals.

The complete application shall be delivered as an independently deployable, containerised source-code project. Dockerfiles, Docker Compose configuration, dependency declarations, database setup, automated tests, and installation, operation and maintenance instructions shall be included in the repository. A clearly labelled synthetic demonstration mode shall run without paid data subscriptions or brokerage credentials.

## 2. Business objectives and success measures

- **Discover:** identify promising candidates across asset classes, including overlooked opportunities, without requiring a predetermined ticker.
- **Explain:** associate each candidate with relevant events, market circumstances, comparable historical cases and contradictory evidence.
- **Assess:** quantify potential outcomes and downside uncertainty without claiming that returns are guaranteed or risk is eliminated.
- **Learn:** build a reproducible database of market observations, event relationships, patterns, generated signals and realised outcomes.
- **Operate:** enable unattended data collection, daily screening, observable job health and recoverable storage.
- **Deploy:** enable a developer or authorised user to build and run the complete application on a Docker-capable host using documented steps.

Success measures shall include eligible-universe coverage, data freshness and completeness, scheduled-job reliability, research reproducibility, evidence traceability, calibration and out-of-sample performance against appropriate benchmarks. Positive investment performance is a research objective, not a guaranteed deliverable.

## 3. Stakeholders, scope and priorities

**Primary user:** a self-directed retail investor seeking medium-term opportunities, with Singapore as the initial operating context.

**Administrator/operator:** configures providers, credentials, instruments, schedules, screening parameters, retention, backups and data-quality rules.

**Developer/researcher:** maintains connectors, models, tests and reproducible analyses, and extends coverage without redesigning the application.

Priority definitions: Must = mandatory for MVP acceptance; Should = desirable for the next release; Could = future enhancement. The prioritisation and numerical defaults in this document are proposed pending sponsor approval.

| Scope | Requirement |
|---|---|
| Investment universe | Must: US equities and ETFs, selected Singapore equities and REITs, gold and silver exposures, major cryptocurrencies and supporting benchmarks/FX. Should: Hong Kong, China A-shares, Japan, South Korea and additional instruments available through Moomoo Singapore. |
| Asset coverage | Must: long-only, unleveraged equities, ETFs, REITs, precious metals and spot cryptocurrencies where supported. Should: other commodities and bond exposures. Could: independently model options, futures, leveraged products and FX trading in later releases. |
| Horizons | Must: 1, 3, 6 and 12 months. Daily end-of-day data is sufficient for the initial release. |
| Market access | Must: map research assets to actual eligible instruments where verified. Distinguish an index, spot reference or commodity future from a directly investable product. |
| Automation | Must: historical backfill, incremental collection, daily screening, signal tracking, manual rerun and failure visibility. |
| Exclusions | No brokerage execution, automated trading, custody, order placement or personal portfolio management in MVP. No guaranteed return or unsupported claims that an event caused a price move. |

The ultimate target universe is the Moomoo Singapore offering, not a fixed assumption about its listing catalogue. Coverage, local eligibility, identifiers, data source permissions and broker availability shall be verified and maintained. Research access shall not be confused with trading permission. The architecture shall be extensible.

## 4. Principal user workflow

1. Configure preferred markets, assets, holding horizon, home currency (SGD default), optional risk and liquidity thresholds.
2. View collection status and coverage; initialise historical backfill or use the last successful dataset.
3. Run the market-wide screen automatically each day or request a manual screen.
4. Review ranked opportunities, or an explicit “no sufficiently supported opportunities” result.
5. Open a candidate to inspect current catalysts, historical twins, return distributions, adverse scenarios, conflicting evidence and data dates.
6. Filter, compare, bookmark and export candidates for independent research.
7. Review previous signals and their realised outcomes as each holding horizon matures.

The experience shall encourage informed evaluation, not frequent trading. A brokerage account connection shall not be required for research.

## 5. Data collection and internal data requirements

### 5.1 Functional requirements

| ID | Priority | Requirement |
|---|---|---|
| FR-D01 | Must | Maintain an instrument master with stable internal ID, provider identifiers, exchange, currency, asset type, sector where applicable, listing status and benchmark. Track listing dates, symbol changes, actions and delistings. |
| FR-D02 | Must | Provide replaceable adapters for prices, instrument metadata, corporate actions, FX, macroeconomic indicators and events. Integrate at least one permitted working price source and event source in live mode. |
| FR-D03 | Must | Support configurable historical backfill (target ten years where available), date ranges, asset groups, checkpointing and resumable retrieval. Flag unavailable history; never fabricate records. |
| FR-D04 | Must | Schedule incremental collection after respective market closes; collect crypto daily including weekends, news at configurable intervals and economic releases when available. Respect market calendars and time zones. |
| FR-D05 | Must | Normalise and validate data; detect duplicates, stale observations, invalid prices, missing sessions and corporate action discontinuities. Preserve permitted raw observations and correction history. |
| FR-D06 | Must | Implement rate limiting, retry with backoff, idempotent writes, job checkpoints and failure alerts. Failed providers must not corrupt or silently replace valid data. |
| FR-D07 | Must | Persist imported and derived data locally subject to provider rights. Avoid repeated full downloads; support incremental updates, retention, exports and deletion where required. |
| FR-D08 | Must | Present instrument counts, date coverage, missingness, most recent successful collection, provider status, job history and quality warnings. Exclude or flag stale or unsupported observations. |
| FR-D09 | Should | Support bulk archives and additional exchange, fundamentals, commodity, crypto, fund-flow and positioning feeds, with optional cross-provider reconciliation. |

### 5.2 Data domains and candidate sources

The following are source candidates, not approved contracts or guarantees of coverage. The developer shall evaluate historical depth, rate limits, pricing, retention and redistribution rights, and permitted automated access before enabling each connector.

| Data domain | Required elements and candidate sources |
|---|---|
| Instrument and price history | OHLCV (open, high, low, close, volume), raw and adjusted prices, dividends, splits and status. Yahoo Finance via yfinance for personal prototype, Moomoo OpenAPI, EODHD, Twelve Data. |
| Benchmarks and FX | Market, sector and asset-class benchmarks, historical exchange rates for SGD comparison, risk-free proxy. Market price provider and FRED where suitable. |
| News and world events | Event date, publication and first-available times, publisher, URL, headline or permitted summary, entities, topics and geography. GDELT and authorised news feeds. |
| Macroeconomics | Rates, real yields, inflation, employment, growth, release calendars, original release values and revisions. FRED, ALFRED and official central bank sources. |
| Company fundamentals | Filing/publication time, period, earnings, revenue, cash flow, balance sheet and valuation inputs. SEC EDGAR, exchange announcements and licensed sources. |
| Commodities and metals | Spot/futures reference prices, supply/demand, inventories, positioning and investable instrument mapping. Market data providers, official releases and CFTC. |
| Crypto | Prices, volume, market identifiers and optionally supply, network and flow indicators. CoinGecko or other permitted provider. |

Source evaluation links: [Yahoo Finance/yfinance](https://github.com/ranaroussi/yfinance); [Moomoo OpenAPI](https://openapi.moomoo.com/moomoo-api-doc/en/intro/intro.html); [EODHD](https://eodhd.com/); [Twelve Data](https://twelvedata.com/); [GDELT](https://www.gdeltproject.org/); [FRED](https://fred.stlouisfed.org/); [ALFRED](https://alfred.stlouisfed.org/); [SEC EDGAR](https://data.sec.gov/); [CFTC](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm); [CoinGecko](https://www.coingecko.com/en/api).

### 5.3 Proprietary intelligence and provenance

MarketEcho shall maintain its own logical datasets: instrument master; price observations and actions; FX and benchmarks; macro releases and vintages; news/events and asset linkages; point-in-time feature snapshots; historical opportunities and outcomes; market regimes; tested opportunity patterns; model versions; generated signals and realised signal performance; collection jobs and quality logs.

Every source record shall retain the data provider, source reference, observation/event date, first-available or publication timestamp when known, ingestion time, version/correction status, currency and quality flags as applicable. First availability governs information usable at a historical decision date. Unknown availability shall be flagged or excluded from strict point-in-time testing. Store event metadata, links and permitted summaries rather than indiscriminately copying articles. Maintain a register of allowed usage, storage and retention for each provider.

## 6. Historical opportunity discovery

### 6.1 Research methodology

Evaluate a regular set of historical decision dates for every eligible instrument rather than selecting only celebrated winners or local price minima. Compute features using information available as of each decision date, then separately measure realised outcomes after 1, 3, 6 and 12 months using a feasible entry convention (e.g., next available session after signal generation). Include dividends, applicable fees, FX-adjusted returns for SGD reporting, benchmark-relative return and maximum drawdown.

An exceptional outcome is a configurable label based on absolute or benchmark-relative return, asset-class percentiles and downside criteria. Illustrative research starting thresholds are 8%, 15%, 25% and 40% for the four horizons respectively; these are not investment targets. They must be configurable, adjusted for differences in asset volatility and validated before use.

Low realised drawdown does not establish low risk at entry. Pre-entry risk must be estimated using then-available evidence; subsequent loss distributions and adverse outcomes are evaluated separately.

| ID | Priority | Requirement |
|---|---|---|
| FR-H01 | Must | Compute historical forward total returns, excess returns, maximum adverse excursion and maximum drawdown across all four horizons with documented calendar, fees, FX and missing-data conventions. |
| FR-H02 | Must | Discover exceptional outcomes using configurable thresholds or asset-class percentiles. Retain qualifying and non-qualifying outcomes, including losses and delisted instruments where covered. |
| FR-H03 | Must | Generate versioned point-in-time features: momentum, relative strength, volatility, drawdowns, liquidity, applicable fundamentals and valuation, macro and event indicators. |
| FR-H04 | Must | Link historical observations to preceding and contemporaneous events by timestamp, entity and topic. Separate events knowable before entry from retrospective explanations. |
| FR-H05 | Must | Build a searchable historical case library recording features, evidence, returns and risk. Prevent overlapping observations from inflating evidence; report effective sample sizes. |
| FR-H06 | Must | Implement at least one transparent baseline historical similarity methodology using relevant features beyond chart shape and a risk-adjusted ranking methodology. |
| FR-H07 | Must | Compare patterns with historical control observations and benchmarks; report outcome distributions, median, win/loss rates, lower-tail risk, sample size, time coverage and uncertainty. |
| FR-H08 | Must | Use chronological development, validation and untouched holdout periods with walk-forward tests. Purge overlapping forward labels near boundaries; record data cutoffs, model version and parameters. |
| FR-H09 | Should | Classify market regimes and test stability across regimes, exchanges and asset classes; support validated additional techniques. |

### 6.2 Event intelligence and opportunity modules

| ID | Priority | Requirement |
|---|---|---|
| FR-E01 | Must | Ingest and deduplicate events; classify corporate, economic, policy, geopolitical, supply/demand and sector themes. Link relevant assets with source references. |
| FR-E02 | Must | Provide source-backed event summaries using rules and/or optional AI. Distinguish facts, inferred relationships and hypotheses; AI must not invent market data or statistics. |
| FR-E03 | Must | Historical Twin: find comparable pre-entry conditions (including unsuccessful episodes); show 1/3/6/12-month forward distributions. |
| FR-E04 | Must | Asymmetric Opportunity Finder: assess plausible upside and downside using historical evidence and benchmark-relative opportunity. Expose risk and confidence separately. |
| FR-E05 | Should | Ripple Effect: identify direct and indirect potentially affected assets through industry and supply-chain links and assess whether effects may be priced in. |
| FR-E06 | Should | Overreaction Detector, Sleeping Giant and Market Rotation Radar: separate modules for potential event overreaction, improving fundamentals and emerging rotation. Document independent inputs, validation and failure conditions. |

## 7. Daily screening and user interface

| ID | Priority | Requirement |
|---|---|---|
| FR-S01 | Must | Scan configured eligible assets daily and on demand using the latest completed collection. Exclude or clearly flag insufficient evidence or stale records. |
| FR-S02 | Must | Filter by market, asset class, horizon, liquidity, risk band, benchmark, evidence quality and optional thresholds. Support SGD and local-currency reporting. |
| FR-S03 | Must | Rank candidates through a documented, versioned score combining historical upside evidence, downside, similarity and confidence. Use comparable asset-aware metrics. A match score is not a probability of profit. |
| FR-S04 | Must | Show asset, market, last price/date, horizon, score, risk, evidence count, typical historical return, downside quantile, benchmark comparison, catalyst and data quality. Show unavailable metrics explicitly. |
| FR-S05 | Must | Provide detail view with current features, news timeline, price/benchmark chart, comparable cases, outcome distribution, adverse examples, challenges and hypothesis-invalidating conditions. |
| FR-S06 | Must | Show sources, signal generation date, most recent observation, methodology and model version; explain distinction between historical results and forecasts. |
| FR-S07 | Must | Compare candidates, save watchlist items and export dated CSV results with instrument IDs, assumptions and provenance. |
| FR-S08 | Must | Persist each signal as an immutable record; evaluate realised outcomes at horizon maturity. Show pending vs matured signals and performance relative to benchmarks. |
| FR-S09 | Should | Provide configurable alerts when sufficiently supported opportunities emerge or evidence weakens, without implying urgency to trade. |

### 7.1 Principal screens

- **Dashboard:** universe coverage, collection status, ranked opportunities, date, filters and 1M/3M/6M/1Y horizon selector.
- **Opportunity detail:** evidence, price charts, risk/return distributions, event chronology, historical twins, adverse cases and conditions challenging the hypothesis.
- **Research explorer:** historical case library, event categories, pattern evidence and comparisons.
- **Signal history:** prior screens, pending and matured outcomes, calibration and benchmark comparisons.
- **Data administration:** provider settings, credential status (never secrets), collection jobs, quality reports, backfill and rerun controls.

For example, a silver ETF might be flagged because pre-entry features resemble historical commodity recovery periods. The application must display loss cases, actual evidence, benchmark and reasons why the match may be misleading. This example is illustrative, not a current signal.

## 8. Non-functional requirements

| ID | Priority | Requirement |
|---|---|---|
| NFR-01 | Must | Reproducibility: identical point-in-time data, configuration and model version shall reproduce deterministic baseline results. Capture dataset snapshots or equivalent lineage and applicable random seeds. |
| NFR-02 | Must | Security: use environment variables or secret mechanisms; never hardcode or log credentials. Restrict administrative actions and default to protected local deployment. |
| NFR-03 | Must | Data governance: respect provider terms, access limits and applicable retention/deletion requirements. Do not bypass paywalls, access controls or quotas. |
| NFR-04 | Must | Reliability: isolate failed jobs, preserve valid data, prevent unsafe overlapping runs, retry transient failures and support recoverable backups. No silent stale-data display. |
| NFR-05 | Must | Usability: responsive browser UI, readable charts/tables, accessible labels and keyboard navigation, clear loading/empty/error states. |
| NFR-06 | Must | Maintainability: modular provider, feature, event, research, screening, API and UI layers; versioned migrations and documented extension interfaces. |
| NFR-07 | Must | Observability: service health checks, structured logs, job durations, provider/error status, record counts and freshness indicators. |
| NFR-08 | Must | Agree measurable performance on a stated reference host. Proposed benchmark: screen 1,000 instruments using stored daily data within 15 minutes; load paginated dashboard within 3 seconds after results are available. Record actual measured performance. |
| NFR-09 | Must | Provide synthetic demo mode with conspicuous labelling. Live mode must not silently substitute synthetic records for missing data. |
| NFR-10 | Should | Configurable LLM provider or local model, with cost/token controls and rules-based fallback. AI-generated descriptions must trace to evidence and not override quantitative validation. |

Public or commercial distribution, personalised rankings, applicable financial regulation and licensing obligations require separate review before launch. MarketEcho is intended as an investment research tool, not automated trading or a guarantee of returns.

## 9. Architecture and technical delivery constraints

Separate ingestion, persistent storage, analytics, event enrichment, screening, application API and browser interface. A scheduled worker shall operate independently of whether the UI is open. Feature generation, backtests and screens shall primarily use collected local data.

Suggested implementation (not binding except for Docker requirements): Python for ingestion/analytics, FastAPI or equivalent, PostgreSQL for persistence and operational metadata, Parquet/DuckDB for analytical workloads if appropriate, and React or equivalent for the UI. An external AI service may be optional. Final technology choices shall be justified and any dependency on paid services documented.

### 9.1 Mandatory Docker requirements

| ID | Requirement |
|---|---|
| DEP-01 | Deliver complete source code with Dockerfile(s), dependency manifests and lockfiles, and Docker Compose configuration capable of building and starting the complete application. |
| DEP-02 | Include UI/API, background collection/screening worker and scheduler, and durable database/analytics storage services. Combine roles only where justified and observable. |
| DEP-03 | Include .dockerignore, .env.example (placeholders only), .gitignore, configuration templates, entrypoint/startup scripts, database migrations/initialisation and demo data or generator. No real credentials in source code. |
| DEP-04 | Use persistent named volumes, documented backup/restore, health checks, restart policies and readiness dependencies. Container restart must not erase saved data. |
| DEP-05 | Bind the local service to a documented host port (proposed 8080) and restrict network exposure. Use least privilege where practical; document host requirements and upgrades. |
| DEP-06 | Provide a single documented start sequence using Docker Compose v2. No separate application language runtime or database installation on the host shall be required beyond Docker and documented prerequisites. |
| DEP-07 | Include complete README instructions: install/build, configuration, live/demo mode, provider credentials, first boot, backfill, manual/scheduled scans, logs, health, tests, stop/restart, backup/restore, upgrade and troubleshooting. |
| DEP-08 | Include automated tests and instructions for executing them in the container environment. Provide a demo configuration that needs no external data or AI credentials after image build. |

### 9.2 Required repository contents

Equivalent structure is acceptable provided all functions are supplied:

- README.md — setup, run commands, administration, troubleshooting and operational instructions.
- compose.yaml or docker-compose.yml, Dockerfile(s), .dockerignore, .env.example, .gitignore.
- Backend/API, data connectors, collector, scheduler, analytics and screening engine source code.
- Frontend source and dependency manifests/lockfiles.
- Database schemas and migrations, configuration templates, demo data or generator.
- Operational scripts or documented commands for initialisation, backfill, screening, backup/restore and tests.
- Automated tests and documentation of providers, model/scoring methodology, limits, and data licensing assumptions.

### 9.3 Run instructions contract

The README shall specify commands verified on a clean supported host. Example interface (the actual implementation shall document correct service names, port and configuration):

1. Install Docker Engine or Docker Desktop with Docker Compose v2; obtain repository and enter its root directory.
2. Copy .env.example to .env; select demo mode. Configure API credentials only for authorised live providers.
3. Run docker compose up --build -d.
4. Run docker compose ps; confirm required services are healthy. Open http://localhost:8080 or the documented URL.
5. Run the documented bootstrap/backfill command or UI action, inspect progress and trigger a screen.
6. Use docker compose logs -f for logs. Run the documented containerised test command.
7. Stop services with docker compose down; restart with docker compose up -d. Document a separate destructive reset with an explicit warning about persistent volume deletion.

These are proposed interface examples, not commands verified against an existing implementation. README and final Docker configuration must agree. Internet and provider keys for live collection must be explicit prerequisites; demo mode must not need live provider keys.

## 10. Acceptance and validation

All Must requirements shall be traceable to repeatable tests or documented demonstrations. Synthetic tests prove mechanics, not investment efficacy.

| ID | Required acceptance result |
|---|---|
| AC-01 | On a clean Docker-capable host, follow README. Containers build/start, required services become healthy and the app opens at the documented URL. Demo requires no purchased services or credentials. |
| AC-02 | Import fixed synthetic fixtures including multiple assets, news, corporate actions, missing observations and losses. Verify validation, deduplication, provenance and quality flags against expected results. |
| AC-03 | Run authorised live ingestion; reconcile sampled retrieved data and timestamps against sources and display coverage, limits and failures. No fabricated live fallback. |
| AC-04 | Run historical analysis on fixtures with independently calculated returns, drawdowns, fees and FX. Verify all four horizons, including wins and losses. |
| AC-05 | Demonstrate that future news, revised macro releases and future labels are not used at entry. Demonstrate time-ordered holdout, overlap controls and benchmark tests. |
| AC-06 | Run manual/daily screens. Verify deterministic baseline rank, filters, explanations, evidence links, downside metrics, low-confidence flags and no-opportunity behaviour. |
| AC-07 | Simulate timeout, interrupted retrieval and duplicate ingestion. Verify retry, resume, idempotency, warnings and preservation of last valid data. |
| AC-08 | Record a signal and simulate horizon maturity. Verify outcome calculation refers to the original locked decision snapshot without rewriting the prediction. |
| AC-09 | Restart services and restore a documented backup. Verify data, configuration and signal history survive restart and restore. |
| AC-10 | Inspect repository for required Docker files, instructions, migrations, dependency lockfiles, tests and secret hygiene. Run tests in Docker and verify performance on the agreed reference workload. |
| AC-11 | Present a live-data research report and strictly out-of-sample historical evaluation with uncertainty, sample sizes, controls, costs, benchmarks and limitations. No minimum return is guaranteed. |

## 11. Implementation roadmap

1. Foundation: repository, Docker deployment, persistent storage, instrument master, provider contracts, source register, demo fixtures and tests.
2. Data collection: permitted price, event and macro connectors; backfill, incremental updates, administration and quality control.
3. Historical research: point-in-time features, historical outcomes, exceptional cases, historical twins, risk estimates and model evaluation.
4. Screening MVP: scheduled worker, explainable ranking, dashboard, evidence details, watchlist/export, signal history and acceptance testing.
5. Expansion: broader verified Moomoo universe; additional fundamental and asset-specific datasets, Ripple Effect, rotation and other separately tested models.

## 12. Open decisions and dependencies

- Approve MVP instrument list, actual supported exchanges, benchmarks, risk/return criteria, ranking methodology and minimum evidence.
- Confirm permitted providers, historical depth, licence rights, recurring cost budget, API quotas and availability of historical/delisted securities.
- Decide personal use vs future commercial distribution, single-user vs authenticated multi-user mode and hosting environment.
- Agree transaction-cost assumptions, reference infrastructure, screening cadence, performance criteria and strict holdout protocol.
- Review applicable regulatory, security and data protection requirements before commercial launch; agree optional AI providers and cost limits.

**Definition of done:** complete and functioning Dockerised source repository, configuration and verified operating instructions; successful mandatory acceptance tests; working synthetic demo and permitted live-data workflow; documented methodology, research limitations and coverage gaps. This document does not imply completed software development, approved data subscriptions or proven investment profitability.
