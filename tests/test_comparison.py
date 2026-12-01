"""Проверка одинаковых событий, MAE и форматов результатов."""

import csv
import json
import shutil
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from warehouse_eval.comparison import evaluate, export
from warehouse_eval.graph import RouteError


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "tests" / "fixtures" / "data"


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run = Path(self.tmp.name) / "run"
        shutil.copytree(ROOT / "tests/fixtures/run", self.run)

    def test_week_and_exports(self):
        result = evaluate(DATA, self.run)
        rows = result["results"]
        self.assertEqual([(r["period"], r["strategy"]) for r in rows], [
            ("2026-10-05", "A"), ("2026-10-05", "B"), ("2026-10-05", "C"),
        ])
        self.assertEqual([r["total_s"] for r in rows], [162.5, 177.5, 177.5])
        self.assertIsNone(rows[0]["MAE"])
        self.assertEqual([r["MAE"] for r in rows[1:]], [0, 0.25])
        self.assertAlmostEqual(rows[1]["improvement_percent"], -15 / 162.5 * 100)
        self.assertEqual(len(result["routes"]), 6)
        self.assertEqual(result["route_comparison"][0]["held_karp_picking_m"], 60)
        export(result, self.run)
        saved = json.loads((self.run / "results.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["results"][0]["total_s"], 162.5)
        with (self.run / "summary.csv").open(encoding="utf-8", newline="") as file:
            csv_rows = list(csv.DictReader(file))
        self.assertEqual(len(csv_rows), 3)
        self.assertEqual(csv_rows[0]["MAE"], "")
        self.assertEqual(csv_rows[1]["MAE"], "0.0")
        self.assertTrue((self.run / "operation_time.png").is_file())
        self.assertTrue((self.run / "forecast_mae.png").is_file())

    def test_mismatched_forecast_period(self):
        path = self.run / "2026-10-05/C/forecast.json"
        forecast = json.loads(path.read_text(encoding="utf-8"))
        forecast["forecast"][0]["period_start"] = "2026-10-12"
        path.write_text(json.dumps(forecast), encoding="utf-8")
        with self.assertRaisesRegex(RouteError, "Период прогноза"):
            evaluate(DATA, self.run)

    def test_zero_baseline(self):
        data = Path(self.tmp.name) / "data"
        shutil.copytree(DATA, data)
        (data / "orders.json").write_text('{"orders": [], "receipts": []}', encoding="utf-8")
        result = evaluate(data, self.run)
        self.assertTrue(all(r["total_s"] == 0 and r["improvement_percent"] is None for r in result["results"]))

    def test_four_weeks_use_only_their_own_events(self):
        data = Path(self.tmp.name) / "data"
        shutil.copytree(DATA, data)
        original = json.loads((data / "orders.json").read_text(encoding="utf-8"))
        history = {"orders": [], "receipts": []}
        first = self.run / "2026-10-05"
        for index in range(4):
            start = date(2026, 10, 5) + timedelta(weeks=index)
            week = self.run / start.isoformat()
            if index:
                shutil.copytree(first, week)
            for strategy in ("B", "C"):
                path = week / strategy / "forecast.json"
                forecast = json.loads(path.read_text(encoding="utf-8"))
                for entry in forecast["forecast"]:
                    entry["period_start"] = start.isoformat()
                    entry["period_end"] = (start + timedelta(days=7)).isoformat()
                path.write_text(json.dumps(forecast), encoding="utf-8")
            for key in history:
                for event in original[key]:
                    copy = dict(event)
                    timestamp = datetime.fromisoformat(copy["timestamp"].replace("Z", "+00:00"))
                    copy["timestamp"] = (timestamp + timedelta(weeks=index)).isoformat()
                    history[key].append(copy)
        (data / "orders.json").write_text(json.dumps(history), encoding="utf-8")
        result = evaluate(data, self.run)
        self.assertEqual(len(result["results"]), 12)
        self.assertEqual(len(result["routes"]), 24)
        self.assertEqual([row["total_s"] for row in result["results"]], [162.5, 177.5, 177.5] * 4)

    def test_missing_placement_has_clear_error(self):
        (self.run / "2026-10-05/B/placement.json").unlink()
        with self.assertRaisesRegex(RouteError, "placement.json"):
            evaluate(DATA, self.run)


if __name__ == "__main__":
    unittest.main()
