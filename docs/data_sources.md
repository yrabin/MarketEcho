# Data sources (stage 1)

| Source | Used for | Status |
|---|---|---|
| Yahoo Finance via yfinance | Daily adjusted prices, USD/SGD | Personal prototype only. The yfinance README says the Yahoo API is intended for personal use. Do not distribute the data or a product built on it. |
| Synthetic generator | Demo and tests | Not market data |

No price data is committed to this repository. Each run stores a dated snapshot locally,
named by its hash, because Yahoo restates adjusted prices over time.

FRED, news and filings are not used in stage 1. Check their terms before adding them.
