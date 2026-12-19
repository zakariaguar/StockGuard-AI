"""Module F2 : prévision de la demande (Train/Validation/Test sans fuite, baselines, MySQL)."""

from src.forecasting.features import (
    DEMO_UCI_CLOSED_WEEKDAYS,
    FEATURE_COLUMNS,
    WEEKDAY_NAMES_FR,
    build_single_step_feature_row,
    build_supervised_dataset,
    extract_calendar_features,
    extract_causal_history_features,
)
from src.forecasting.models import (
    ModelBenchmark,
    ProductForecastResult,
    chronological_train_val_test_split,
    normalize_closed_weekdays,
    prepare_daily_series,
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
    "DEMO_UCI_CLOSED_WEEKDAYS",
    "FEATURE_COLUMNS",
    "ModelBenchmark",
    "ProductForecastResult",
    "WEEKDAY_NAMES_FR",
    "build_single_step_feature_row",
    "build_supervised_dataset",
    "chronological_train_val_test_split",
    "extract_calendar_features",
    "extract_causal_history_features",
    "load_store_sales_dataframe",
    "normalize_closed_weekdays",
    "persist_product_forecast",
    "prepare_daily_series",
    "recursive_moving_average",
    "recursive_random_forest_forecast",
    "recursive_seasonal_naive",
    "run_forecast_for_store",
    "train_evaluate_and_forecast_product",
    "train_random_forest_model",
]
