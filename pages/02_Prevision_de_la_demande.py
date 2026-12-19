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
    Product,
    check_connection,
    create_mysql_engine,
    create_session_factory,
    ensure_demo_store,
    session_scope,
)
from src.forecasting import (
    load_store_sales_dataframe,
    prepare_daily_series,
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
    ok_db, _ = check_connection(engine)
    if not ok_db:
        st.error("Base MySQL indisponible.")
        return

    with session_scope(session_factory) as session:
        demo_store = ensure_demo_store(session)
        store_id = demo_store.id
        sales_df, sku_ids = load_store_sales_dataframe(session, store_id)
        products = session.execute(select(Product.sku, Product.name).where(
            Product.store_id == store_id).order_by(Product.sku)).all()

    if demo_store.is_demo:
        st.info(
            f"**Mode démonstration** (`{demo_store.code}`) — Les ventes historiques proviennent d'UCI Online Retail II. "
            "Note méthodologique : les ventes passées peuvent sous-estimer la demande réelle lors de ruptures de stock."
        )

        st.caption("Démo UCI sélectionnée, non représentative. Samedi présumé fermé sauf activité historique. "
                   "Un jour actif sans vente du produit vaut zéro. Les autres dates sans activité sont inconnues "
                   "et exclues des scores. Les fenêtres sont calendaires.")
    if not products:
        st.warning("Aucun produit disponible.")
        return
    label_to_sku = {f"{sku} — {name}": sku for sku, name in products}

    col_sel1, col_sel2, col_sel3 = st.columns([2, 1, 1])
    with col_sel1:
        selected_label = st.selectbox("Produit (SKU)", options=list(label_to_sku.keys()))
        selected_sku = label_to_sku[selected_label]
    with col_sel2:
        horizon_view = st.selectbox("Horizon affiché (jours)", options=[7, 14, 30], index=2)
    with col_sel3:
        val_days = st.slider("Validation (jours)", 7, 45, 30)
        test_days = st.slider("Test final (jours)", 7, 45, 30)

    b1, b2 = st.columns(2)
    with b1:
        run_single = st.button("🔮 Prévoir ce produit et enregistrer", type="primary", width="stretch")
    with b2:
        run_all = st.button("⚡ Prévoir tous les produits du magasin", type="secondary", width="stretch")

    key = (store_id, val_days, test_days)
    if run_single or run_all:
        with st.spinner("Évaluation et prévisions en cours…"):
            run_id, results, saved_rows = run_forecast_for_store(
                session_factory, store_id, skus=[selected_sku] if run_single else None,
                val_days=val_days, test_days=test_days, models_dir=get_app_paths().models,
            )
        st.session_state["f2_results"] = (key, {r.sku: r for r in results})
        if saved_rows:
            st.success(f"Exécution `{run_id}` enregistrée dans MySQL ({saved_rows} lignes).")
        skipped = [r.sku for r in results if not r.horizon_forecasts]
        if skipped:
            st.warning("Sans historique, aucune prévision enregistrée pour " + ", ".join(skipped))

    previous_key, cached = st.session_state.get("f2_results", (None, {}))
    res = cached.get(selected_sku) if previous_key == key else None
    if res:
        st.info(res.status_note)
    if res and res.horizon_forecasts:
        st.divider()
        winner_label = MODEL_LABELS_FR[res.selected_model]
        winner_bench = res.test_benchmarks.get(res.selected_model)
        st.metric("Modèle retenu", winner_label)
        if res.train_start_date is not None:
            st.caption(f"Apprentissage du {res.train_start_date.date()} au {res.train_end_date.date()}. "
                       "Les scores portent sur les dates observées uniquement.")
        for title, scores, start, end in (
            ("Validation · sélection", res.validation_benchmarks, res.val_start_date, res.val_end_date),
            ("Test final · évaluation", res.test_benchmarks, res.test_start_date, res.test_end_date),
        ):
            if not scores:
                continue
            st.subheader(title)
            st.caption(f"Du {start.date()} au {end.date()} · sélection sur le RMSE de validation puis la MAE")
            rows = []
            for name, bench in scores.items():
                for label, values in [("Fenêtre entière", vars(bench)), (f"J+{horizon_view}", bench.by_horizon.get(horizon_view))]:
                    if values:
                        w = values["wape"]
                        rows.append({"Modèle": MODEL_LABELS_FR[name], "Période": label,
                                     "MAE": round(values["mae"], 3), "RMSE": round(values["rmse"], 3),
                                     "WAPE (%)": None if w is None else round(100*w, 2)})
            st.dataframe(pd.DataFrame(rows), hide_index=True)
            st.caption("J+H couvre les H premiers jours si disponibles. WAPE indéfini si le total observé est nul.")
        open_series = prepare_daily_series(
            sales_df[sales_df["sku"] == selected_sku], res.closed_weekdays,
            sales_df.sale_date.max(), sales_df.sale_date.unique(),
        )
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
                y=winner_bench.predictions if winner_bench else [],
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
        st.plotly_chart(fig, width="stretch")
        with st.expander("Calendrier historique · 90 derniers jours"):
            st.dataframe(hist_tail.rename(columns={"sale_date": "Date", "quantity_sold": "Ventes",
                                                   "day_status": "Statut"}).replace({
                "sale": "Vente", "zero_sale": "Ouvert sans vente", "missing": "Inconnu",
                "closed": "Fermeture présumée", "exceptional_open": "Ouverture exceptionnelle",
            }), hide_index=True)

        h7 = float(res.horizon_forecasts[7]["predicted_qty"].sum())
        h14 = float(res.horizon_forecasts[14]["predicted_qty"].sum())
        h30 = float(res.horizon_forecasts[30]["predicted_qty"].sum())
        k1, k2, k3 = st.columns(3)
        k1.metric("Demande cumulée prévue (7 j)", f"{h7:.1f} unités")
        k2.metric("Demande cumulée prévue (14 j)", f"{h14:.1f} unités")
        k3.metric("Demande cumulée prévue (30 j)", f"{h30:.1f} unités")

        with st.expander(f"Détail des prévisions journalières ({horizon_view} jours)"):
            st.dataframe(fut_df, width="stretch")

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

        history = session.execute(
            select(Forecast.run_id, Forecast.target_date, Forecast.predicted_qty,
                   Forecast.model_name, Forecast.mae, Forecast.rmse, Forecast.wape)
            .where(Forecast.store_id == store_id, Forecast.product_id == sku_ids[selected_sku],
                   Forecast.horizon_days == horizon_view)
            .order_by(Forecast.forecast_created_at.desc(), Forecast.target_date)
        ).all()
    if history:
        frame = pd.DataFrame(history, columns=["Run", "Date", "Quantité", "Modèle", "MAE", "RMSE", "WAPE"])
        chosen = st.selectbox("Prévisions enregistrées pour ce produit", frame["Run"].unique().tolist())
        st.caption("WAPE en ratio. F2H indique les scores de test par horizon. Les anciens résultats utilisent le protocole précédent.")
        st.dataframe(frame[frame["Run"] == chosen], hide_index=True)
    if not runs:
        st.caption("Aucun run de prévision encore enregistré pour ce magasin.")
    else:
        runs_df = pd.DataFrame(runs, columns=["Run", "Modèle retenu", "Produits", "Lignes", "Date"])
        st.dataframe(runs_df, width="stretch")


if __name__ == "__main__":
    main()
