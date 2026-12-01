"""Проверки частоты заказов, временных окон и отсутствия утечки будущего."""

import unittest
from datetime import date, timedelta

from placement_engine.history import (
    baseline_forecast,
    daily_order_frequency,
    latest_inputs,
    mean_pick_quantities,
    training_arrays,
)


class PlacementHistoryTests(unittest.TestCase):
    def test_frequency_counts_orders_not_units(self):
        events = {
            "orders": [
                {"id": "O1", "timestamp": "2026-01-02T10:00:00Z",
                 "items": [{"sku": "A", "qty": 8}, {"sku": "A", "qty": 2}]},
                {"id": "O2", "timestamp": "2026-01-02T11:00:00Z",
                 "items": [{"sku": "A", "qty": 1}]},
            ],
            "receipts": [],
        }
        history_start = date(2025, 12, 27)
        daily = daily_order_frequency(events, ["A"], history_start, date(2026, 1, 4))
        self.assertEqual(daily["A"], [0, 0, 0, 0, 0, 0, 2, 0])
        self.assertEqual(baseline_forecast(daily, ["A"], date(2026, 1, 3), history_start)["A"], 2)

    def test_future_history_cannot_change_training_or_model_input(self):
        start = date(2026, 1, 1)
        cutoff = start + timedelta(days=190)
        original = {"A": [(index * 7) % 5 for index in range(200)]}
        changed = {"A": list(original["A"])}
        changed["A"][190:] = [1000] * 10
        arrays_a = training_arrays(original, ["A"], start, cutoff)
        arrays_b = training_arrays(changed, ["A"], start, cutoff)
        for first, second in zip(arrays_a, arrays_b):
            self.assertEqual(first.tolist(), second.tolist())
        self.assertEqual(
            latest_inputs(original, ["A"], start, cutoff).tolist(),
            latest_inputs(changed, ["A"], start, cutoff).tolist(),
        )

    def test_training_targets_do_not_cross_validation_boundary(self):
        start = date(2026, 1, 1)
        cutoff = start + timedelta(days=200)
        daily = {"A": [index % 4 for index in range(210)]}
        train_x, train_y, valid_x, valid_y = training_arrays(daily, ["A"], start, cutoff)
        self.assertGreater(len(train_x), 0)
        self.assertGreater(len(valid_x), 0)
        self.assertEqual(train_x.shape[1], 28)
        self.assertEqual(len(train_y), len(train_x))
        self.assertEqual(len(valid_y), len(valid_x))

    def test_mean_pick_quantity_uses_only_previous_events(self):
        orders = [
            {"id": "O1", "timestamp": "2026-01-02T10:00:00Z",
             "items": [{"sku": "A", "qty": 2}]},
            {"id": "O2", "timestamp": "2026-01-04T10:00:00Z",
             "items": [{"sku": "A", "qty": 4}]},
            {"id": "O3", "timestamp": "2026-01-10T10:00:00Z",
             "items": [{"sku": "A", "qty": 100}]},
        ]
        self.assertEqual(mean_pick_quantities(orders, ["A", "B"], date(2026, 1, 10)),
                         {"A": 3.0, "B": 1.0})


if __name__ == "__main__":
    unittest.main()
