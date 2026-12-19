"""Presentation vocabulary. Imported identifiers and product names bypass translation."""
import streamlit as st
from src.utils.i18n import translate
from .catalog import ENGLISH


def en():
    return st.session_state.get("language", "fr") == "en"


def t(key):
    if en() and key in ENGLISH:
        return ENGLISH[key]
    return translate(key, "en" if en() else "fr")


PAGES = ["nav.dashboard", "Importation & qualité", "nav.forecasting",
         "Risques de rupture", "Surstock", "nav.replenishment",
         "nav.optimization", "nav.simulation", "Explicabilité",
         "nav.comparison", "Centre d’alertes", "Paramètres du magasin"]
GROUPS = {0: "Vue d’ensemble", 1: "Données", 2: "Intelligence prédictive",
          3: "Gestion des stocks", 6: "Aide à la décision",
          8: "Analyse et performance", 10: "Administration"}
ICONS = "dashboard upload_file monitoring warning_amber inventory_2 local_shipping account_balance_wallet tune lightbulb compare_arrows notifications settings".split()
RISK = {"Critique": "Critical", "Élevé": "High", "Faible": "Low", "Normal": "Normal",
        "Indisponible": "Unavailable", "Sous le seuil": "Below threshold", "Fragile": "Unreliable",
        "Non évaluée": "Not assessed", "Réalisable": "Feasible", "Irréalisable": "Infeasible",
        "Budget nul": "Zero budget", "Aucun éligible": "No eligible item", "Plan A rejoué": "Plan A replayed",
        "Heuristique": "Heuristic", "Sans solution validée": "No validated solution"}
TYPES = dict(products="Produits", suppliers="Fournisseurs", inventory="Stocks",
             sales="Ventes", purchase_orders="Commandes en cours")
FIELDS = dict(window="Période", horizon="Horizon (j)", level="Niveau",
    cumul_servi="Cumul servi", cumul_demande="Demande cumulée",
    name="Produit", sku="SKU", risk="Risque", available="Disponible",
    empty="Épuisement", lost="Non satisfaite", incoming="Réceptions",
    lead="Délai (j)", safety="Sécurité", coverage="Couverture (j)",
    excess="Excédent", capital="Capital excédentaire", target="Cible",
    supplier="Fournisseur", priority="Priorité", order="Commande",
    arrival="Réception", need="Besoin F5", qty="Quantité", cost="Coût",
    reason="Justification", reliability="Fiabilité", model="Modèle",
    margin="Marge", revenue="Chiffre d’affaires", demand="Demande", sales="Servie",
    spent="Dépensé", remaining="Solde", service="Service (%)",
    budget="Budget", selected="Sélection", final="Stock final", below="Sous sécurité",
    low="Sous sécurité au moins une fois", surplus="Surstock",
    status="Statut", origin="Référence", policy="Méthode", feasible="Réalisable",
    seconds="Durée (s)", use="Utilisation (%)", date="Date", initial="Initial",
    missing="Non financé", purchase="Coût unitaire", price="Prix",
    before_lost="Pertes avant", reserved="Réservé", pack="Lot",
    capacity="Capacité", projected="Excédent final", order_qty="Quantité proposée",
    order_date="Commander le", rop="Point de commande", order_target="Cible à réception",
    surplus_risk="Risque de surstock", delay="Jours avant rupture",
    position="Position", total_value="Valeur totale", zero_demand="Demande nulle",
    wape="WAPE (%)", mae="MAE", rmse="RMSE", run="Exécution", forecast="Prévision",
    minimum="Minimum", maximum="Maximum", threshold="Minimum panier", upper="Plafond",
    recoverable="Récupérable", unit_margin="Marge unitaire", simulated="Simulé",
    shortage="Réf. avec pertes", short_days="Jours-produit", outage_days="Jours de pertes",
    inventory_value="Valeur finale", recommended="Besoin", unknown="Indéterminé",
    required="Coût F5", late="Hors horizon", current_excess="Excédent actuel",
    current_capital="Capital actuel", situation="Situation", applicable="Applicable",
    basket_min="Minimum panier", source_f2="Source F2", decision_rule="Règle")


def label(k):
    return t(FIELDS.get(k, k.replace("_", " ").capitalize()))


def level(x):
    return RISK.get(x, x) if en() else x
