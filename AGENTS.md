# AGENTS.md

Python 3.12 project; run commands from the repository root. Read `INTEGRATION.md`
before changing JSON or CLI interfaces.

## Commands

```powershell
python -m pip install -r requirements-dev.txt
python check_environment.py
python -m pytest -q
python -m pytest tests/test_placement_assignment.py::PlacementAssignmentTests::test_hungarian_result_matches_brute_force -q
python -m warehouse_eval matrix --data data --out run/travel_matrix.json
python -m placement_engine --data data --matrix run/travel_matrix.json --period-start 2026-10-05 --out run
python -m warehouse_eval evaluate --data data --run run
python main.py
```

For the full experiment, run `placement_engine` once for each of the four dates
listed in `README.md` before evaluating.

## Ownership and architecture

- `placement_engine/` owns validation, history, shared MLP forecasts B/C and
  linear assignment. It reads the travel matrix from `warehouse_eval`; do not
  reimplement graph routing here.
- `warehouse_eval/` owns Floyd–Warshall, Held–Karp, operation timing, evaluation,
  MAE and exports. Held–Karp supports at most **6 distinct target nodes/order**.
- `gui/` and `main.py` own the PySide6 application.
- B1 writes `data/` and `run/<week>/B,C/`; B2 writes `run/travel_matrix.json`,
  results, CSV and plots. Preserve the shared formats.

## Data/model constraints

- `expected_picks` and MAE count orders containing a SKU, not unit quantities.
- MLP is one shared `MLPRegressor` with 28 daily inputs and 32 hidden neurons;
  forecasts cover the next seven days. Training, baseline demand, receipt counts
  and average batch quantities must use only events before `period_start`.
- Assignment cost is forecast picks × round-trip pick time plus prior-week
  receipt count × round-trip receiving time. Forbidden or unreachable pairs
  cannot be selected; every SKU needs a distinct feasible cell.
- JSON timestamps are UTC ISO 8601; sizes use `[length, width, height]`; units are
  metres, kilograms and seconds.
- Keep B2's two-SKU regression data in `tests/fixtures/data/`. The synthetic
  production set in `data/` has 30 SKU, 40 cells and four control weeks.
- `run/` is gitignored and the evaluator treats each subdirectory as a week.
  Remove/relocate stale week directories before a full evaluation; don't put
  model folders at the top level of `run/`.
- The MLP artifact is saved under each week's `C/mlp_model.joblib`.

`requirements.txt` includes NumPy, SciPy, scikit-learn, joblib, PySide6 and
Matplotlib. New user-facing messages and documentation should remain Russian.
