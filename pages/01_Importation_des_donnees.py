"""Page F1 : Importation intelligente des données CSV/Excel et chargement démonstration UCI."""

import json
from pathlib import Path
import sys

import pandas as pd
from sqlalchemy import select
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database import (
    DEMO_STORE_CODE,
    ImportRecord,
    check_connection,
    create_mysql_engine,
    create_session_factory,
    ensure_demo_store,
    session_scope,
)
from src.preprocessing import (
    IMPORT_SCHEMAS,
    commit_import_to_mysql,
    generate_empty_template_csv_bytes,
    load_demo_uci_into_mysql,
    read_tabular_file,
    validate_and_clean_dataframe,
)
from src.utils.config import get_app_paths


@st.cache_resource
def _get_engine_and_factory():
    engine = create_mysql_engine()
    return engine, create_session_factory(engine)


def main() -> None:
    """Affiche l'interface complète de la fonctionnalité F1."""
    st.set_page_config(page_title="Importation des données — StockGuard AI", page_icon="📥", layout="wide")

    st.title("📥 Importation des données")
    st.caption("Fonctionnalité F1 — Modèles CSV, validation qualité, nettoyage, mode démonstration UCI et persistance MySQL.")

    engine, session_factory = _get_engine_and_factory()
    ok_db, db_msg = check_connection(engine)
    if not ok_db:
        st.error(f"Base MySQL indisponible : {db_msg}")
        return

    with session_scope(session_factory) as session:
        demo_store = ensure_demo_store(session)
        store_id = demo_store.id
        store_label = f"{demo_store.name} ({demo_store.code})"

    if demo_store.is_demo:
        st.info(
            f"**Mode démonstration actif** — Magasin courant : `{store_label}` (id={store_id}). "
            "Les ventes historiques proviennent du dataset réel **UCI Online Retail II** ; les stocks initiaux, "
            "coûts d'achat, délais fournisseurs et commandes en cours générés pour la démo sont marqués `is_demo_generated=True`."
        )

    # 1. Modèles CSV téléchargeables
    st.subheader("1. Télécharger les modèles CSV vides")
    cols = st.columns(len(IMPORT_SCHEMAS))
    for col, (import_type, schema) in zip(cols, IMPORT_SCHEMAS.items()):
        with col:
            st.download_button(
                label=f"⬇️ {schema.label_fr}",
                data=generate_empty_template_csv_bytes(import_type),
                file_name=schema.template_filename,
                mime="text/csv",
                use_container_width=True,
                key=f"dl_{import_type}",
            )

    st.divider()

    # 2. Chargement du mode démonstration UCI Online Retail II
    st.subheader("2. Charger les données de démonstration UCI Online Retail II")
    st.write(
        "Charge le sous-ensemble préparé (35 produits historiques réels + paramètres de démonstration générés) "
        "dans MySQL de façon idempotente (sans duplication en cas de réexécution)."
    )
    report_path = get_app_paths().data_processed / "uci_preparation_report.json"
    if report_path.exists():
        prep_report = json.loads(report_path.read_text(encoding="utf-8"))
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Transactions brutes UCI", f"{prep_report['cleaning']['raw_rows']:,}".replace(",", " "))
        c2.metric("Ventes valides nettoyées", f"{prep_report['cleaning']['valid_sales_rows']:,}".replace(",", " "))
        c3.metric("Produits démo sélectionnés", prep_report["demo_products_count"])
        c4.metric("Lignes ventes journalières démo", prep_report["demo_daily_sales_rows"])

    if st.button("🚀 Charger le jeu de démonstration UCI dans MySQL", type="secondary"):
        try:
            summary = load_demo_uci_into_mysql(session_factory, store_id=store_id)
            st.success(
                f"Jeu de démonstration chargé dans `{DEMO_STORE_CODE}` : "
                f"{summary['suppliers_total']} fournisseurs, {summary['products_total']} produits, "
                f"{summary['inventory_total']} stocks, {summary['sales_total']} ventes journalières, "
                f"{summary['purchase_orders_total']} commandes en cours."
            )
        except Exception as exc:
            st.error(f"Impossible de charger les données de démonstration : {exc}")

    st.divider()

    # 3. Importation intelligente d'un fichier CSV ou Excel
    st.subheader("3. Importer un fichier CSV ou Excel")
    selected_type = st.selectbox(
        "Type de données à importer",
        options=list(IMPORT_SCHEMAS.keys()),
        format_func=lambda k: f"{IMPORT_SCHEMAS[k].label_fr} ({k})",
    )
    schema = IMPORT_SCHEMAS[selected_type]
    st.caption(
        f"Colonnes obligatoires : `{', '.join(schema.required_columns)}` | "
        f"Colonnes optionnelles : `{', '.join(schema.optional_columns)}`"
    )

    uploaded = st.file_uploader("Choisissez un fichier CSV ou Excel (.xlsx)", type=["csv", "xlsx", "xls"])
    if uploaded is not None:
        try:
            df_raw, file_fmt = read_tabular_file(uploaded.getvalue(), filename=uploaded.name)
            st.markdown("**Aperçu des premières lignes du fichier brut**")
            st.dataframe(df_raw.head(10), use_container_width=True)

            validation = validate_and_clean_dataframe(df_raw, selected_type)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Lignes lues", validation.rows_total)
            m2.metric("Lignes valides", validation.rows_valid)
            m3.metric("Lignes rejetées", validation.rows_rejected)
            m4.metric("Doublons retirés", validation.duplicates_removed)

            for warn in validation.warnings:
                st.warning(warn)

            if validation.missing_columns:
                st.error(f"Colonnes obligatoires manquantes : {', '.join(validation.missing_columns)}")
            elif validation.errors:
                st.error(f"{len(validation.errors)} erreur(s) détectée(s) lors de la validation :")
                st.dataframe(pd.DataFrame(validation.errors), use_container_width=True)

            if validation.is_ready_to_commit:
                st.markdown("**Aperçu des données nettoyées prêtes pour l'enregistrement**")
                st.dataframe(validation.cleaned_df.head(10), use_container_width=True)
                if st.button("✅ Confirmer et enregistrer dans MySQL", type="primary"):
                    try:
                        res = commit_import_to_mysql(
                            session_factory=session_factory,
                            store_id=store_id,
                            validation=validation,
                            filename=uploaded.name,
                            file_format=file_fmt,
                        )
                        st.success(
                            f"Import #{res.import_id} enregistré : {res.inserted_count} insertion(s), "
                            f"{res.updated_count} mise(s) à jour, {res.rows_rejected} ligne(s) rejetée(s)."
                        )
                    except Exception as exc:
                        st.error(f"Transaction annulée (aucune insertion partielle effectuée) : {exc}")
            elif not validation.missing_columns:
                st.warning("Aucune ligne valide disponible pour l'enregistrement.")
        except Exception as exc:
            st.error(f"Erreur de lecture du fichier : {exc}")

    st.divider()

    # 4. Historique et rapports d'importation
    st.subheader("4. Historique et rapports d'importation")
    with session_scope(session_factory) as session:
        records = list(
            session.execute(
                select(ImportRecord)
                .where(ImportRecord.store_id == store_id)
                .order_by(ImportRecord.id.desc())
                .limit(20)
            )
            .scalars()
            .all()
        )
        history_rows = [
            {
                "id": r.id,
                "date": str(r.created_at),
                "fichier": r.filename,
                "format": r.file_format,
                "type": r.import_type,
                "total": r.rows_total,
                "valides": r.rows_valid,
                "rejetees": r.rows_rejected,
                "statut": r.status,
                "rapport": r.report_json,
            }
            for r in records
        ]

    if not history_rows:
        st.caption("Aucun import enregistré pour ce magasin pour le moment.")
    else:
        hist_df = pd.DataFrame(history_rows).drop(columns=["rapport"])
        st.dataframe(hist_df, use_container_width=True)
        with st.expander("Détail du dernier rapport d'importation"):
            st.json(history_rows[0]["rapport"] or {})


if __name__ == "__main__":
    main()
