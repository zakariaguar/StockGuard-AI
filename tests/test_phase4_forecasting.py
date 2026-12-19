"""Tests automatisés de la Phase 4 : F2 prévision ML, absence de fuite, métriques et MySQL."""

import uuid

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import func, select

from src.database import Forecast, Store, StoreScopedRepository, create_session_factory, initialize_database, session_scope
from src.evaluation import compute_mae, compute_rmse, compute_wape, evaluate_forecast_metrics
from src.forecasting import (
    FEATURE_COLUMNS,
    build_supervised_dataset,
    chronological_train_val_test_split,
    prepare_daily_series,
    recursive_moving_average,
    recursive_random_forest_forecast,
    recursive_seasonal_naive,
    run_forecast_for_store,
    train_evaluate_and_forecast_product,
    train_random_forest_model,
)
from src.preprocessing import commit_import_to_mysql, validate_and_clean_dataframe


def _make_synthetic_sales_df(days: int = 90, pattern: str = "trend_seasonal", seed: int = 7) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2026-01-01", periods=days, freq="D")
    # Exclut le samedi (day_of_week == 5) pour tester la gestion des jours fermés
    open_dates = dates[dates.day_of_week != 5]
    vals = []
    for i, d in enumerate(open_dates):
        if pattern == "constant":
            vals.append(10.0)
        elif pattern == "weekly_exact":
            vals.append(float(10 + (d.day_of_week % 6) * 3))
        else:
            vals.append(max(0.0, round(15.0 + 0.1 * i + 4.0 * np.sin(2 * np.pi * d.day_of_week / 7.0) + rng.normal(0, 1.0))))
    df = pd.DataFrame({"sale_date": open_dates, "quantity_sold": vals})
    return df, pd.DatetimeIndex(open_dates)


def test_metrics_mae_rmse_wape_and_zero_sum_wape() -> None:
    """Vérifie le calcul exact de MAE, RMSE, WAPE et le cas limite WAPE non défini."""
    y_true = [10.0, 20.0, 30.0]
    y_pred = [12.0, 18.0, 33.0]
    # |err| = [2, 2, 3] -> MAE = 7/3, RMSE = sqrt((4+4+9)/3), WAPE = 7/60
    assert abs(compute_mae(y_true, y_pred) - (7.0 / 3.0)) < 1e-9
    assert abs(compute_rmse(y_true, y_pred) - np.sqrt(17.0 / 3.0)) < 1e-9
    wape = compute_wape(y_true, y_pred)
    assert wape is not None and abs(wape - (7.0 / 60.0)) < 1e-9

    # Cas limite : demande réelle nulle partout -> WAPE indéfini (None)
    assert compute_wape([0.0, 0.0, 0.0], [1.0, 0.0, 2.0]) is None
    res = evaluate_forecast_metrics([0.0, 0.0], [0.0, 0.0])
    assert res == {"mae": 0.0, "rmse": 0.0, "wape": None}


def test_chronological_split_and_no_data_leakage() -> None:
    """Garantit un split strictement chronologique et aucune fuite de données futures."""
    df_orig, open_dates = _make_synthetic_sales_df(days=110, pattern="trend_seasonal")
    def split(data):
        windows = chronological_train_val_test_split(prepare_daily_series(data, (5,)), 20, 20)
        return tuple(w.dropna(subset=["quantity_sold"]) for w in windows)

    train_orig, val_orig, test_orig = split(df_orig)
    df_mutated = df_orig.copy()
    # Modifie fortement uniquement la fenêtre future/test (aucune touche à la fenêtre train)
    df_mutated.loc[df_orig.sale_date > df_orig.sale_date.max() - pd.Timedelta(days=20), "quantity_sold"] = 999999.0

    train_mut, val_mut, test_mut = split(df_mutated)
    assert train_orig["sale_date"].max() < test_orig["sale_date"].min()
    assert train_orig.equals(train_mut) and val_orig.equals(val_mut)
    assert train_orig.sale_date.max() < val_orig.sale_date.min() <= val_orig.sale_date.max() < test_orig.sale_date.min()

    first, second = [train_evaluate_and_forecast_product("x", x, (5,), 20, 20)
                     for x in (df_orig, df_mutated)]
    assert first.validation_benchmarks == second.validation_benchmarks
    assert first.selected_model == second.selected_model
    assert first.selected_model == min(first.validation_benchmarks, key=lambda name: (
        first.validation_benchmarks[name].rmse, first.validation_benchmarks[name].mae
    ))
    for name, score in first.test_benchmarks.items():
        assert score.predictions == second.test_benchmarks[name].predictions
    # Les features d'entraînement doivent être strictement identiques malgré la mutation future
    sup_orig = build_supervised_dataset(df_orig, min_history_lags=14)
    sup_mut = build_supervised_dataset(df_mutated, min_history_lags=14)
    cutoff_date = test_orig["sale_date"].min()
    left = sup_orig[sup_orig["sale_date"] < cutoff_date][list(FEATURE_COLUMNS)].reset_index(drop=True)
    right = sup_mut[sup_mut["sale_date"] < cutoff_date][list(FEATURE_COLUMNS)].reset_index(drop=True)
    pd.testing.assert_frame_equal(left, right)

    # La prévision récursive sur test_orig ne doit jamais dépendre des valeurs réelles de test
    rf = train_random_forest_model(train_orig, min_history_lags=14)
    preds_a = recursive_random_forest_forecast(
        rf,
        history_values=train_orig["quantity_sold"].tolist(),
        target_dates=test_orig["sale_date"].tolist(),
        series_start_date=pd.Timestamp(train_orig["sale_date"].iloc[0]),
    )
    preds_b = recursive_random_forest_forecast(
        rf,
        history_values=train_mut["quantity_sold"].tolist(),
        target_dates=test_mut["sale_date"].tolist(),
        series_start_date=pd.Timestamp(train_mut["sale_date"].iloc[0]),
    )
    assert preds_a == preds_b


