# NOVA Stocks

A minimalist, translucent Windows desktop app for stock watchlists and portfolio tracking.

## Features

- Dark glassmorphism floating window, draggable and always on top.
- Editable watchlist with latest available one-minute price and daily percentage change (daily-close fallback).
- Portfolio positions with ticker, share quantity, average cost and currency.
- Calculates invested capital, market value and unrealized profit/loss when a quote is available.
- Stores your watchlist and portfolio locally in `%LOCALAPPDATA%\\NOVAStocks\\portfolio.json`.
- Add, edit and delete portfolio positions.
- Refresh quotes manually or automatically every 60 seconds.
- Optional Windows startup shortcut.

## Data source and limitations

Market data is retrieved through `yfinance` from Yahoo Finance. This is an unofficial third-party interface: availability, rate limits, quote delays, symbols and coverage can vary. This initial version uses the latest available one-minute intraday data when supplied by Yahoo Finance, falling back to the latest daily close. This is not a guaranteed real-time feed; delayed, incomplete or unavailable data may occur. A missing quote is shown as N/A; the app never fabricates market prices.

Portfolio positions can carry a currency label. The summary totals are displayed only when all positions use the same currency; mixed-currency totals are intentionally suppressed. No FX conversion is performed.

## Requirements

- Windows 10/11 (64-bit)
- Python 3.10+

## Install

1. Clone or download the repository.
2. Install Python 3.10+ from https://www.python.org/downloads/windows/ (enable the Python launcher).
3. Run `install.bat`.
4. Run `run.bat`.

## Start with Windows

- Run `enable_startup.bat` once to launch NOVA Stocks when you sign in.
- Run `disable_startup.bat` to remove the startup shortcut.

## Data privacy

Your positions and watchlist are saved locally on your PC. The app does not upload your personal holdings to this repository. Ticker symbols are sent to Yahoo Finance when requesting market quotes.

## Tests

Run `test.bat` after installation to execute both unit and GUI end-to-end tests. The suite uses Python unittest and Qt's offscreen platform; it does not require a Yahoo Finance connection.

**Unit tests** cover profit/loss calculations, missing quotes, mixed currencies, default data, JSON persistence and corrupted files.

**End-to-end tests** launch the actual Qt window and exercise watchlist rendering, adding/removing tickers, adding/editing/deleting portfolio positions, summary rendering and tab navigation. Quote responses and confirmation dialogs are controlled in tests so results are deterministic.

## Development

```powershell
py -3 -m venv .venv
.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python nova_stocks.py
```

## License

No license has been specified yet. All rights reserved by the author unless a license is added.
