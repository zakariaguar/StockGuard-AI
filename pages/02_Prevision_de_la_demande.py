"""Page F2 : Prévision de la demande par Machine Learning et baselines (horizons 7, 14, 30 j)."""

from pathlib import Path
import sys

import pandas as pd
import plotly.graph_objects as go
from sqlalchemy import func, select
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database import (
    Forecast,
    check_connection,
    create_mysql_engine,
    create_session_factory,
    ensure_demo_store,
    session_scope,
)
from src.forecasting import (
    load_store_sales_dataframe,
    prepare_open_day_series,
    run_forecast_for_store,
)
from src.utils.config import get_app_paths

MODEL_LABELS_FR = {
    "random_forest": "Random Forest (ML)",
    "moving_average": "Moyenne mobile (7 j)",
    "seasonal_naive": "Naïve saisonnière",
}


@st.cache_resource
def _get_engine_and_factory():
    engine = create_mysql_engine()
    return engine, create_session_factory(engine)


def main() -> None:
    """Affiche la page F2 — Prévision de la demande."""
    st.set_page_config(page_title="Prévision de la demande — StockGuard AI", page_icon="📈", layout="wide")
    st.title("📈 Prévision de la demande (F2)")
    st.caption(
        "Comparaison chronologique sans fuite de données : Random Forest vs Moyenne mobile vs Prévision naïve saisonnière."
    )

    engine, session_factory = _get_engine_and_factory()
    ok_db, db_msg = check_connection(engine)
    if not ok_db:
        st.error(f"Base MySQL indisponible : {db_msg}")
        return

    with session_scope(session_factory) as session:
        demo_store = ensure_demo_store(session)
        store_id = demo_store.id
        sales_df, _ = load_store_sales_dataframe(session, store_id)

    if demo_store.is_demo:
        st.info(
            f"**Mode démonstration** (`{demo_store.code}`) — Les ventes historiques proviennent d'UCI Online Retail II. "
            "Note méthodologique : les ventes passées peuvent sous-estimer la demande réelle lors de ruptures de stock."
        )

    if sales_df.empty:
        st.warning("Aucune vente trouvée dans MySQL. Chargez d'abord des données via la page Importation des données.")
        return

    sku_options = (
        sales_df[["sku", "name"]]
        .drop_duplicates()
        .sort_values("sku")
        .assign(label=lambda d: d["sku"] + " — " + d["name"])
    )
    label_to_sku = dict(zip(sku_options["label"], sku_options["sku"]))

    col_sel1, col_sel2, col_sel3 = st.columns([2, 1, 1])
    with col_sel1:
        selected_label = st.selectbox("Produit (SKU)", options=list(label_to_sku.keys()))
        selected_sku = label_to_sku[selected_label]
    with col_sel2:
        horizon_view = st.selectbox("Horizon affiché (jours)", options=[7, 14, 30], index=2)
    with col_sel3:
        eval_days = st.slider("Fenêtre de test chronologique", min_value=14, max_value=45, value=30)

    b1, b2 = st.columns(2)
    with b1:
        run_single = st.button("🔮 Prévoir ce produit et enregistrer", type="primary", use_container_width=True)
    with b2:
        run_all = st.button("⚡ Prévoir tous les produits du magasin", type="secondary", use_container_width=True)

    if run_single:
        with st.spinner("Entraînement, évaluation chronologique et prévision récursive en cours..."):
            run_id, results, saved_rows = run_forecast_for_store(
                session_factory=session_factory,
                store_id=store_id,
                skus=[selected_sku],
                eval_days=eval_days,
                models_dir=get_app_paths().models,
            )
        st.session_state["last_forecast_result"] = results[0]
        st.success(f"Run `{run_id}` enregistré dans MySQL ({saved_rows} lignes sur horizons 7, 14 et 30 jours).")

    if run_all:
        with st.spinner("Calcul des prévisions pour tous les produits du magasin..."):
            run_id, results, saved_rows = run_forecast_for_store(
                session_factory=session_factory,
                store_id=store_id,
                skus=None,
                eval_days=eval_days,
                models_dir=get_app_paths().models,
            )
        match = [r for r in results if r.sku == selected_sku]
        if match:
            st.session_state["last_forecast_result"] = match[0]
        summary_counts = pd.Series([r.selected_model for r in results]).value_counts().to_dict()
        st.success(
            f"Run global `{run_id}` terminé : {len(results)} produits, {saved_rows} lignes enregistrées. "
            f"Modèles retenus : {summary_counts}."
        )

    res = st.session_state.get("last_forecast_result")
    if res is not None and res.sku == selected_sku:
        st.divider()
        winner_label = MODEL_LABELS_FR.get(res.selected_model, res.selected_model)
        winner_bench = res.benchmarks[res.selected_model]

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Modèle retenu (meilleur RMSE)", winner_label)
        m2.metric("MAE (test)", f"{winner_bench.mae:.2f}")
        m3.metric("RMSE (test)", f"{winner_bench.rmse:.2f}")
        m4.metric(
            "WAPE (test)",
            f"{winner_bench.wape * 100:.1f} %" if winner_bench.wape is not None else "Non défini (somme = 0)",
        )

        st.subheader("Comparaison des modèles sur la période de test chronologique")
        st.caption(
            f"Apprentissage : {res.train_start_date.date()} → {res.train_end_date.date()} | "
            f"Test hors-échantillon : {res.test_start_date.date()} → {res.test_end_date.date()}"
        )
        comp_rows = [
            {
                "Modèle": MODEL_LABELS_FR.get(name, name),
                "Retenu": "✅ Oui" if name == res.selected_model else "Non",
                "MAE": bench.mae,
                "RMSE": bench.rmse,
                "WAPE (%)": round(bench.wape * 100, 2) if bench.wape is not None else None,
            }
            for name, bench in res.benchmarks.items()
        ]
        st.dataframe(pd.DataFrame(comp_rows).sort_values("RMSE"), use_container_width=True)

        # Graphique interactif Plotly
        open_dates = pd.DatetimeIndex(sorted(pd.to_datetime(sales_df["sale_date"]).unique()))
        open_series = prepare_open_day_series(sales_df[sales_df["sku"] == selected_sku], open_dates)
        hist_tail = open_series.tail(90)
        fut_df = res.horizon_forecasts[horizon_view]

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=hist_tail["sale_date"],
                y=hist_tail["quantity_sold"],
                mode="lines",
                name="Ventes historiques (jours ouverts)",
                line={"color": "#0F766E", "width": 2},
            )
        )
        fig.add_trace(
            go.Scatter(
                x=res.test_dates,
                y=winner_bench.predictions,
                mode="lines",
                name=f"Prévision test — {winner_label}",
                line={"color": "#D97706", "width": 2, "dash": "dot"},
            )
        )
        fig.add_trace(
            go.Scatter(
                x=pd.to_datetime(fut_df["target_date"]),
                y=fut_df["predicted_qty"],
                mode="lines+markers",
                name=f"Prévision future ({horizon_view} j)",
                line={"color": "#2563EB", "width": 2.5},
            )
        )
        fig.update_layout(
            title=f"Historique et prévision à {horizon_view} jours — {selected_sku}",
            xaxis_title="Date",
            yaxis_title="Quantité journalière",
            hovermode="x unified",
            height=430,
        )
        st.plotly_chart(fig, use_container_width=True)

        h7 = float(res.horizon_forecasts[7]["predicted_qty"].sum())
        h14 = float(res.horizon_forecasts[14]["predicted_qty"].sum())
        h30 = float(res.horizon_forecasts[30]["predicted_qty"].sum())
        k1, k2, k3 = st.columns(3)
        k1.metric("Demande cumulée prévue (7 j)", f"{h7:.1f} unités")
        k2.metric("Demande cumulée prévue (14 j)", f"{h14:.1f} unités")
        k3.metric("Demande cumulée prévue (30 j)", f"{h30:.1f} unités")

        with st.expander(f"Détail des prévisions journalières ({horizon_view} jours)"):
            st.dataframe(fut_df, use_container_width=True)

    st.divider()
    st.subheader("Derniers runs de prévision enregistrés dans MySQL")
    with session_scope(session_factory) as session:
        runs = session.execute(
            select(
                Forecast.run_id,
                Forecast.model_name,
                func.count(func.distinct(Forecast.product_id)).label("nb_produits"),
                func.count(Forecast.id).label("nb_lignes"),
                func.min(Forecast.forecast_created_at).label("date_run"),
            )
            .where(Forecast.store_id == store_id)
            .group_by(Forecast.run_id, Forecast.model_name)
            .order_by(func.min(Forecast.forecast_created_at).desc())
            .limit(15)
        ).all()

    if not runs:
        st.caption("Aucun run de prévision encore enregistré pour ce magasin.")
    else:
        runs_df = pd.DataFrame(runs, columns=["Run", "Modèle retenu", "Produits", "Lignes", "Date"])
        st.dataframe(runs_df, use_container_width=True)


if __name__ == "__main__":
    main()
