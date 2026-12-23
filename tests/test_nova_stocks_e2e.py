import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPushButton

import nova_stocks as app


class NovaStocksEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.saved = []
        self.load_patch = patch.object(app, "load_data", return_value={
            "watchlist": ["NVDA"], "positions": []
        })
        self.save_patch = patch.object(
            app, "save_data",
            side_effect=lambda data: self.saved.append({
                "watchlist": list(data["watchlist"]),
                "positions": [dict(p) for p in data["positions"]],
            }),
        )
        self.refresh_patch = patch.object(app.NovaStocks, "refresh_quotes", autospec=True)
        self.load_patch.start()
        self.save_patch.start()
        self.refresh_patch.start()
        self.window = app.NovaStocks()
        self.window.quotes = {
            "NVDA": {"price": 120.0, "change": 2.5, "date": "test-date"},
            "AMD": {"price": 80.0, "change": -1.2, "date": "test-date"},
        }
        self.window._render()
        self.window.show()
        self.qt_app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.qt_app.processEvents()
        self.refresh_patch.stop()
        self.save_patch.stop()
        self.load_patch.stop()

    def _fill_position_dialog(self, symbol, quantity, avg_price, currency="USD"):
        def fill():
            dialog = self.qt_app.activeModalWidget()
            self.assertIsInstance(dialog, app.PositionDialog)
            dialog.symbol.setText(symbol)
            dialog.quantity.setValue(quantity)
            dialog.avg.setValue(avg_price)
            dialog.currency.setText(currency)
            button = next(
                item for item in dialog.findChildren(QPushButton)
                if item.text() == "Save position"
            )
            button.click()
        QTimer.singleShot(0, fill)

    def test_watchlist_renders_ticker_and_quote(self):
        self.assertEqual(self.window.watch_table.rowCount(), 1)
        self.assertEqual(self.window.watch_table.item(0, 0).text(), "NVDA")
        self.assertEqual(self.window.watch_table.item(0, 1).text(), "USD 120.00")
        self.assertEqual(self.window.watch_table.item(0, 2).text(), "+2.50%")

    def test_add_and_remove_watchlist_ticker(self):
        with patch.object(app.NovaStocks, "_ask_text", return_value=(" AMD ", True)):
            self.window.add_watch()
        self.assertEqual(self.window.data["watchlist"], ["NVDA", "AMD"])
        self.assertEqual(self.window.watch_table.rowCount(), 2)
        self.window.watch_table.selectRow(1)
        self.window.remove_watch()
        self.assertEqual(self.window.data["watchlist"], ["NVDA"])
        self.assertEqual(self.window.watch_table.rowCount(), 1)
        self.assertGreaterEqual(len(self.saved), 2)

    def test_add_edit_and_delete_portfolio_position(self):
        self._fill_position_dialog("NVDA", 2, 100)
        self.window.add_position()
        self.assertEqual(len(self.window.data["positions"]), 1)
        self.assertEqual(self.window.port_table.item(0, 0).text(), "NVDA")
        self.assertEqual(self.window.port_table.item(0, 4).text(), "USD 240.00")
        self.assertEqual(self.window.pnl_card.value.text(), "USD 40.00")

        self.window.port_table.selectRow(0)
        self._fill_position_dialog("NVDA", 3, 100)
        self.window.edit_position()
        self.assertEqual(self.window.data["positions"][0]["quantity"], 3.0)
        self.assertEqual(self.window.port_table.item(0, 1).text(), "3")
        self.assertEqual(self.window.port_table.item(0, 4).text(), "USD 360.00")

        self.window.port_table.selectRow(0)
        with patch.object(app.QMessageBox, "question", return_value=app.QMessageBox.StandardButton.Yes):
            self.window.delete_position()
        self.assertEqual(self.window.data["positions"], [])
        self.assertEqual(self.window.port_table.rowCount(), 0)

    def test_tab_navigation(self):
        self.window.tabs.setCurrentIndex(1)
        self.assertEqual(self.window.tabs.tabText(1), "My portfolio")
        self.window.tabs.setCurrentIndex(0)
        self.assertEqual(self.window.tabs.tabText(0), "Watchlist")


if __name__ == "__main__":
    unittest.main(verbosity=2)
