"""Сгенерировать полный воспроизводимый набор данных для эксперимента."""

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from placement_engine.synthetic import (
    DEFAULT_DAYS,
    DEFAULT_SEED,
    DEFAULT_START,
    default_control_weeks,
    generate_dataset,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Генерация синтетических складских данных")
    parser.add_argument("--out", type=Path, default=Path("data"), help="Каталог выходных JSON")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--start", type=date.fromisoformat, default=DEFAULT_START)
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS)
    parser.add_argument("--skus", type=int, default=30)
    parser.add_argument("--cells", type=int, default=40)
    args = parser.parse_args()
    generate_dataset(
        args.out,
        seed=args.seed,
        start=args.start,
        days=args.days,
        sku_count=args.skus,
        cell_count=args.cells,
    )
    print(
        f"Данные записаны в {args.out}: {args.skus} SKU, {args.cells} ячеек, "
        f"{args.days} дней истории, seed={args.seed}"
    )
    if args.start == DEFAULT_START and args.days == DEFAULT_DAYS:
        print(f"Контрольные недели: {', '.join(default_control_weeks())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
