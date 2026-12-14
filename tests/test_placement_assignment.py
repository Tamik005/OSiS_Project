"""Проверки стоимости и точного назначения SKU ячейкам."""

import copy
import itertools
import unittest
from datetime import date
from pathlib import Path

import numpy as np

from placement_engine.assignment import build_cost_matrix, optimize_assignment
from placement_engine.errors import PlacementError
from placement_engine.io import read_json
from placement_engine.validation import validate_products, validate_warehouse


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "fixtures" / "data"
MATRIX = ROOT / "fixtures" / "placement_engine" / "travel_matrix.json"


class PlacementAssignmentTests(unittest.TestCase):
    def setUp(self):
        self.warehouse = validate_warehouse(read_json(DATA / "warehouse.json"))
        self.products = validate_products(read_json(DATA / "products.json"))
        self.matrix = read_json(MATRIX)
        self.orders = read_json(DATA / "orders.json")
        self.start = date(2026, 10, 12)

    def test_hungarian_result_matches_brute_force(self):
        forecast = {
            "forecast": [
                {"sku": sku, "expected_picks": picks,
                 "period_start": "2026-10-12", "period_end": "2026-10-19"}
                for sku, picks in (("P1", 5), ("P2", 2))
            ]
        }
        costs, skus, cells = build_cost_matrix(
            self.warehouse, self.products, self.orders, forecast, self.orders,
            self.start, self.matrix,
        )
        placement, total = optimize_assignment(costs, skus, cells)
        brute = min(
            sum(costs[row, column] for row, column in enumerate(columns))
            for columns in itertools.permutations(range(len(cells)), len(skus))
        )
        self.assertAlmostEqual(total, brute)
        self.assertEqual(len({entry["cell_id"] for entry in placement["assignments"]}), len(skus))

    def test_infeasible_matrix_has_clear_error(self):
        costs = np.asarray([[1.0, np.inf], [2.0, np.inf]])
        with self.assertRaisesRegex(PlacementError, "Невозможно назначить"):
            optimize_assignment(costs, ["A", "B"], ["C1", "C2"])

    def test_capacity_and_unreachable_pairs_are_forbidden(self):
        forecast = {
            "forecast": [
                {"sku": sku, "expected_picks": 1,
                 "period_start": "2026-10-12", "period_end": "2026-10-19"}
                for sku in ("P1", "P2")
            ]
        }
        warehouse = copy.deepcopy(self.warehouse)
        warehouse["cells"][0]["max_mass_kg"] = 15
        costs, skus, cells = build_cost_matrix(
            warehouse, self.products, self.orders, forecast, self.orders,
            self.start, self.matrix,
        )
        self.assertTrue(np.isinf(costs[1, 0]))  # P2's max_stock exceeds this cell's mass limit
        placement, _ = optimize_assignment(costs, skus, cells)
        self.assertEqual(
            {entry["sku"]: entry["cell_id"] for entry in placement["assignments"]}["P2"],
            "C2",
        )

        matrix = copy.deepcopy(self.matrix)
        n1 = matrix["node_ids"].index("N1")
        for field in ("distance_m", "travel_s"):
            for index in range(len(matrix["node_ids"])):
                if index != n1:
                    matrix[field][n1][index] = None
                    matrix[field][index][n1] = None
        costs, skus, cells = build_cost_matrix(
            self.warehouse, self.products, self.orders, forecast, self.orders,
            self.start, matrix,
        )
        self.assertTrue(np.all(np.isinf(costs[:, 0])))
        with self.assertRaisesRegex(PlacementError, "Невозможно назначить"):
            optimize_assignment(costs, skus, cells)

    def test_more_skus_than_cells_is_rejected(self):
        with self.assertRaisesRegex(PlacementError, "Ячеек меньше"):
            optimize_assignment(np.ones((2, 1)), ["A", "B"], ["C1"])


if __name__ == "__main__":
    unittest.main()
