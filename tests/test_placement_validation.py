"""Проверки общего контракта входных файлов Б1."""

import copy
import unittest
from pathlib import Path

from placement_engine.errors import PlacementError
from placement_engine.io import read_json
from placement_engine.validation import (
    validate_orders,
    validate_placement,
    validate_products,
    validate_travel_matrix,
    validate_warehouse,
)


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "fixtures" / "data"
MATRIX = ROOT / "fixtures" / "placement_engine" / "travel_matrix.json"


class PlacementValidationTests(unittest.TestCase):
    def setUp(self):
        self.warehouse = validate_warehouse(read_json(DATA / "warehouse.json"))
        self.products = validate_products(read_json(DATA / "products.json"))
        self.orders = validate_orders(read_json(DATA / "orders.json"), self.products)
        self.placement = read_json(DATA / "placement.json")
        self.matrix = read_json(MATRIX)

    def test_existing_contract_fixtures_are_valid(self):
        validate_placement(self.placement, self.products, self.warehouse)
        validate_travel_matrix(self.matrix, self.warehouse)

    def test_duplicate_sku_is_rejected(self):
        products = copy.deepcopy(self.products)
        products["products"].append(copy.deepcopy(products["products"][0]))
        with self.assertRaisesRegex(PlacementError, "Повторяется SKU"):
            validate_products(products)

    def test_unknown_order_sku_is_rejected(self):
        orders = copy.deepcopy(self.orders)
        orders["orders"][0]["items"][0]["sku"] = "MISSING"
        with self.assertRaisesRegex(PlacementError, "неизвестный SKU"):
            validate_orders(orders, self.products)

    def test_non_utc_timestamp_is_rejected(self):
        orders = copy.deepcopy(self.orders)
        orders["orders"][0]["timestamp"] = "2026-10-06T09:00:00"
        with self.assertRaisesRegex(PlacementError, "UTC"):
            validate_orders(orders, self.products)

    def test_duplicate_cell_assignment_is_rejected(self):
        placement = copy.deepcopy(self.placement)
        placement["assignments"][1]["cell_id"] = placement["assignments"][0]["cell_id"]
        with self.assertRaisesRegex(PlacementError, "назначена нескольким SKU"):
            validate_placement(placement, self.products, self.warehouse)

    def test_matrix_shape_is_checked(self):
        matrix = copy.deepcopy(self.matrix)
        matrix["travel_s"].pop()
        with self.assertRaisesRegex(PlacementError, "квадратной матрицей"):
            validate_travel_matrix(matrix, self.warehouse)

    def test_inconsistent_unreachable_values_are_rejected(self):
        matrix = copy.deepcopy(self.matrix)
        matrix["distance_m"][0][1] = None
        with self.assertRaisesRegex(PlacementError, "Недостижимость должна совпадать"):
            validate_travel_matrix(matrix, self.warehouse)


if __name__ == "__main__":
    unittest.main()
