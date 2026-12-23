import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nova_stocks as app


class PortfolioCalculationTests(unittest.TestCase):
    def test_position_profit(self):
        result = app.calculate_position_metrics(
            {"symbol": "NVDA", "quantity": 2, "avg_price": 100}, {"price": 125}
        )
        self.assertEqual(result["cost"], 200.0)
        self.assertEqual(result["value"], 250.0)
        self.assertEqual(result["pnl"], 50.0)

    def test_position_loss(self):
        result = app.calculate_position_metrics(
            {"symbol": "PLTR", "quantity": 4, "avg_price": 20}, {"price": 15}
        )
        self.assertEqual(result["pnl"], -20.0)

    def test_missing_quote(self):
        result = app.calculate_position_metrics(
            {"symbol": "AAPL", "quantity": 3, "avg_price": 100}, None
        )
        self.assertEqual(result["cost"], 300.0)
        self.assertIsNone(result["value"])
        self.assertIsNone(result["pnl"])

    def test_portfolio_summary(self):
        positions = [
            {"symbol": "NVDA", "quantity": 2, "avg_price": 100, "currency": "USD"},
            {"symbol": "MSFT", "quantity": 1, "avg_price": 200, "currency": "USD"},
        ]
        result = app.calculate_portfolio_summary(
            positions, {"NVDA": {"price": 125}, "MSFT": {"price": 220}}
        )
        self.assertEqual(result["total_cost"], 400.0)
        self.assertEqual(result["total_value"], 470.0)
        self.assertEqual(result["pnl"], 70.0)
        self.assertTrue(result["all_priced"])

    def test_missing_quote_marks_summary_incomplete(self):
        result = app.calculate_portfolio_summary(
            [{"symbol": "NVDA", "quantity": 2, "avg_price": 100}], {}
        )
        self.assertFalse(result["all_priced"])
        self.assertIsNone(result["total_value"])
        self.assertIsNone(result["pnl"])

    def test_mixed_currencies_suppress_totals(self):
        positions = [
            {"symbol": "NVDA", "quantity": 1, "avg_price": 100, "currency": "USD"},
            {"symbol": "XYZ", "quantity": 1, "avg_price": 100, "currency": "MXN"},
        ]
        result = app.calculate_portfolio_summary(
            positions, {"NVDA": {"price": 110}, "XYZ": {"price": 90}}
        )
        self.assertTrue(result["mixed_currencies"])
        self.assertIsNone(result["total_cost"])
        self.assertIsNone(result["total_value"])


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.data_file = self.root / "portfolio.json"
        self.patches = [
            patch.object(app, "APP_DIR", self.root),
            patch.object(app, "DATA_FILE", self.data_file),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp_dir.cleanup()

    def test_missing_file_returns_defaults(self):
        data = app.load_data()
        self.assertEqual(data["watchlist"], app.DEFAULT_WATCHLIST)
        self.assertEqual(data["positions"], [])

    def test_save_load_round_trip(self):
        expected = {
            "watchlist": ["NVDA", "PLTR"],
            "positions": [{"symbol": "NVDA", "quantity": 2, "avg_price": 100}],
        }
        app.save_data(expected)
        self.assertEqual(app.load_data(), expected)

    def test_corrupt_file_falls_back_to_defaults(self):
        self.data_file.write_text("{ invalid json", encoding="utf-8")
        data = app.load_data()
        self.assertEqual(data["watchlist"], app.DEFAULT_WATCHLIST)
        self.assertEqual(data["positions"], [])

    def test_load_adds_missing_sections(self):
        self.data_file.write_text(json.dumps({"watchlist": ["AMD"]}), encoding="utf-8")
        data = app.load_data()
        self.assertEqual(data["watchlist"], ["AMD"])
        self.assertEqual(data["positions"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
