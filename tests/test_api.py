"""
tests/test_api.py -- Automated ticker validation for US, India, and Singapore markets.

Run with:
    python tests/test_api.py

Each test fetches a real quote and checks:
  - current_price > 0
  - currency is correct for the market
  - no exception is raised
"""
import sys
import os

# Force UTF-8 output on Windows to handle unicode symbols
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import time
from app.api import MarketAPI

BOLD  = "\033[1m"
GREEN = "\033[92m"
RED   = "\033[91m"
CYAN  = "\033[96m"
RESET = "\033[0m"

TEST_CASES = [
    # (description, symbol, expected_currency)
    ("US — Apple Inc.",          "AAPL",        "USD"),
    ("US — NVIDIA Corp.",        "NVDA",        "USD"),
    ("US — Tesla Inc.",          "TSLA",        "USD"),
    ("India NSE — Reliance",     "RELIANCE.NS", "INR"),
    ("India NSE — Infosys",      "INFY.NS",     "INR"),
    ("India BSE -- Reliance",     "RELIANCE.BO",   "INR"),
    ("Singapore — DBS Bank",     "D05.SI",      "SGD"),
    ("Singapore — OCBC Bank",    "O39.SI",      "SGD"),
]

FOREX_CASES = [
    ("USD -> SGD", "USD", "SGD"),
    ("USD -> INR", "USD", "INR"),
    ("SGD -> INR", "SGD", "INR"),
]


def run_quote_tests(api: MarketAPI) -> int:
    """Run quote tests and return number of failures."""
    print(f"\n{BOLD}{CYAN}--- Quote Tests -----------------------------------------------{RESET}")
    failures = 0

    for desc, symbol, exp_ccy in TEST_CASES:
        try:
            t_start = time.time()
            quote = api.get_quote(symbol)
            elapsed = time.time() - t_start

            if quote is None:
                raise ValueError("get_quote returned None")
            if quote.current_price <= 0:
                raise ValueError(f"current_price={quote.current_price} is not > 0")

            cached_note = " (cached)" if quote.is_cached else ""
            print(
                f"  {GREEN}✔{RESET}  {desc:<35} "
                f"{symbol:<15} "
                f"{quote.currency} {quote.current_price:>12,.4f}  "
                f"Δ {quote.day_change_pct:+.2f}%  "
                f"[{elapsed:.1f}s{cached_note}]"
            )

            if quote.currency != exp_ccy and not quote.is_cached:
                print(f"     {RED}⚠ Currency mismatch: got {quote.currency}, expected {exp_ccy}{RESET}")
                failures += 1

        except Exception as exc:
            print(f"  {RED}✘{RESET}  {desc:<35} {symbol:<15} FAILED: {exc}")
            failures += 1

    return failures


def run_forex_tests(api: MarketAPI) -> int:
    """Run forex rate tests and return number of failures."""
    print(f"\n{BOLD}{CYAN}--- Forex Tests -----------------------------------------------{RESET}")
    failures = 0

    for desc, from_c, to_c in FOREX_CASES:
        try:
            t_start = time.time()
            rate = api.get_forex_rate(from_c, to_c)
            elapsed = time.time() - t_start

            if rate <= 0:
                raise ValueError(f"rate={rate} is not > 0")

            print(
                f"  {GREEN}✔{RESET}  {desc:<20} "
                f"1 {from_c} = {rate:>10.4f} {to_c}  [{elapsed:.1f}s]"
            )
        except Exception as exc:
            print(f"  {RED}✘{RESET}  {desc:<20} FAILED: {exc}")
            failures += 1

    return failures


def run_batch_test(api: MarketAPI) -> int:
    """Test batch fetching all symbols at once."""
    print(f"\n{BOLD}{CYAN}--- Batch Fetch Test ------------------------------------------{RESET}")
    all_symbols = [sym for _, sym, _ in TEST_CASES]

    try:
        t_start = time.time()
        results = api.get_quotes_batch(all_symbols)
        elapsed = time.time() - t_start
        fetched = len(results)
        print(
            f"  {GREEN}✔{RESET}  Batch fetched {fetched}/{len(all_symbols)} quotes "
            f"in {elapsed:.2f}s"
        )
        missing = [s for s in all_symbols if s not in results]
        if missing:
            print(f"     {RED}⚠ Missing quotes for: {missing}{RESET}")
            return len(missing)
        return 0
    except Exception as exc:
        print(f"  {RED}✘{RESET}  Batch fetch FAILED: {exc}")
        return 1


def main():
    print(f"\n{BOLD}Global Stock Portfolio Tracker — API Validation Tests{RESET}")
    print("=" * 60)

    api = MarketAPI()
    total_failures = 0

    total_failures += run_quote_tests(api)
    total_failures += run_forex_tests(api)
    total_failures += run_batch_test(api)

    print(f"\n{'=' * 60}")
    if total_failures == 0:
        print(f"{BOLD}{GREEN}All tests passed ✔{RESET}")
        sys.exit(0)
    else:
        print(f"{BOLD}{RED}{total_failures} test(s) failed ✘{RESET}")
        sys.exit(1)


if __name__ == "__main__":
    main()
