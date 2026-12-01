"""Оптимальное допустимое назначение SKU ячейкам."""

import math
from datetime import date, timedelta

import numpy as np
from scipy.optimize import linear_sum_assignment

from .errors import PlacementError
from .history import mean_pick_quantities, mean_receipt_quantities, prior_week_receipt_counts
from .validation import placement_pair_is_feasible


def _forecast_by_sku(forecast: dict, skus: list[str], start: date) -> dict[str, float]:
    entries = forecast.get("forecast")
    if not isinstance(entries, list) or len(entries) != len(skus):
        raise PlacementError("Прогноз должен содержать ровно одну запись для каждого SKU")
    result = {}
    expected_end = (start + timedelta(days=7)).isoformat()
    for entry in entries:
        if not isinstance(entry, dict):
            raise PlacementError("Запись прогноза должна быть объектом")
        sku = entry.get("sku")
        if sku not in skus or sku in result:
            raise PlacementError(f"В прогнозе неизвестный или повторный SKU {sku!r}")
        if entry.get("period_start") != start.isoformat() or entry.get("period_end") != expected_end:
            raise PlacementError(f"Период прогноза SKU {sku} должен быть [{start}, {expected_end})")
        value = entry.get("expected_picks")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise PlacementError(f"Некорректный expected_picks для SKU {sku}")
        result[sku] = float(value)
    if set(result) != set(skus):
        raise PlacementError("Прогноз должен содержать каждый SKU ровно один раз")
    return result


def build_cost_matrix(
    warehouse: dict,
    products: dict,
    orders: dict,
    forecasts: dict,
    receipts: dict,
    period_start: date,
    travel_matrix: dict,
) -> tuple[np.ndarray, list[str], list[str]]:
    """Стоимость пары = прогноз отборов × время отбора + поступления × время приёмки."""
    product_list = products["products"]
    cells = warehouse["cells"]
    skus = [product["sku"] for product in product_list]
    cell_ids = [cell["id"] for cell in cells]
    demand = _forecast_by_sku(forecasts, skus, period_start)
    receipt_count = prior_week_receipt_counts(receipts["receipts"], skus, period_start)
    pick_qty = mean_pick_quantities(orders["orders"], skus, period_start)
    put_qty = mean_receipt_quantities(receipts["receipts"], skus, period_start)

    node_ids = travel_matrix["node_ids"]
    node_index = {node: index for index, node in enumerate(node_ids)}
    times = travel_matrix["travel_s"]
    receiving_index = node_index[warehouse["receiving_node"]]
    dispatch_index = node_index[warehouse["dispatch_node"]]
    costs = np.full((len(product_list), len(cells)), np.inf, dtype=float)

    for row, product in enumerate(product_list):
        for column, cell in enumerate(cells):
            if not placement_pair_is_feasible(product, cell):
                continue
            cell_index = node_index[cell["node_id"]]
            dispatch_time = times[dispatch_index][cell_index]
            receiving_time = times[receiving_index][cell_index]
            if dispatch_time is None or receiving_time is None:
                continue
            pick_trip = (
                2 * dispatch_time
                + pick_qty[product["sku"]] * product["pick_s"] * cell["access_factor"]
            )
            receiving_trip = (
                2 * receiving_time
                + put_qty[product["sku"]] * product["put_s"] * cell["access_factor"]
            )
            costs[row, column] = (
                demand[product["sku"]] * pick_trip
                + receipt_count[product["sku"]] * receiving_trip
            )
    return costs, skus, cell_ids


def optimize_assignment(costs: np.ndarray, skus: list[str], cell_ids: list[str]) -> tuple[dict, float]:
    if costs.ndim != 2 or costs.shape != (len(skus), len(cell_ids)):
        raise PlacementError("Размер матрицы стоимости не совпадает с SKU и ячейками")
    if not skus:
        raise PlacementError("Нельзя назначить пустой список SKU")
    if len(skus) > len(cell_ids):
        raise PlacementError("Ячеек меньше, чем SKU; полного назначения не существует")
    if np.any(np.all(~np.isfinite(costs), axis=1)):
        row = int(np.flatnonzero(np.all(~np.isfinite(costs), axis=1))[0])
        raise PlacementError(f"Для SKU {skus[row]} нет ни одной допустимой ячейки")
    try:
        rows, columns = linear_sum_assignment(costs)
    except ValueError as exc:
        raise PlacementError(f"Невозможно назначить все SKU допустимым ячейкам: {exc}") from exc
    if len(rows) != len(skus) or set(rows.tolist()) != set(range(len(skus))):
        raise PlacementError("Оптимизатор не назначил каждый SKU")
    if any(not math.isfinite(float(costs[row, column])) for row, column in zip(rows, columns)):
        raise PlacementError("Для полного назначения недостаточно допустимых ячеек")
    assignments = [
        {"sku": skus[row], "cell_id": cell_ids[column]}
        for row, column in sorted(zip(rows.tolist(), columns.tolist()))
    ]
    return {"assignments": assignments}, float(sum(costs[row, column] for row, column in zip(rows, columns)))
