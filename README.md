# Интеллектуальная оптимизация складских операций

Единое учебное приложение двух бригад. Бригада 1 проверяет данные, строит прогнозы B/C и оптимизирует размещение; `warehouse_eval/` и `gui/` Бригады 2 рассчитывают маршруты, операции, сравнение и интерфейс.

## Установка

Требуется Python 3.12. `requirements-dev.txt` устанавливает зависимости вычислительной подсистемы и GUI.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python check_environment.py
```

### macOS / Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python check_environment.py
```

## Данные и эксперимент

В `data/` лежит воспроизводимый демонстрационный набор: 30 SKU, 40 ячеек, 305 дней синтетической истории (seed `42`). Контрольные недели: `2026-10-05`, `2026-10-12`, `2026-10-19`, `2026-10-26`. Генератор записывает четыре общих входных JSON и **перезаписывает** файлы в указанном каталоге:

```powershell
python tools/generate_synthetic_data.py --out data
```

Для каждой недели создаются B (частота предыдущих 7 дней) и C (общая MLPRegressor: 28 дневных входов, один скрытый слой из 32 нейронов, прогноз на 7 дней). Для каждого C сохраняется использованная модель `mlp_model.joblib`. Обучение и статистика размещения используют только события до начала прогнозируемой недели.

Запуск полного расчёта из корня проекта:

```powershell
python -m pytest -q
python -m warehouse_eval matrix --data data --out run/travel_matrix.json
$weeks = @("2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26")
foreach ($week in $weeks) {
    python -m placement_engine --data data --matrix run/travel_matrix.json --period-start $week --out run
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
python -m warehouse_eval evaluate --data data --run run
python main.py
```

В CLI Б1 допустима и одна неделя; для итогового сравнения нужны все контрольные недели. GUI запускает расчёт выбранной недели и может сравнить готовые B/C. Матрицу путей строит Б2; оптимизатор её только читает.

## Проверки и структура

- `python check_environment.py` — версия Python и зависимости GUI.
- `python -m pytest -q` — тесты обеих бригад.
- `placement_engine/` — валидация, история, MLP, задача линейного назначения и CLI.
- `warehouse_eval/`, `gui/`, `main.py` — маршрутизация, оценка и приложение Б2.
- `tests/fixtures/data/` — маленький образец, используемый регрессионными тестами Б2; не заменять его рабочими данными.
- Поля JSON, единицы и порядок интеграции зафиксированы в `INTEGRATION.md`.
