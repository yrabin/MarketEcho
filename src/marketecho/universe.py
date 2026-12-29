"""ETF universe for stage 1. Chosen today, so it carries survivorship bias."""

BENCHMARK = "SPY"
FX_SYMBOL = "SGD=X"  # SGD per 1 USD

BROAD = ["SPY", "QQQ", "DIA", "IWM", "MDY", "IWD", "IWF", "EFA", "EEM", "VT"]
SECTOR = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "VNQ",
          "SMH", "IBB", "XBI", "XOP", "XHB", "XRT", "XME", "KBE", "KRE", "ITA",
          "IYT", "IGV"]
COUNTRY = ["EWA", "EWC", "EWG", "EWH", "EWI", "EWJ", "EWL", "EWM", "EWP", "EWQ",
           "EWS", "EWU", "EWW", "EWY", "EWT", "EWZ", "EZA", "FXI", "INDA", "EWD",
           "EWN"]
METALS = ["GLD", "SLV"]

LIVE_UNIVERSE = BROAD + SECTOR + COUNTRY + METALS
DEMO_UNIVERSE = [f"SYN{i:02d}" for i in range(40)]
DEMO_BENCHMARK = DEMO_UNIVERSE[0]
