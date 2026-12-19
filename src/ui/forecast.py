import pandas as pd
from sqlalchemy import func, select
import streamlit as st

from src.database import Forecast, Product
from src.forecasting import prepare_daily_series, run_forecast_for_store
from src.utils.config import get_app_paths
from .charts import timeline
from .components import csv, fmt, horizon, link, note, section, table
from .language import t
from .state import invalidate, pref, sales


def model(name):
    return t({"moving_average":"Moyenne mobile","seasonal_naive":"Naïf saisonnier",
              "random_forest":"Random Forest"}.get(name, name))


def render(s, shop, sf):
    sid = shop.id
    df, ids = sales(s, sid)
    products = s.execute(select(Product.sku, Product.name).where(Product.store_id == sid).order_by(Product.sku)).all()
    if not products or df.empty:
        st.info(t("Ajoutez des produits et des ventes."))
        link(1)
        return
    choices = {f"{sku} — {name}": sku for sku, name in products}
    with st.container(key="sgFilters"):
        a, b = st.columns([3, 1])
        sku = choices[a.selectbox(t("Produit"), list(choices))]
        with b:
            h = horizon()
        with st.expander(t("Évaluation chronologique")):
            a, b = st.columns(2)
            val = a.slider(t("Validation (jours)"), 7, 45, 30)
            test = b.slider(t("Test final (jours)"), 7, 45, 30)
            st.caption(t("Sélection sur la RMSE de validation puis la MAE. Les jours inconnus sont exclus des scores."))
        a, b = st.columns(2)
        one = a.button(t("Prévoir et enregistrer"), type="primary", icon=":material/monitoring:")
        all_items = b.button(t("Prévoir tout le catalogue"), icon=":material/apps:")
    key = (sid, val, test)
    if one or all_items:
        # Do not keep a read snapshot or hold a pooled connection during training.
        s.expunge(shop)
        s.rollback()
        with st.spinner(t("Apprentissage et enregistrement…"), show_time=True):
            rid, results, count = run_forecast_for_store(sf, sid, skus=[sku] if one else None, val_days=val,
                                                         test_days=test, models_dir=get_app_paths().models)
        invalidate()
        st.session_state.f2_results = key, {r.sku:r for r in results}, rid
        if count:
            st.success(f"{rid} · {count} "+t("lignes enregistrées"))
        gaps = [r.sku for r in results if not r.horizon_forecasts]
        if gaps:
            st.warning(t("Sans historique · ")+", ".join(gaps))
    old, cache, last = st.session_state.get("f2_results", (None, {}, None))
    history = s.execute(select(Forecast.run_id, Forecast.target_date, Forecast.predicted_qty, Forecast.model_name,
                               Forecast.mae, Forecast.rmse, Forecast.wape)
                        .where(Forecast.store_id == sid, Forecast.product_id == ids[sku], Forecast.horizon_days == h)
                        .order_by(Forecast.forecast_created_at.desc(), Forecast.id.desc())).all()
    hist = prepare_daily_series(df[df.sku == sku], (5,) if shop.is_demo else (),
                                df.sale_date.max(), df.sale_date.unique()).tail(90)
    observed = {d: float(v) if pd.notna(v) else None for d, v in zip(hist.sale_date, hist.quantity_sold)}
    if history:
        frame = pd.DataFrame(history, columns=["run","Date","qty","model","mae","rmse","wape"])
        chosen = st.selectbox(t("Prévisions enregistrées"), list(frame.run.unique()))
        view = frame[frame.run == chosen].sort_values("Date").copy()
        res = cache.get(sku) if old == key and chosen == last else None
        row = view.iloc[0]
        cols = st.columns([1.6,1,1,1])
        cols[0].metric(t("Modèle retenu"), model(row.model))
        for col, k in zip(cols[1:], [7,14,30]):
            total = s.scalar(select(func.sum(Forecast.predicted_qty)).where(
                Forecast.store_id == sid, Forecast.product_id == ids[sku], Forecast.run_id == chosen,
                Forecast.horizon_days == k).having(func.count(Forecast.id) == k))
            col.metric(t("Demande · ")+str(k)+t(" j"),fmt(total,1))
        bench = res.test_benchmarks.get(res.selected_model) if res else None
        with st.container(border=True):
            section("Historique et prévisions")
            timeline(observed, dict(zip(view.Date, view.qty.astype(float))),
                     dict(zip(res.test_dates, bench.predictions)) if bench else None)
        w = row.wape
        st.write(f"MAE **{fmt(row.mae,2)}**   ·   RMSE **{fmt(row.rmse,2)}**   ·   WAPE **{fmt(w*100 if w is not None else None,2)} %**")
        if w is None or 100*w >= pref("wape",50):
            st.warning(t("Prévision fragile ou non évaluée. Vérifiez les hypothèses avant achat."))
        if not chosen.startswith("F2H-"):
            st.caption(t("Ancien protocole de test."))
        if res:
            if res.train_start_date is not None:
                st.caption(t("Apprentissage")+f" · {res.train_start_date.date()} — {res.train_end_date.date()}")
            for title, scores, start, end in [
                ("Validation · sélection",res.validation_benchmarks,res.val_start_date,res.val_end_date),
                ("Test indépendant",res.test_benchmarks,res.test_start_date,res.test_end_date)]:
                if scores:
                    section(title)
                    st.caption(f"{start.date()} — {end.date()}")
                    table([dict(model=model(k), window=window, mae=round(v["mae"],3), rmse=round(v["rmse"],3),
                                wape=round(100*v["wape"],2) if v["wape"] is not None else None)
                           for k, b in scores.items() for window,v in [(t("Entière"),vars(b)),(str(h),b.by_horizon.get(h))]
                           if v])
            if not res.validation_benchmarks:
                st.info(t("Historique court, moyenne sans scores."))
        else:
            st.caption(t("Le classement des modèles apparaît après génération ou dans Explicabilité."))
        view["model"] = view["model"].map(model)
        view["wape"] = pd.to_numeric(view.wape)*100
        with st.expander(t("Détail journalier")):
            table(view)
        csv(view, "F2")
    else:
        note(t("Générez une prévision pour afficher les scores."))
        timeline(observed, {})
    with st.expander(t("Calendrier et historique des exécutions")):
        st.caption(t("Les ventes observées peuvent sous-estimer la demande."))
        st.dataframe(hist, hide_index=True)
        runs = s.execute(select(Forecast.run_id, Forecast.model_name, func.count(func.distinct(Forecast.product_id)),
                                func.count(Forecast.id),func.max(Forecast.forecast_created_at))
                         .where(Forecast.store_id == sid).group_by(Forecast.run_id, Forecast.model_name)
                         .order_by(func.max(Forecast.forecast_created_at).desc()).limit(15)).all()
        table(pd.DataFrame(runs,columns=["run","model",t("Produits"),t("Lignes"),"Date"]))
    link(3)
