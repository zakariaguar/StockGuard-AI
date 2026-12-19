import json

import pandas as pd
from sqlalchemy import select
import streamlit as st

from src.database import DEMO_STORE_CODE, ImportRecord
from src.preprocessing import (IMPORT_SCHEMAS, commit_import_to_mysql, generate_empty_template_csv_bytes,
                               load_demo_uci_into_mysql, read_tabular_file, validate_and_clean_dataframe)
from src.utils.config import get_app_paths
from .components import cards, link, note, section, table
from .language import TYPES, en, t
from .state import invalidate


def render(s, shop, sf):
    # Release the read transaction before the import service starts its own.
    s.expunge(shop)
    s.rollback()
    note(t("Commencez par les produits. Les ventes alimentent la prévision, les stocks permettent de calculer les risques. Fournisseurs et commandes sont facultatifs. Importez les fournisseurs référencés en premier."))
    with st.container(key="sgForm"):
        section("01   Choisir les données")
        names = {k:t(v) for k,v in TYPES.items()}
        kind = st.segmented_control(t("Données"), list(TYPES), format_func=names.__getitem__,
                                    default="products", label_visibility="collapsed", width="stretch") or "products"
        schema = IMPORT_SCHEMAS[kind]
        a, b = st.columns([3, 1], vertical_alignment="center")
        a.write(t("**Obligatoires**")+"  ·  "+", ".join(schema.required_columns))
        a.caption(t("Facultatives")+"  ·  "+(", ".join(schema.optional_columns) or "—"))
        b.download_button(t("Modèle CSV"), generate_empty_template_csv_bytes(kind),
                          schema.template_filename, "text/csv", icon=":material/download:", width="stretch")
        st.divider()
        section("02   Déposer un fichier")
        uploaded = st.file_uploader(t("Aperçu uniquement en démo · CSV ou Excel")
                                    if shop.is_demo else t("CSV ou Excel"),
                                    type=["csv","xlsx"], key=f"upload_{shop.id}_{kind}")
        if uploaded is not None:
            preview(uploaded, kind, shop, sf)
    if shop.is_demo and shop.code == DEMO_STORE_CODE:
        with st.expander(t("Jeu de démonstration · UCI Online Retail II")):
            path = get_app_paths().data_processed/"uci_preparation_report.json"
            if path.exists():
                data = json.loads(path.read_text(encoding="utf8"))
                cards(("Lignes brutes", data["cleaning"]["raw_rows"],"bars",1),
                      ("Ventes valides", data["cleaning"]["valid_sales_rows"],"check",0),
                      ("Produits", data["demo_products_count"],"box",4),
                      ("Ventes journalières", data["demo_daily_sales_rows"],"trend",1))
            allow = st.checkbox(t("Actualiser les données simulées de cette démo uniquement"))
            if st.button(t("Charger la démo"), disabled=not allow):
                with st.spinner(t("Chargement…")):
                    result = load_demo_uci_into_mysql(sf, store_id=shop.id)
                    invalidate()
                    st.success(t("Démonstration actualisée."))
                    st.json(result)
    section("Historique des imports")
    rows = list(s.scalars(select(ImportRecord).where(ImportRecord.store_id == shop.id)
                          .order_by(ImportRecord.id.desc()).limit(20)))
    if rows:
        table([{"ID": r.id, "Date": r.created_at, t("Fichier"): r.filename, "Format": r.file_format,
                "Type": t(TYPES.get(r.import_type, r.import_type)), "Total": r.rows_total,
                t("Valides"): r.rows_valid, t("Rejets"): r.rows_rejected, "status": r.status}
               for r in rows], height=245)
        with st.expander(t("Dernier rapport")):
            st.json(rows[0].report_json or {})
    else:
        st.caption(t("Aucun fichier enregistré."))
    link(2)


def preview(file, kind, shop, sf):
    try:
        frame, extension = read_tabular_file(file.getvalue(), filename=file.name)
        result = validate_and_clean_dataframe(frame, kind)
    except Exception:
        st.error(t("Lecture impossible. Vérifiez le format et le modèle."))
        return
    section("03   Vérifier les lignes")
    st.dataframe(frame.head(10), hide_index=True)
    cards(("Lues",result.rows_total,"bars",1), ("Valides",result.rows_valid,"check",0),
          ("Rejetées",result.rows_rejected,"risk",2), ("Doublons",result.duplicates_removed,"box",3))
    for warning in result.warnings:
        st.warning("Duplicates removed. Only the first occurrence was retained." if en() else warning)
    if result.missing_columns:
        st.error(t("Colonnes manquantes · ")+", ".join(result.missing_columns))
    if result.errors:
        errors = pd.DataFrame(result.errors)
        if en():
            errors["error"] = "Invalid field. Check the required values, types and ranges."
        st.dataframe(errors, hide_index=True)
    if result.is_ready_to_commit:
        section("04   Confirmer les données nettoyées")
        st.dataframe(result.cleaned_df.head(10), hide_index=True)
        if shop.is_demo:
            st.info(t("Enregistrement réservé à un magasin hors démo."))
        elif st.button(t("Confirmer l’import"), type="primary"):
            try:
                saved = commit_import_to_mysql(sf, shop.id, result, file.name, extension)
            except Exception:
                st.error(t("Import annulé. Vérifiez les références et les types."))
                return
            invalidate()
            st.success(t("Ajouts / mises à jour / rejets")+
                       f" · {saved.inserted_count} / {saved.updated_count} / {saved.rows_rejected}")
