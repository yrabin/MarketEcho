# Stage 1 requirement (frozen)

Approved by the sponsor before the build. It does not change during stage 1.

**Question:** do historical twins help judge ETFs better than simple alternatives?

| Item | Scope |
|---|---|
| Build | Docker setup, synthetic demo data, data adapters, signal log, historical twin study, automated tests, report |
| Universe | 50-80 US-listed broad, sector and country ETFs (plus gold and silver ETFs) |
| Not included | Web dashboard, weekly digest, news, single stocks, S-REITs |
| Main test | 1-month horizon; 3, 6 and 12 months reported, not decisive |
| Data | yfinance, personal prototype use only |
| Use | Personal, not for distribution |

**Pass rule (ranking):** twins beat 12-1 momentum and placebos, and still do without 2020.

**Downside rule:** twin downside estimates beat recent volatility, otherwise recent volatility is used.

The exact definitions are in `evaluation_protocol.md`. A pass at 1 month says nothing about other horizons.
