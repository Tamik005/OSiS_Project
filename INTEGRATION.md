# Контракт интеграции и запуск

Б1 владеет данными, прогнозами B/C и размещением. Б2 строит матрицу графа, оценивает A/B/C, экспортирует результаты и предоставляет GUI. JSON — UTF-8; timestamp — ISO 8601 в UTC; единицы — метры, килограммы, секунды; размерности — `[длина, ширина, высота]`.

## Входные файлы

| Файл | Контракт |
| --- | --- |
| `data/warehouse.json` | `nodes[{id,x,y}]`, `edges[{u,v,length_m}]`, `cells[{id,node_id,max_mass_kg,size_m,access_factor}]`, `receiving_node`, `dispatch_node`, `speed_m_s` |
| `data/products.json` | `products[{sku,name,unit_mass_kg,unit_size_m,max_stock,pick_s,put_s}]` |
| `data/orders.json` | `orders[{id,timestamp,items:[{sku,qty}]}]`, `receipts[{id,timestamp,sku,qty}]` |
| `data/placement.json` | `assignments[{sku,cell_id}]` — исходная стратегия A |
| `run/travel_matrix.json` | `node_ids`, квадратные `distance_m` и `travel_s`; `null` означает недостижимость; файл строит Б2 |

Б1 проверяет уникальность SKU, узлов, ячеек и событий, ссылки, размеры и параметры хранения, количества, даты, UTC и матрицу путей. Каждому SKU соответствует ровно одна ячейка; ячейка не может быть назначена двум SKU. Проверяются масса и объём максимального запаса, габариты, а также достижимость от приёмки и выдачи.

## Прогноз и размещение

История спроса — число заказов, содержащих SKU, не количество единиц. B использует эти частоты за предыдущие семь дней. C — одна общая `MLPRegressor` для всех SKU: 28 суточных значений на входе, 32 нейрона в скрытом слое, сумма частот SKU за следующие 7 дней на выходе. Используется seed `42`; отрицательные прогнозы ограничиваются нулём. Окна разделяются по времени, и для каждого периода обучение, средние количества и прошлый спрос используют только события до `period_start`.

Для каждой пары SKU–ячейка минимизируется:

```text
c_ij = f_i * t_out_ij + r_i * t_in_ij
```

`f_i` — прогноз B или C; `r_i` — число поступлений за предыдущие семь дней. Время рейса включает движение туда-обратно по матрице Б2 и обработку средней партии с `access_factor`. Среднее количество берётся по прошлым событиям; если наблюдений нет — 1. Недопустимые или недостижимые пары запрещены; полное назначение решает `scipy.optimize.linear_sum_assignment`. Геометрическая укладка и перемещение уже размещённых запасов не моделируются.

Выходы каждого периода:

```text
run/<YYYY-MM-DD>/B/forecast.json
run/<YYYY-MM-DD>/B/placement.json
run/<YYYY-MM-DD>/C/forecast.json
run/<YYYY-MM-DD>/C/placement.json
run/<YYYY-MM-DD>/C/mlp_model.joblib
```

`forecast.json` содержит по одной записи на каждый SKU: `forecast[{sku,expected_picks,period_start,period_end}]`. Период — `[period_start, period_end)` ровно 7 суток. Модель C сохраняется отдельно для каждого периода, чтобы её обучающие данные соответствовали прогнозу.

## Полный запуск из корня репозитория

Демонстрационные данные воспроизводимы (30 SKU, 40 ячеек, 305 дней, seed 42). Генератор **перезаписывает** четыре файла в `data/`; старый малый регрессионный набор хранится в `tests/fixtures/data/`.

```powershell
python tools/generate_synthetic_data.py --out data
python -m warehouse_eval matrix --data data --out run/travel_matrix.json
```

Затем для каждой контрольной недели:

```powershell
python -m placement_engine --data data --matrix run/travel_matrix.json --period-start 2026-10-05 --out run
python -m placement_engine --data data --matrix run/travel_matrix.json --period-start 2026-10-12 --out run
python -m placement_engine --data data --matrix run/travel_matrix.json --period-start 2026-10-19 --out run
python -m placement_engine --data data --matrix run/travel_matrix.json --period-start 2026-10-26 --out run
python -m warehouse_eval evaluate --data data --run run
python main.py
```

GUI по кнопке «Прогноз и размещение» создаёт матрицу и B/C для выбранной недели. После подготовки всех контрольных периодов кнопка «Сравнить A/B/C» экспортирует общие результаты. Для автономной проверки: `python -m pytest -q`; для зависимостей GUI: `python check_environment.py`.

## Результаты Б2

`run/results.json`, `run/summary.csv`, `run/operation_time.png`, `run/forecast_mae.png`. `results[]` содержит `strategy`, `period`, `receiving_s`, `picking_s`, `travel_m`, `total_s`, `runtime_ms`, `MAE`, `improvement_percent`; `routes[]` — `order_id`, `strategy`, `period`, `visit_order`, `path_nodes`, `length_m`, `time_s`. В A MAE равен `null`; эффект к A не определён (`null`), если время A равно нулю, и может быть отрицательным. MAE измеряет абсолютную ошибку числа заказов с SKU. `runtime_ms` не включает обучение или назначение.

В `run/` находятся результаты эксперимента; этот каталог исключён `.gitignore`. Синтетический опыт демонстрирует контракт и воспроизводимый расчёт, но не заменяет эксперимент на реальных складских данных.
