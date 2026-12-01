"""Экспорт графиков сравнения без графической среды."""

from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


def save_plots(results: list[dict], output: Path) -> None:
    weeks = list(dict.fromkeys(row["period"] for row in results))
    by_week = {(row["period"], row["strategy"]): row for row in results}
    colors = {"A": "#64748b", "B": "#2064d6", "C": "#21a482"}

    figure = Figure(figsize=(max(7, len(weeks) * 2), 4), layout="constrained")
    FigureCanvasAgg(figure)
    ax = figure.subplots()
    for offset, strategy in ((-.25, "A"), (0, "B"), (.25, "C")):
        ax.bar([i + offset for i in range(len(weeks))],
               [by_week[(week, strategy)]["total_s"] for week in weeks],
               width=.24, label=strategy, color=colors[strategy])
    ax.set_xticks(range(len(weeks)), weeks, rotation=30, ha="right")
    ax.set_ylabel("Время операций, с")
    ax.legend()
    figure.savefig(output / "operation_time.png", dpi=150)

    figure = Figure(figsize=(max(7, len(weeks) * 2), 4), layout="constrained")
    FigureCanvasAgg(figure)
    ax = figure.subplots()
    for offset, strategy in ((-.14, "B"), (.14, "C")):
        ax.bar([i + offset for i in range(len(weeks))],
               [by_week[(week, strategy)]["MAE"] for week in weeks],
               width=.28, label=strategy, color=colors[strategy])
    ax.set_xticks(range(len(weeks)), weeks, rotation=30, ha="right")
    ax.set_ylabel("MAE, заказов на SKU")
    ax.legend()
    figure.savefig(output / "forecast_mae.png", dpi=150)
