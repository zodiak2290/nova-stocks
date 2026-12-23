from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yfinance as yf
from PySide6.QtCore import Qt, QTimer, QPoint, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QLinearGradient, QFont
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QFormLayout,
    QLineEdit, QDoubleSpinBox, QMessageBox, QTabWidget, QAbstractItemView
)

APP_DIR = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "NOVAStocks"
DATA_FILE = APP_DIR / "portfolio.json"
DEFAULT_WATCHLIST = ["NVDA", "PLTR", "MSFT", "AAPL", "GOOGL", "ASML", "TSLA"]


def money(value: float, currency: str = "USD") -> str:
    return f"{currency} {value:,.2f}"


def calculate_position_metrics(position: dict[str, Any], quote: dict[str, Any] | None) -> dict[str, float | None]:
    """Calculate cost, market value and unrealized P/L for one position."""
    quantity = float(position["quantity"])
    cost = quantity * float(position["avg_price"])
    price = quote.get("price") if quote else None
    if price is None:
        return {"cost": cost, "price": None, "value": None, "pnl": None}
    market_price = float(price)
    value = quantity * market_price
    return {"cost": cost, "price": market_price, "value": value, "pnl": value - cost}


def calculate_portfolio_summary(positions: list[dict[str, Any]], quotes: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return aggregate totals only when quotes and currencies are consistent."""
    currencies = {p.get("currency", "USD").upper() for p in positions}
    one_currency = len(currencies) <= 1
    currency = next(iter(currencies), "USD")
    metrics = [calculate_position_metrics(p, quotes.get(p["symbol"])) for p in positions]
    all_priced = all(item["value"] is not None for item in metrics)
    total_cost = sum(float(item["cost"]) for item in metrics)
    total_value = sum(float(item["value"]) for item in metrics if item["value"] is not None)
    return {
        "currency": currency if one_currency else None,
        "mixed_currencies": not one_currency,
        "all_priced": all_priced,
        "total_cost": total_cost if one_currency else None,
        "total_value": total_value if one_currency and all_priced else None,
        "pnl": total_value - total_cost if one_currency and all_priced else None,
    }


def load_data() -> dict[str, Any]:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        return {"watchlist": DEFAULT_WATCHLIST, "positions": []}
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Invalid portfolio file")
        data.setdefault("watchlist", DEFAULT_WATCHLIST)
        data.setdefault("positions", [])
        return data
    except (OSError, json.JSONDecodeError, ValueError):
        return {"watchlist": DEFAULT_WATCHLIST, "positions": []}


def save_data(data: dict[str, Any]) -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    temp = DATA_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temp.replace(DATA_FILE)


class GlassPanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("glassPanel")
        self.setStyleSheet("""
            QFrame#glassPanel {
                background: rgba(37, 44, 57, 150);
                border: 1px solid rgba(205, 218, 238, 42);
                border-radius: 13px;
            }
        """)


class SummaryCard(GlassPanel):
    def __init__(self, title: str, accent: str):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(5)
        self.title = QLabel(title.upper())
        self.title.setStyleSheet("color:#8b95a5;font-size:9px;font-weight:700;letter-spacing:1px;border:none;")
        self.value = QLabel("--")
        self.value.setStyleSheet(f"color:{accent};font-size:23px;font-weight:700;border:none;")
        self.sub = QLabel("")
        self.sub.setStyleSheet("color:#8b95a5;font-size:9px;border:none;")
        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.sub)


class PositionDialog(QDialog):
    def __init__(self, parent=None, position=None):
        super().__init__(parent)
        self.setWindowTitle("Add position" if position is None else "Edit position")
        self.setModal(True)
        self.setMinimumWidth(320)
        self.setStyleSheet("""
            QDialog { background:#171c25; color:#edf1f7; }
            QLabel { color:#aeb8c8; }
            QLineEdit, QDoubleSpinBox {
                background:#232b38; color:#edf1f7; border:1px solid #394456;
                border-radius:7px; padding:7px;
            }
        """)
        form = QFormLayout(self)
        self.symbol = QLineEdit(position.get("symbol", "") if position else "")
        self.symbol.setPlaceholderText("e.g. NVDA")
        self.quantity = QDoubleSpinBox()
        self.quantity.setDecimals(6)
        self.quantity.setMaximum(1_000_000_000)
        self.quantity.setMinimum(0.000001)
        self.avg = QDoubleSpinBox()
        self.avg.setDecimals(6)
        self.avg.setMaximum(1_000_000_000)
        self.avg.setMinimum(0.000001)
        self.currency = QLineEdit(position.get("currency", "USD") if position else "USD")
        if position:
            self.quantity.setValue(float(position["quantity"]))
            self.avg.setValue(float(position["avg_price"]))
        form.addRow("Ticker", self.symbol)
        form.addRow("Quantity", self.quantity)
        form.addRow("Average cost / share", self.avg)
        form.addRow("Currency", self.currency)
        buttons = QHBoxLayout()
        save = QPushButton("Save position")
        save.clicked.connect(self.accept)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        form.addRow(buttons)

    def values(self):
        symbol = self.symbol.text().strip().upper()
        currency = self.currency.text().strip().upper() or "USD"
        if not symbol or not symbol.replace(".", "").replace("-", "").isalnum():
            raise ValueError("Enter a valid ticker symbol.")
        return {
            "symbol": symbol,
            "quantity": self.quantity.value(),
            "avg_price": self.avg.value(),
            "currency": currency,
        }


class QuoteWorker(QThread):
    result_ready = Signal(dict, str)

    def __init__(self, symbols: list[str], parent=None):
        super().__init__(parent)
        self.symbols = symbols

    def run(self):
        quotes: dict[str, dict[str, Any]] = {}
        try:
            daily_data = yf.download(
                tickers=" ".join(self.symbols),
                period="5d",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                progress=False,
                threads=True,
            )
            intraday_data = yf.download(
                tickers=" ".join(self.symbols),
                period="1d",
                interval="1m",
                group_by="ticker",
                auto_adjust=True,
                progress=False,
                threads=True,
            )

            for symbol in self.symbols:
                try:
                    daily_frame = daily_data[symbol] if len(self.symbols) > 1 else daily_data
                    daily_close = daily_frame["Close"].dropna()
                    if daily_close.empty:
                        continue
                    previous_close = (
                        float(daily_close.iloc[-2])
                        if len(daily_close) >= 2
                        else float(daily_close.iloc[-1])
                    )

                    intraday_frame = intraday_data[symbol] if len(self.symbols) > 1 else intraday_data
                    intraday_close = intraday_frame["Close"].dropna()
                    if not intraday_close.empty:
                        price = float(intraday_close.iloc[-1])
                        quote_date = str(intraday_close.index[-1])
                    else:
                        price = float(daily_close.iloc[-1])
                        quote_date = str(daily_close.index[-1])

                    change = ((price - previous_close) / previous_close * 100) if previous_close else 0.0
                    quotes[symbol] = {
                        "price": price,
                        "change": change,
                        "date": quote_date,
                    }
                except (KeyError, TypeError, ValueError, IndexError):
                    continue
            self.result_ready.emit(quotes, "")
        except Exception as exc:
            self.result_ready.emit({}, f"{type(exc).__name__}: {exc}")


class NovaStocks(QWidget):
    def __init__(self):
        super().__init__()
        self.data = load_data()
        self.quotes: dict[str, dict[str, Any]] = {}
        self.drag_position: QPoint | None = None
        self.setWindowTitle("NOVA Stocks")
        self.setMinimumSize(720, 610)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._build_ui()
        self.refresh_quotes()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_quotes)
        self.timer.start(60_000)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0, QColor(30, 36, 48, 232))
        gradient.setColorAt(0.55, QColor(16, 20, 28, 226))
        gradient.setColorAt(1, QColor(25, 31, 42, 234))
        painter.setPen(QPen(QColor(210, 225, 245, 58), 1))
        painter.setBrush(QBrush(gradient))
        painter.drawRoundedRect(rect, 18, 18)
        painter.setPen(QPen(QColor(235, 243, 255, 36), 1))
        painter.drawLine(20, 2, self.width() - 20, 2)
        painter.end()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 15, 18, 17)
        root.setSpacing(12)

        header = QHBoxLayout()
        brand_box = QVBoxLayout()
        brand_box.setSpacing(1)
        brand = QLabel("NOVA STOCKS")
        brand.setStyleSheet("color:#edf1f7;font-size:18px;font-weight:800;letter-spacing:2px;")
        subtitle = QLabel("MARKET WATCH  /  PORTFOLIO")
        subtitle.setStyleSheet("color:#778394;font-size:9px;font-weight:700;letter-spacing:1px;")
        brand_box.addWidget(brand)
        brand_box.addWidget(subtitle)
        header.addLayout(brand_box)
        header.addStretch()
        self.market_status = QLabel("● CONNECTING")
        self.market_status.setStyleSheet("color:#f2c38b;font-size:9px;font-weight:700;")
        header.addWidget(self.market_status)
        minimize = self._button("—")
        minimize.clicked.connect(self.showMinimized)
        close = self._button("×")
        close.clicked.connect(self.close)
        header.addWidget(minimize)
        header.addWidget(close)
        root.addLayout(header)

        cards = QHBoxLayout()
        self.total_card = SummaryCard("Portfolio value", "#edf1f7")
        self.cost_card = SummaryCard("Invested capital", "#9bb7ed")
        self.pnl_card = SummaryCard("Unrealized P/L", "#8bd5a8")
        for card in (self.total_card, self.cost_card, self.pnl_card):
            cards.addWidget(card)
        root.addLayout(cards)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border:0; }
            QTabBar::tab { color:#8692a3; background:transparent; padding:9px 15px; font-weight:700; }
            QTabBar::tab:selected { color:#8bd5a8; border-bottom:2px solid #8bd5a8; }
        """)
        self.watch_table = self._table(["TICKER", "PRICE", "CHANGE", "MARKET"])
        self.port_table = self._table(["TICKER", "SHARES", "AVG COST", "PRICE", "VALUE", "P/L"])
        self.tabs.addTab(self.watch_table, "Watchlist")
        self.tabs.addTab(self.port_table, "My portfolio")
        root.addWidget(self.tabs, 1)

        actions = QHBoxLayout()
        self.add_watch_btn = self._button("+ Watch")
        self.add_watch_btn.clicked.connect(self.add_watch)
        self.remove_watch_btn = self._button("Remove")
        self.remove_watch_btn.clicked.connect(self.remove_watch)
        self.add_position_btn = self._button("+ Position")
        self.add_position_btn.clicked.connect(self.add_position)
        self.edit_position_btn = self._button("Edit")
        self.edit_position_btn.clicked.connect(self.edit_position)
        self.delete_position_btn = self._button("Delete")
        self.delete_position_btn.clicked.connect(self.delete_position)
        for button in (self.add_watch_btn, self.remove_watch_btn, self.add_position_btn, self.edit_position_btn, self.delete_position_btn):
            actions.addWidget(button)
        actions.addStretch()
        self.refresh_btn = self._button("↻ Refresh")
        self.refresh_btn.clicked.connect(self.refresh_quotes)
        actions.addWidget(self.refresh_btn)
        root.addLayout(actions)

        footer = QHBoxLayout()
        self.footer = QLabel("Quotes are provided by Yahoo Finance via yfinance. Delays and availability may vary.")
        self.footer.setStyleSheet("color:#778394;font-size:9px;")
        footer.addWidget(self.footer)
        root.addLayout(footer)

    def _table(self, headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setAlternatingRowColors(False)
        table.setStyleSheet("""
            QTableWidget {
                background:rgba(18,22,30,90); color:#e6ebf3;
                gridline-color:rgba(160,175,198,25);
                border:1px solid rgba(205,218,238,30); border-radius:10px;
                selection-background-color:rgba(115,160,190,65);
                font-size:11px;
            }
            QHeaderView::section {
                background:rgba(45,54,69,170); color:#8995a6;
                border:0; padding:8px; font-size:9px; font-weight:700;
            }
        """)
        return table

    def _button(self, text):
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setStyleSheet("""
            QPushButton {
                color:#dce4ef; background:rgba(105,120,143,48);
                border:1px solid rgba(205,218,238,38); border-radius:8px;
                padding:7px 11px; font-size:10px; font-weight:700;
            }
            QPushButton:hover { background:rgba(130,150,180,85); }
        """)
        return button

    def refresh_quotes(self):
        if getattr(self, "quote_worker", None) and self.quote_worker.isRunning():
            return
        symbols = sorted(set(
            self.data.get("watchlist", [])
            + [position["symbol"] for position in self.data.get("positions", [])]
        ))
        if not symbols:
            self.market_status.setText("● NO SYMBOLS")
            self._render()
            return
        self.market_status.setText("● UPDATING")
        self.market_status.setStyleSheet("color:#f2c38b;font-size:9px;font-weight:700;")
        self.refresh_btn.setEnabled(False)
        self.quote_worker = QuoteWorker(symbols, self)
        self.quote_worker.result_ready.connect(self._quotes_loaded)
        self.quote_worker.start()

    def _quotes_loaded(self, quotes: dict[str, dict[str, Any]], error: str):
        self.refresh_btn.setEnabled(True)
        if error:
            self.market_status.setText("● OFFLINE")
            self.market_status.setStyleSheet("color:#ef8f8f;font-size:9px;font-weight:700;")
            self.footer.setText(
                f"Quote update failed ({error}). Previously retrieved quotes may be stale."
            )
        elif quotes:
            self.quotes.update(quotes)
            self.market_status.setText("● QUOTES LOADED")
            self.market_status.setStyleSheet("color:#8bd5a8;font-size:9px;font-weight:700;")
            self.footer.setText(
                "Yahoo Finance · Latest available daily close · Not guaranteed real-time · Refreshes every 60 sec"
            )
        else:
            self.market_status.setText("● NO QUOTES")
            self.market_status.setStyleSheet("color:#f2c38b;font-size:9px;font-weight:700;")
            self.footer.setText("No quotes were returned. Check ticker symbols or try again later.")
        self._render()

    def _render(self):
        self.watch_table.setRowCount(0)
        for symbol in self.data.get("watchlist", []):
            quote = self.quotes.get(symbol, {})
            row = self.watch_table.rowCount()
            self.watch_table.insertRow(row)
            values = [
                symbol,
                money(quote["price"]) if "price" in quote else "N/A",
                f'{quote["change"]:+.2f}%' if "change" in quote else "N/A",
                quote.get("date", "—")
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 2 and "change" in quote:
                    item.setForeground(QColor("#8bd5a8" if quote["change"] >= 0 else "#ef8f8f"))
                self.watch_table.setItem(row, col, item)

        self.port_table.setRowCount(0)
        total_value = total_cost = 0.0
        for position in self.data.get("positions", []):
            symbol = position["symbol"]
            qty = float(position["quantity"])
            avg = float(position["avg_price"])
            quote = self.quotes.get(symbol, {})
            price = quote.get("price")
            cost = qty * avg
            value = qty * price if price is not None else None
            pnl = value - cost if value is not None else None
            total_cost += cost
            if value is not None:
                total_value += value
            row = self.port_table.rowCount()
            self.port_table.insertRow(row)
            values = [
                symbol, f"{qty:g}", money(avg, position.get("currency", "USD")),
                money(price, position.get("currency", "USD")) if price is not None else "N/A",
                money(value, position.get("currency", "USD")) if value is not None else "N/A",
                money(pnl, position.get("currency", "USD")) if pnl is not None else "N/A"
            ]
            for col, value_text in enumerate(values):
                item = QTableWidgetItem(value_text)
                if col == 5 and pnl is not None:
                    item.setForeground(QColor("#8bd5a8" if pnl >= 0 else "#ef8f8f"))
                self.port_table.setItem(row, col, item)

        positions = self.data.get("positions", [])
        summary = calculate_portfolio_summary(positions, self.quotes)
        currency = summary["currency"]
        if summary["mixed_currencies"]:
            self.total_card.value.setText("Mixed currencies")
            self.total_card.sub.setText("Totals require one currency")
            self.cost_card.value.setText("Mixed currencies")
        else:
            self.total_card.value.setText(
                money(summary["total_value"], currency) if summary["all_priced"] else "Partial data"
            )
            self.total_card.sub.setText(
                "Market value of positions" if summary["all_priced"] else "Market value · priced positions only"
            )
            self.cost_card.value.setText(money(summary["total_cost"], currency))
        pnl_value = summary["pnl"]
        self.pnl_card.value.setText(money(pnl_value, currency) if pnl_value is not None else "N/A")
        self.pnl_card.value.setStyleSheet(
            f"color:{'#8bd5a8' if pnl_value is None or pnl_value >= 0 else '#ef8f8f'};font-size:23px;font-weight:700;border:none;"
        )
        self.pnl_card.sub.setText("Unrealized P/L · priced positions only")

    def add_watch(self):
        symbol, ok = self._ask_text("Add ticker", "Ticker symbol (e.g. AMD):")
        if ok and symbol:
            symbol = symbol.strip().upper()
            if symbol not in self.data["watchlist"]:
                self.data["watchlist"].append(symbol)
                save_data(self.data)
                self.refresh_quotes()

    def remove_watch(self):
        row = self.watch_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select a ticker", "Select a watchlist row first.")
            return
        symbol = self.watch_table.item(row, 0).text()
        self.data["watchlist"].remove(symbol)
        save_data(self.data)
        self._render()

    def add_position(self):
        dialog = PositionDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                position = dialog.values()
            except ValueError as exc:
                QMessageBox.warning(self, "Invalid position", str(exc))
                return
            self.data["positions"].append(position)
            save_data(self.data)
            self.refresh_quotes()

    def edit_position(self):
        row = self.port_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select a position", "Select a portfolio row first.")
            return
        position = self.data["positions"][row]
        dialog = PositionDialog(self, position)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.data["positions"][row] = dialog.values()
            except ValueError as exc:
                QMessageBox.warning(self, "Invalid position", str(exc))
                return
            save_data(self.data)
            self.refresh_quotes()

    def delete_position(self):
        row = self.port_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select a position", "Select a portfolio row first.")
            return
        position = self.data["positions"][row]
        answer = QMessageBox.question(self, "Delete position", f"Delete {position['symbol']} from your portfolio?")
        if answer == QMessageBox.StandardButton.Yes:
            del self.data["positions"][row]
            save_data(self.data)
            self._render()

    @staticmethod
    def _ask_text(title, prompt):
        from PySide6.QtWidgets import QInputDialog
        return QInputDialog.getText(None, title, prompt)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.drag_position is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.drag_position = None
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("NOVA Stocks")
    window = NovaStocks()
    window.move(50, 50)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
