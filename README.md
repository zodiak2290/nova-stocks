# NOVA Stocks

A minimalist, translucent Windows desktop app for stock watchlists and portfolio tracking.

## Features

- Dark glassmorphism floating window, draggable and always on top.
- Editable watchlist with ticker, daily close price and daily percentage change.
- Portfolio positions with ticker, share quantity, average cost and currency.
- Calculates invested capital, market value and unrealized profit/loss when a quote is available.
- Stores your watchlist and portfolio locally in `%LOCALAPPDATA%\\NOVAStocks\\portfolio.json`.
- Add, edit and delete portfolio positions.
- Refresh quotes manually or automatically every 60 seconds.
- Optional Windows startup shortcut.

## Data source and limitations

Market data is retrieved through `yfinance` from Yahoo Finance. This is an unofficial third-party interface: availability, rate limits, quote delays, symbols and coverage can vary. This initial version uses the latest available daily close, not a guaranteed real-time quote. A missing quote is shown as N/A; the app never fabricates market prices.

For now, portfolio calculations are per position currency and the summary aggregates the numeric values as USD. Keep positions in the same currency when reading the total summary. Currency conversion and mixed-currency portfolios are planned for a later version.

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

## Development

```powershell
py -3 -m venv .venv
.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python nova_stocks.py
```

## License

No license has been specified yet. All rights reserved by the author unless a license is added.
