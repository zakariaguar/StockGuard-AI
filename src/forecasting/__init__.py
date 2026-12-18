"""Module F2 : prévision de la demande (features causales, Random Forest vs baselines, persistance)."""

from src.forecasting.features import (
    FEATURE_COLUMNS,
    build_single_step_feature_row,
    build_supervised_dataset,
    detect_closed_weekdays,
    extract_calendar_features,
    extract_causal_history_features,
)
from src.forecasting.models import (
    ModelBenchmark,
    ProductForecastResult,
    chronological_train_test_split,
    prepare_open_day_series,
    recursive_moving_average,
    recursive_random_forest_forecast,
    recursive_seasonal_naive,
    train_evaluate_and_forecast_product,
    train_random_forest_model,
)
from src.forecasting.service import (
    load_store_sales_dataframe,
    persist_product_forecast,
    run_forecast_for_store,
)

__all__ = [
    "FEATURE_COLUMNS",
    "ModelBenchmark",
    "ProductForecastResult",
    "build_single_step_feature_row",
    "build_supervised_dataset",
    "chronological_train_test_split",
    "detect_closed_weekdays",
    "extract_calendar_features",
    "extract_causal_history_features",
    "load_store_sales_dataframe",
    "persist_product_forecast",
    "prepare_open_day_series",
    "recursive_moving_average",
    "recursive_random_forest_forecast",
    "recursive_seasonal_naive",
    "run_forecast_for_store",
    "train_evaluate_and_forecast_product",
    "train_random_forest_model",
]
