"""Évaluation F2 reproductible en mémoire sur le sous-ensemble de démonstration."""
from collections import Counter
from time import perf_counter

import pandas as pd

from src.evaluation.metrics import evaluate_forecast_metrics
from src.forecasting import DEMO_UCI_CLOSED_WEEKDAYS, train_evaluate_and_forecast_product
from src.utils.config import get_app_paths


def main():
    df = pd.read_parquet(get_app_paths().data_processed / "uci_demo_daily_sales.parquet")
    dates = pd.DatetimeIndex(df.sale_date.unique())
    start = perf_counter()
    results = [
        train_evaluate_and_forecast_product(
            str(sku), group, closed_weekdays=DEMO_UCI_CLOSED_WEEKDAYS,
            reference_end_date=dates.max(), store_dates=dates,
        )
        for sku, group in df.groupby("sku")
    ]
    print(len(results), Counter(r.selected_model for r in results), perf_counter() - start)
    for phase in ("val", "test"):
        for h in (7, 14, 30, None):
            actual, predicted = [], []
            for r in results:
                benchmarks = r.validation_benchmarks if phase == "val" else r.test_benchmarks
                winner = benchmarks.get(r.selected_model)
                if not winner or (h and h not in winner.by_horizon):
                    continue
                origin = getattr(r, phase + "_start_date")
                for dt, y, pred in zip(getattr(r, phase + "_dates"), getattr(r, phase + "_actuals"),
                                       winner.predictions, strict=True):
                    if h is None or (dt - origin).days < h:
                        actual.append(y)
                        predicted.append(pred)
            if actual:
                print(phase, h, len(actual), evaluate_forecast_metrics(actual, predicted))


if __name__ == "__main__":
    main()
