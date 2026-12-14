"""Контрольные примеры маршрутов и времени операций."""

import copy
import itertools
import json
import unittest
from pathlib import Path

from warehouse_eval.graph import RouteError, WarehouseGraph
from warehouse_eval.operations import evaluate_operations
from warehouse_eval.routing import route


DATA = Path(__file__).resolve().parent / "fixtures" / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.warehouse = load("warehouse.json")
        self.graph = WarehouseGraph(self.warehouse)

    def test_shortest_paths_and_matrix(self):
        self.assertEqual(self.graph.length("R", "N2"), 20)
        self.assertEqual(self.graph.path("R", "N2"), ["R", "D", "N2"])
        matrix = self.graph.matrix()
        self.assertEqual(matrix["node_ids"], ["R", "D", "N1", "N2"])
        self.assertEqual(matrix["distance_m"][0][3], 20)
        self.assertEqual(matrix["travel_s"][0][3], 20)

    def test_held_karp_against_brute_force(self):
        targets = ["N1", "R", "N2"]
        actual = route(self.graph, "D", targets)
        expected = min(
            sum(self.graph.length(a, b) for a, b in zip(("D", *p), (*p, "D")))
            for p in itertools.permutations(targets)
        )
        self.assertEqual(actual["length_m"], expected)
        self.assertEqual(actual["path_nodes"][0], "D")
        self.assertEqual(actual["path_nodes"][-1], "D")

    def test_held_karp_improves_order_sequence(self):
        graph = WarehouseGraph({
            "nodes": [{"id": node} for node in ("D", "A", "B", "C")],
            "edges": [{"u": a, "v": b, "length_m": 1} for a, b in (("D", "A"), ("A", "B"), ("B", "C"))],
            "speed_m_s": 1,
        })
        self.assertEqual(route(graph, "D", ["B", "A", "C"])["length_m"], 6)
        self.assertEqual(route(graph, "D", ["B", "A", "C"], optimize=False)["length_m"], 8)

    def test_manual_operations_and_duplicate_target(self):
        orders = load("orders.json")
        orders["orders"][0]["items"].append({"sku": "P1", "qty": 1})
        actual = evaluate_operations(
            self.warehouse, load("products.json"), orders,
            load("placement.json"), self.graph,
        )
        # Приёмка: (40+18) + (20+6) = 84 с.
        # Отбор: (40+9+5+4.5) + (20+4.5) = 83 с.
        self.assertEqual(actual["receiving_s"], 84)
        self.assertEqual(actual["picking_s"], 83)
        self.assertEqual(actual["travel_m"], 120)
        self.assertEqual(actual["total_s"], 167)
        self.assertEqual(actual["routes"][0]["visit_order"], ["D", "N2", "N1", "D"])

    def test_unreachable_cell_is_rejected(self):
        warehouse = copy.deepcopy(self.warehouse)
        warehouse["nodes"].append({"id": "X", "x": 30, "y": 30})
        warehouse["cells"][0]["node_id"] = "X"
        graph = WarehouseGraph(warehouse)
        self.assertIsNone(graph.matrix()["distance_m"][0][-1])
        with self.assertRaisesRegex(RouteError, "Нет прохода"):
            evaluate_operations(warehouse, load("products.json"), load("orders.json"), load("placement.json"), graph)

    def test_unknown_sku_is_rejected(self):
        orders = load("orders.json")
        orders["orders"][0]["items"].append({"sku": "MISSING", "qty": 1})
        with self.assertRaisesRegex(RouteError, "Неизвестный SKU"):
            evaluate_operations(self.warehouse, load("products.json"), orders, load("placement.json"), self.graph)

    def test_infeasible_placement_is_rejected(self):
        warehouse = copy.deepcopy(self.warehouse)
        warehouse["cells"][0]["max_mass_kg"] = 1
        with self.assertRaisesRegex(RouteError, "Недопустимое назначение"):
            evaluate_operations(warehouse, load("products.json"), load("orders.json"),
                                load("placement.json"), WarehouseGraph(warehouse))


if __name__ == "__main__":
    unittest.main()
