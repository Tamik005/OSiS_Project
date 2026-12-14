"""Подготовка суточного спроса и статистики только по прошлым событиям."""

from collections import Counter
from datetime import date, timedelta

import numpy as np

from .validation import parse_utc_timestamp


INPUT_DAYS = 28
FORECAST_DAYS = 7


def event_day(event: dict) -> date:
    return parse_utc_timestamp(event["timestamp"], f"событие {event.get('id', '')}").date()


def first_event_day(orders: dict) -> date:
    days = [event_day(event) for event in (*orders["orders"], *orders["receipts"])]
    return min(days)


def daily_order_frequency(
    orders: dict,
    skus: list[str],
    start: date,
    end: date,
) -> dict[str, list[int]]:
    """Число заказов, содержащих SKU, по каждому дню в диапазоне [start, end)."""
    days = (end - start).days
    result = {sku: [0] * days for sku in skus}
    for order in orders["orders"]:
        day = event_day(order)
        if start <= day < end:
            index = (day - start).days
            for sku in {item["sku"] for item in order["items"]}:
                result[sku][index] += 1
    return result


def baseline_forecast(
    daily: dict[str, list[int]],
    skus: list[str],
    start: date,
    history_start: date,
) -> dict[str, int]:
    """Прогноз B: частота заказов с SKU за 7 дней перед началом недели."""
    offset = (start - history_start).days
    if offset < FORECAST_DAYS:
        raise ValueError("Для базового прогноза нужны 7 полных предыдущих дней")
    return {
        sku: int(sum(daily[sku][offset - FORECAST_DAYS:offset]))
        for sku in skus
    }


def training_arrays(
    daily: dict[str, list[int]],
    skus: list[str],
    history_start: date,
    cutoff: date,
    validation_days: int = 28,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Строит непересекающие границы train/validation окна до cutoff."""
    cutoff_index = (cutoff - history_start).days
    validation_start = max(INPUT_DAYS + FORECAST_DAYS, cutoff_index - validation_days)
    train_x, train_y, valid_x, valid_y = [], [], [], []
    for sku in skus:
        series = daily[sku]
        for target_start in range(INPUT_DAYS, cutoff_index - FORECAST_DAYS + 1):
            x = series[target_start - INPUT_DAYS:target_start]
            y = sum(series[target_start:target_start + FORECAST_DAYS])
            if target_start + FORECAST_DAYS <= validation_start:
                train_x.append(x)
                train_y.append(y)
            elif target_start >= validation_start:
                valid_x.append(x)
                valid_y.append(y)
    return (
        np.asarray(train_x, dtype=float),
        np.asarray(train_y, dtype=float),
        np.asarray(valid_x, dtype=float),
        np.asarray(valid_y, dtype=float),
    )


def latest_inputs(
    daily: dict[str, list[int]],
    skus: list[str],
    history_start: date,
    cutoff: date,
) -> np.ndarray:
    cutoff_index = (cutoff - history_start).days
    if cutoff_index < INPUT_DAYS:
        raise ValueError("Для MLP нужны 28 полных предыдущих дней")
    return np.asarray(
        [daily[sku][cutoff_index - INPUT_DAYS:cutoff_index] for sku in skus],
        dtype=float,
    )


def prior_week_receipt_counts(receipts: list[dict], skus: list[str], start: date) -> dict[str, int]:
    week_start = start - timedelta(days=7)
    counts = Counter(
        event["sku"]
        for event in receipts
        if week_start <= event_day(event) < start
    )
    return {sku: int(counts[sku]) for sku in skus}


def mean_pick_quantities(orders: list[dict], skus: list[str], cutoff: date) -> dict[str, float]:
    totals = Counter()
    observations = Counter()
    for order in orders:
        if event_day(order) >= cutoff:
            continue
        quantities = Counter()
        for item in order["items"]:
            quantities[item["sku"]] += item["qty"]
        for sku, quantity in quantities.items():
            totals[sku] += quantity
            observations[sku] += 1
    return {
        sku: (totals[sku] / observations[sku] if observations[sku] else 1.0)
        for sku in skus
    }


def mean_receipt_quantities(receipts: list[dict], skus: list[str], cutoff: date) -> dict[str, float]:
    totals = Counter()
    observations = Counter()
    for receipt in receipts:
        if event_day(receipt) < cutoff:
            totals[receipt["sku"]] += receipt["qty"]
            observations[receipt["sku"]] += 1
    return {
        sku: (totals[sku] / observations[sku] if observations[sku] else 1.0)
        for sku in skus
    }


def actual_week_frequency(orders: list[dict], skus: list[str], start: date) -> dict[str, int]:
    end = start + timedelta(days=FORECAST_DAYS)
    counts = Counter()
    for order in orders:
        if start <= event_day(order) < end:
            counts.update({item["sku"] for item in order["items"]})
    return {sku: int(counts[sku]) for sku in skus}
