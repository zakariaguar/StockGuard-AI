"""Cas limites du calendrier et des scores."""
import numpy as np
import pandas as pd
import pytest

from src.evaluation.metrics import evaluate_forecast_metrics
from src.forecasting import prepare_daily_series, train_evaluate_and_forecast_product
from src.preprocessing import read_tabular_file
from tests.conftest import require_test_database


def test_production_refused():
    with pytest.raises(RuntimeError):
        require_test_database("stockguard_ai")


def test_no_legacy_excel():
    with pytest.raises(ValueError):
        read_tabular_file(b"", filename="old.xls")


@pytest.mark.parametrize("a,b", [([], []), ([1], [1, 2]), ([np.nan], [1]), ([1], [np.inf])])
def test_invalid_metrics(a, b):
    with pytest.raises(ValueError):
        evaluate_forecast_metrics(a, b)


def series(n):
    return pd.DataFrame({"sale_date": pd.date_range("2026-01-01", periods=n), "quantity_sold": np.arange(n)+1})


def test_calendar_and_cutoff():
    d = series(10)
    result = prepare_daily_series(d.iloc[[0, 2, 9]], (5,), d.sale_date[8], d.sale_date.iloc[[0, 1, 2]])
    assert result.day_status[:4].tolist() == ["sale", "zero_sale", "exceptional_open", "missing"]
    assert result.quantity_sold[2] == 3 and pd.isna(result.quantity_sold[3])
    assert len(result) == 9
    assert prepare_daily_series(d.iloc[:1], (5,), d.sale_date[2]).day_status.iloc[-1] == "closed"


@pytest.mark.parametrize("n,status", [(0, "no_history"), (1, "insufficient_history"),
                                      (6, "insufficient_history"), (7, "short_history_baseline_only"),
                                      (41, "short_history_baseline_only"), (42, "full_3way_eval")])
def test_history(n, status):
    r = train_evaluate_and_forecast_product("a", series(n), val_days=7, test_days=7)
    assert r.evaluation_status == status
    if n < 42:
        assert not r.test_benchmarks and not r.validation_benchmarks
    if n:
        for h in (7, 14, 30):
            assert r.horizon_forecasts[h].equals(r.future_calendar_df.head(h))
    else:
        assert not r.horizon_forecasts


def test_missing_target_does_not_shift_future_predictions():
    d = series(105)
    a, b = [train_evaluate_and_forecast_product("x", data, (5,), 14, 30)
            for data in (d, d.drop(index=77))]
    assert a.selected_model == b.selected_model
    for name, score in a.test_benchmarks.items():
        expected = dict(zip(a.test_dates, score.predictions))
        assert [expected[t] for t in b.test_dates] == b.test_benchmarks[name].predictions
        for h in (7, 14, 30):
            assert score.by_horizon[h] == evaluate_forecast_metrics(a.test_actuals[:h], score.predictions[:h])


def test_missing_test_and_shared_origin():
    d = series(100)
    r = train_evaluate_and_forecast_product("x", d.iloc[:-30], reference_end_date=d.sale_date.max())
    assert r.evaluation_status == "missing_test" and not r.test_benchmarks
    assert r.future_calendar_df.target_date.iloc[0] == (d.sale_date.max() + pd.Timedelta(days=1)).date()


def test_baselines_reuse_predictions():
    from src.forecasting import recursive_moving_average, recursive_seasonal_naive
    assert recursive_moving_average([2, 4], 3, window=2) == [3, 3.5, 3.25]
    assert recursive_seasonal_naive([2, 4], 4, season_length=2) == [2, 4, 2, 4]


def test_exception_not_known_before_test():
    d = series(100)
    r = train_evaluate_and_forecast_product("x", d, (5,), 14, 14)
    for b in r.test_benchmarks.values():
        assert all(p == 0 for t, p in zip(r.test_dates, b.predictions) if t.day_of_week == 5)
        assert 30 not in b.by_horizon
