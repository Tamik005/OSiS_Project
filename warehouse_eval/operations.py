"""Расчёт приёмки и комплектации по фактическим событиям."""

import math

from .graph import RouteError, WarehouseGraph
from .routing import route


def evaluate_operations(
    warehouse: dict,
    products: dict,
    orders: dict,
    placement: dict,
    graph: WarehouseGraph,
    *,
    optimize: bool = True,
) -> dict:
    product_by_sku = {p["sku"]: p for p in products["products"]}
    cell_by_id = {c["id"]: c for c in warehouse["cells"]}
    if len(product_by_sku) != len(products["products"]) or len(cell_by_id) != len(warehouse["cells"]):
        raise RouteError("Повторяется SKU или идентификатор ячейки")
    assignments = placement["assignments"]
    by_sku = {a["sku"]: a["cell_id"] for a in assignments}
    if len(by_sku) != len(assignments) or len(set(by_sku.values())) != len(by_sku):
        raise RouteError("Повторяется SKU или ячейка в размещении")
    if set(by_sku) != set(product_by_sku):
        raise RouteError("Размещение должно содержать ровно один раз каждый SKU каталога")
    for sku, cell_id in by_sku.items():
        if cell_id not in cell_by_id:
            raise RouteError(f"Неизвестная ячейка {cell_id} для SKU {sku}")
        cell, product = cell_by_id[cell_id], product_by_sku[sku]
        unit_size, size = product["unit_size_m"], cell["size_m"]
        if len(unit_size) != 3 or len(size) != 3:
            raise RouteError(f"Размеры SKU {sku} и ячейки {cell_id} должны содержать 3 числа")
        positive = [*unit_size, *size, product["unit_mass_kg"], cell["max_mass_kg"], cell["access_factor"]]
        times = [product["pick_s"], product["put_s"]]
        if (any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in positive) or
            any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 for v in times) or
            not isinstance(product["max_stock"], int) or isinstance(product["max_stock"], bool) or product["max_stock"] <= 0):
            raise RouteError(f"Некорректные параметры SKU {sku} или ячейки {cell_id}")
        unit_volume = unit_size[0] * unit_size[1] * unit_size[2]
        cell_volume = size[0] * size[1] * size[2]
        if (product["max_stock"] * product["unit_mass_kg"] > cell["max_mass_kg"] or
            any(unit > bound for unit, bound in zip(unit_size, size)) or
            product["max_stock"] * unit_volume > cell_volume):
            raise RouteError(f"Недопустимое назначение SKU {sku} в ячейку {cell_id}")
        graph.length(warehouse["receiving_node"], cell["node_id"])
        graph.length(warehouse["dispatch_node"], cell["node_id"])

    def item(sku: str, qty: int):
        if sku not in product_by_sku:
            raise RouteError(f"Неизвестный SKU: {sku}")
        if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
            raise RouteError(f"Количество SKU {sku} должно быть положительным целым")
        cell = cell_by_id[by_sku[sku]]
        return product_by_sku[sku], cell

    receiving_s = picking_s = travel_m = 0.0
    routes = []
    for receipt in orders["receipts"]:
        product, cell = item(receipt["sku"], receipt["qty"])
        distance = 2 * graph.length(warehouse["receiving_node"], cell["node_id"])
        travel_m += distance
        receiving_s += distance / graph.speed + receipt["qty"] * product["put_s"] * cell["access_factor"]

    for order in orders["orders"]:
        targets = []
        handling_s = 0.0
        for line in order["items"]:
            product, cell = item(line["sku"], line["qty"])
            targets.append(cell["node_id"])
            handling_s += line["qty"] * product["pick_s"] * cell["access_factor"]
        result = route(graph, warehouse["dispatch_node"], targets, optimize)
        travel_m += result["length_m"]
        picking_s += result["time_s"] + handling_s
        routes.append({"order_id": order["id"], **result})

    return {
        "receiving_s": receiving_s,
        "picking_s": picking_s,
        "travel_m": travel_m,
        "total_s": receiving_s + picking_s,
        "routes": routes,
    }