def test_model_selection_does_not_force_random_forest_when_baseline_wins() -> None:
    """Vérifie qu'une baseline exacte (moyenne mobile) gagne face à Random Forest sur série constante."""
    df_const, open_dates = _make_synthetic_sales_df(days=100, pattern="constant")
    res = train_evaluate_and_forecast_product(
        sku="CONST-SKU",
        sku_sales_df=df_const,
        closed_weekdays=(5,),
        val_days=20, test_days=20,
    )
    assert res.validation_benchmarks["moving_average"].mae == 0.0
    assert res.validation_benchmarks["moving_average"].rmse == 0.0
    assert res.selected_model == "moving_average"


def test_multi_horizon_7_14_30_and_closed_weekdays(tmp_path) -> None:
    """Vérifie la génération des horizons 7, 14, 30 j et la mise à 0 des jours fermés."""
    df_sales, open_dates = _make_synthetic_sales_df(days=120, pattern="trend_seasonal")
    res = train_evaluate_and_forecast_product(
        sku="SEASON-SKU",
        sku_sales_df=df_sales,
        closed_weekdays=(5,),
        val_days=20, test_days=20,
        models_dir=tmp_path,
    )
    assert 5 in res.closed_weekdays  # Samedi détecté fermé
    assert set(res.horizon_forecasts.keys()) == {7, 14, 30}
    for h, hdf in res.horizon_forecasts.items():
        assert len(hdf) == h
        assert (hdf["predicted_qty"] >= 0.0).all()
        closed_rows = hdf[~hdf["is_store_open"]]
        assert (closed_rows["predicted_qty"] == 0.0).all()


@pytest.mark.mysql
def test_mysql_forecast_persistence_and_store_isolation(mysql_engine, tmp_path) -> None:
    """Vérifie l'enregistrement F2 dans MySQL (`forecasts`) et l'isolation par `store_id`."""
    engine = mysql_engine
    initialize_database(engine)
    sf = create_session_factory(engine)
    tag = uuid.uuid4().hex[:6].upper()

    with session_scope(sf) as s:
        sa = Store(code=f"FC-A-{tag}", name="Store Forecast A", is_demo=False)
        sb = Store(code=f"FC-B-{tag}", name="Store Forecast B", is_demo=False)
        s.add_all([sa, sb])
        s.flush()
        id_a, id_b = sa.id, sb.id

    try:
        from decimal import Decimal

        with session_scope(sf) as s:
            repo_a = StoreScopedRepository(s, id_a)
            repo_a.create_product(
                sku=f"FCSKU-{tag}",
                name="Produit Test Prévision",
                unit_price=Decimal("20.00"),
                purchase_cost=Decimal("10.00"),
                initial_stock=50,
            )

        df_syn, _ = _make_synthetic_sales_df(days=90, pattern="trend_seasonal")
        sales_import = pd.DataFrame(
            {
                "sku": f"FCSKU-{tag}",
                "sale_date": df_syn["sale_date"].dt.strftime("%Y-%m-%d"),
                "quantity_sold": df_syn["quantity_sold"].astype(int),
                "revenue": df_syn["quantity_sold"].astype(int) * 20.0,
            }
        )
        val_sales = validate_and_clean_dataframe(sales_import, "sales")
        commit_import_to_mysql(sf, id_a, val_sales, "fc_sales.csv", "csv")

        run_id, results, saved_rows = run_forecast_for_store(
            session_factory=sf, store_id=id_a, skus=[f"FCSKU-{tag}"], val_days=14, test_days=14, models_dir=tmp_path
        )
        assert len(results) == 1
        assert saved_rows == 7 + 14 + 30  # 51 lignes

        with session_scope(sf) as s:
            cnt_a = s.execute(
                select(func.count(Forecast.id)).where(Forecast.store_id == id_a, Forecast.run_id == run_id)
            ).scalar_one()
            cnt_b = s.execute(select(func.count(Forecast.id)).where(Forecast.store_id == id_b)).scalar_one()
            saved = s.scalars(select(Forecast).where(Forecast.run_id == run_id)).all()
            result = results[0]
            scores = result.test_benchmarks[result.selected_model].by_horizon
            for row in saved:
                if row.horizon_days == 30:
                    assert row.mae is row.rmse is row.wape is None
                else:
                    assert float(row.mae) == pytest.approx(scores[row.horizon_days]["mae"], abs=0.000051)
            assert cnt_a == 51
            assert cnt_b == 0
    finally:
        with session_scope(sf) as s:
            for sid in (id_a, id_b):
                st = s.get(Store, sid)
                if st is not None:
                    s.delete(st)
