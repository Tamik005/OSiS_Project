"""Базовый прогноз и общая MLP для частот отбора SKU."""

from datetime import date, timedelta

import joblib
import numpy as np
from sklearn.compose import TransformedTargetRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .errors import PlacementError
from .history import (
    FORECAST_DAYS,
    baseline_forecast,
    latest_inputs,
    training_arrays,
)


RANDOM_STATE = 42


def fit_mlp(daily: dict[str, list[int]], skus: list[str], history_start: date,
            cutoff: date, random_state: int = RANDOM_STATE):
    train_x, train_y, valid_x, valid_y = training_arrays(
        daily, skus, history_start, cutoff,
    )
    if len(train_x) < 10 or len(valid_x) == 0:
        raise PlacementError(
            "Недостаточно исторических окон для хронологического обучения и валидации MLP"
        )
    validation_model = _new_model(random_state)
    validation_model.fit(train_x, train_y)
    validation_prediction = np.maximum(0.0, validation_model.predict(valid_x))
    validation_mae = float(mean_absolute_error(valid_y, validation_prediction))

    full_x = np.concatenate((train_x, valid_x), axis=0)
    full_y = np.concatenate((train_y, valid_y), axis=0)
    model = _new_model(random_state)
    model.fit(full_x, full_y)
    return model, validation_mae


def _new_model(random_state: int):
    regressor = make_pipeline(
        StandardScaler(),
        MLPRegressor(
            hidden_layer_sizes=(32,),
            random_state=random_state,
            max_iter=1000,
            tol=1e-4,
            early_stopping=False,
        ),
    )
    return TransformedTargetRegressor(
        regressor=regressor,
        transformer=StandardScaler(),
    )


def make_forecasts(
    daily: dict[str, list[int]],
    skus: list[str],
    history_start: date,
    period_start: date,
    model,
) -> tuple[dict, dict]:
    end = period_start + timedelta(days=FORECAST_DAYS)
    baseline = baseline_forecast(daily, skus, period_start, history_start)
    inputs = latest_inputs(daily, skus, history_start, period_start)
    predictions = np.maximum(0.0, model.predict(inputs))
    b = {
        "forecast": [
            {
                "sku": sku,
                "expected_picks": baseline[sku],
                "period_start": period_start.isoformat(),
                "period_end": end.isoformat(),
            }
            for sku in skus
        ]
    }
    c = {
        "forecast": [
            {
                "sku": sku,
                "expected_picks": float(prediction),
                "period_start": period_start.isoformat(),
                "period_end": end.isoformat(),
            }
            for sku, prediction in zip(skus, predictions)
        ]
    }
    return b, c


def save_model(model, path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        joblib.dump(model, temporary)
        temporary.replace(path)
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        raise PlacementError(f"Не удалось сохранить модель {path}: {exc}") from exc
