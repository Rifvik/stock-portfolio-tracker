# Global Stock Portfolio Tracker

> **NEW in v2 (`rust-tauri/`):** Native **Rust + Tauri v2** rewrite (**6.40 MB** single `.exe`, zero Python/PySide6/pandas) with concurrent async Yahoo Finance & FX fetching, pure-Rust `calamine` Excel/CSV import, **Annualized XIRR**, **Regional Capital Gains Tax Estimator** (India STCG/LTCG, US, Singapore 0%), live **US/IN/SG Market Hours**, **System Tray Price Alerts**, inline 30D sparklines, and **Historical Benchmark Charts** (`^GSPC`, `^NSEI`, `^STI`) — 100% compatible with your existing `%APPDATA%\StockPortfolioTracker\portfolio.db`. Build directly with `cd rust-tauri\src-tauri && cargo build --release`.

[![Latest Release](https://img.shields.io/github/v/release/Rifvik/stock-portfolio-tracker?color=00c853&label=Download%20.exe)](https://github.com/Rifvik/stock-portfolio-tracker/releases/latest)

A cross-platform Windows desktop application for tracking stock portfolios across **US, India (NSE/BSE), and Singapore (SGX)** markets.

[![Download StockPortfolioTracker.exe](https://img.shields.io/badge/Download-StockPortfolioTracker.exe%20(v1.0.0)-blue?style=for-the-badge&logo=windows)](https://github.com/Rifvik/stock-portfolio-tracker/releases/download/v1.0.0/StockPortfolioTracker.exe)

![Stock Portfolio Tracker Demo](assets/demo.png)

Built with **Python + PySide6 (Qt)**, powered by **Yahoo Finance**, and packaged as a standalone `.exe` via PyInstaller.

---

## Features

| Feature | Details |
|---|---|
| **Global Markets** | US (AAPL, NVDA), India NSE (RELIANCE.NS), India BSE (500325.BO), Singapore (D05.SI) |
| **Live Quotes** | Yahoo Finance — free, no API key required |
| **P&L Tracking** | Unrealized P&L ($ and %), daily change per position |
| **Currency Conversion** | USD / SGD / INR portfolio normalization with live forex |
| **Async Refresh** | QThread-based — GUI never freezes |
| **Offline Mode** | Falls back to local JSON cache on network failure |
| **Local Storage** | SQLite in `%APPDATA%\StockPortfolioTracker\` |
| **Export / Import** | Export to CSV & Import from CSV or Excel (`.xlsx`/`.xls`) files |
| **Dark Theme** | Deep navy + emerald accent, full Qt stylesheet |

---

## Project Structure

```
stock_portfolio_tracker/
├── main.py                     # Entry point
├── requirements.txt
├── build.bat                   # PyInstaller build script
├── check_imports.py            # Import smoke test
├── assets/
│   ├── icon.ico
│   └── demo.png
├── app/
│   ├── models.py               # Dataclasses
│   ├── database.py             # SQLite CRUD
│   ├── api.py                  # yfinance wrapper + forex
│   ├── worker.py               # QThread workers
│   └── gui/
│       ├── main_window.py      # Root window
│       ├── portfolio_table.py  # Color-coded table
│       ├── add_edit_dialog.py  # Add/Edit modal
│       ├── summary_bar.py      # KPI banner
│       └── styles.py           # Qt dark stylesheet
└── tests/
    └── test_api.py             # US/IN/SG market validation
```

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the app

```bash
python main.py
```

### 3. Run API tests

```bash
python tests/test_api.py
```

### 4. Build the .exe

```bat
build.bat
```

The executable will be created at `dist\StockPortfolioTracker.exe`.

---

## Supported Ticker Formats

| Market | Example | Suffix |
|---|---|---|
| US NYSE/NASDAQ | `AAPL`, `NVDA`, `TSLA` | *(none)* |
| India NSE | `RELIANCE.NS`, `INFY.NS` | `.NS` |
| India BSE | `500325.BO` | `.BO` |
| Singapore SGX | `D05.SI`, `O39.SI` | `.SI` |
| UK LSE | `BARC.L` | `.L` |
| Hong Kong | `0700.HK` | `.HK` |

---

## Data Storage

- **Database**: `%APPDATA%\StockPortfolioTracker\portfolio.db`
- **Quote Cache**: `%APPDATA%\StockPortfolioTracker\quotes_cache.json`

---

## Notes

- Yahoo Finance data is **delayed** (15-20 minutes for most markets).
- No API key required.
- The app works **offline** using the last successful quote cache.
