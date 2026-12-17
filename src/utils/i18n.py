"""Socle léger d'internationalisation (français par défaut, extensible vers l'anglais)."""

SUPPORTED_LANGUAGES: tuple[str, ...] = ("fr", "en")

_TRANSLATIONS: dict[str, dict[str, str]] = {
    "fr": {
        "app.title": "StockGuard AI",
        "app.subtitle": "Gestion intelligente des stocks, prévision ML et optimisation budgétaire",
        "app.demo_badge": "Mode démonstration — Phase 1 (Architecture initialisée)",
        "app.sidebar_nav": "Navigation",
        "app.phase1_notice": (
            "L'architecture modulaire du projet est en place. "
            "La base de données MySQL et les fonctionnalités métier seront activées progressivement."
        ),
        "nav.dashboard": "Tableau de bord",
        "nav.import": "Importation des données",
        "nav.inventory": "Gestion des produits et stocks",
        "nav.forecasting": "Prévision de la demande",
        "nav.alerts": "Alertes de stock",
        "nav.replenishment": "Réapprovisionnement",
        "nav.optimization": "Optimisation budgétaire",
        "nav.simulation": "Simulation de scénarios",
        "nav.comparison": "Comparaison des stratégies",
        "nav.settings": "Paramètres",
    },
    "en": {
        "app.title": "StockGuard AI",
        "app.subtitle": "Intelligent inventory management, ML demand forecasting, and budget optimization",
        "app.demo_badge": "Demo mode — Phase 1 (Architecture initialized)",
        "app.sidebar_nav": "Navigation",
        "app.phase1_notice": (
            "The modular project architecture is ready. "
            "MySQL persistence and business features will be enabled step by step."
        ),
        "nav.dashboard": "Dashboard",
        "nav.import": "Data import",
        "nav.inventory": "Products & inventory",
        "nav.forecasting": "Demand forecasting",
        "nav.alerts": "Stock alerts",
        "nav.replenishment": "Replenishment",
        "nav.optimization": "Budget optimization",
        "nav.simulation": "Scenario simulation",
        "nav.comparison": "Strategy comparison",
        "nav.settings": "Settings",
    },
}


def translate(key: str, lang: str = "fr") -> str:
    """Retourne le libellé traduit pour `key`, avec repli vers le français puis la clé."""
    normalized_lang = lang if lang in SUPPORTED_LANGUAGES else "fr"
    catalog = _TRANSLATIONS.get(normalized_lang, _TRANSLATIONS["fr"])
    if key in catalog:
        return catalog[key]
    return _TRANSLATIONS["fr"].get(key, key)
