# StockGuard AI — Interface et expérience utilisateur

## Identité

Le bouclier protège un graphique de volumes et sa ligne de tendance. Les variantes SVG sont locales, sans requête à une bibliothèque de logos. Le logotype complet est utilisé sur le fond sombre de la barre latérale. Le pictogramme sert de favicon. Slogan français « Prévoir. Optimiser. Protéger. » et anglais « Predict. Optimize. Protect. ».

| Usage | Ressources |
|---|---|
| Fond clair | [Logo](../assets/branding/logo-light.svg) · [Icône](../assets/branding/icon-light.svg) |
| Fond sombre | [Logo](../assets/branding/logo-dark.svg) · [Icône](../assets/branding/icon-dark.svg) |
| Onglet | [Favicon](../assets/icons/favicon.svg) |

Le thème utilise le bleu marine #0F172A en navigation, le turquoise #14B8A6 pour les accents et un turquoise plus sombre pour les commandes sur fond clair. La surface #F8FAFC accueille des cartes blanches et des bordures fines. Les composants HTML emploient Inter si disponible avec repli Segoe UI et Arial. Les composants natifs gardent la police sans empattement de Streamlit.

## Architecture

- `app.py` appelle `src/ui/navigation.py`. Les douze entrées de `pages/` utilisent `st.Page`, `st.navigation` et `st.page_link`. Les sept groupes, les icônes Material et les clés de traduction sont réunis dans `language.py`. Une seule navigation visible.
- `.streamlit/config.toml` et `assets/styles/app.css` définissent les tokens de thème et les styles. `components.py` concentre les cartes, messages, titres, nombres, tableaux et exports CSV. Les contenus textuels interpolés dans le HTML sont échappés. Les pictogrammes sont fournis en images SVG locales encodées.
- `charts.py` configure Plotly. La série observée et la projection se distinguent par le tracé et la légende. Les risques sont nommés explicitement. Les cartes se replient sur plusieurs lignes. Les tableaux étendus défilent horizontalement dans leur propre zone.
- `dashboard.py`, `imports.py`, `forecast.py`, `inventory.py`, `optimization.py`, `simulation.py`, `explanation.py`, `comparison.py` et `admin.py` adaptent les services métier. Les algorithmes et les tables ont été conservés.
- Le catalogue de messages `catalog.py` complète le socle `src/utils/i18n.py`. Le français est la langue initiale. Le changement de langue met à jour la session avant la navigation. Les identifiants, noms importés et données des archives restent intacts. Certaines chaînes natives de Streamlit, colonnes techniques, messages bruts des journaux et exports peuvent conserver leur langue d’origine.

## Contexte et performances

La fabrique de sessions SQLAlchemy est la seule ressource partagée. Les objets de session SQL sont ouverts par page. Les ventes et projections mises en mémoire sont propres à la session, avec identifiant magasin, révision et paramètres du calcul. L’import et la génération de prévisions invalident le cache courant. Les modifications d’un autre processus nécessitent une actualisation manuelle. Les calculs longs sont déclenchés par bouton. Une modification de paramètre peut rendre le résultat précédent invisible jusqu’au prochain calcul.

La page 00 calcule les produits actifs et la valeur physique au coût d’achat. Une valorisation incomplète est indisponible. Les alertes de risque comprennent tous les niveaux évalués hors normal, y compris les passages sous sécurité. La demande et le service sans achat sont limités aux séries évaluables, dont le nombre est affiché. L’archive budgétaire est la dernière du même magasin, à date, horizon et exécutions F2 identiques. La compatibilité de ces clés ne certifie pas que les coûts ou stocks actuels sont identiques. Les cartes ne présentent pas de tendance inventée.

Les seuils temporaires de risque et de couverture agissent sur la vue générale et les analyses F3–F5. Les paramètres scientifiques F6–F9 ne sont pas recalibrés à partir de ces seuils. Les poids personnalisés D sont proposés sur F6/F7. Les pages F8/F9 indiquent les poids de référence. Les résolutions d’alertes utilisent les colonnes existantes avec filtre sur le magasin.

## Lancement local

Dans PowerShell, depuis la racine du dépôt disposant déjà des dépendances, des tables et du jeu de test préparé, ouvrir un terminal dédié.

```powershell
$env:DB_NAME = "stockguard_ai_test"
$env:STOCKGUARD_LOCAL_STORE = "DEMO-STORE-01"
.\.venv\Scripts\python.exe -B -m streamlit run app.py --server.address 127.0.0.1 --server.port 8599
```

Ouvrir [StockGuard AI local](http://127.0.0.1:8599). Pour vérifier un autre magasin de développement, remplacer le code par celui d’un magasin existant hors démo et relancer le serveur. Le contexte de session `store_id` est prioritaire. Un identifiant absent déclenche une erreur sans repli vers UCI. Il n’existe aucun sélecteur public de magasins. La variable locale ne constitue pas une authentification. Ne pas exposer le serveur au public.

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/test_phase9.py --mysql -q
.\.venv\Scripts\python.exe -B -m pytest --mysql -q
```

Les tests UI de phase 9 attendent la démo complète F2H à 30 jours de la phase 8 dans la base de test. Ils vérifient le contexte, les pages, les erreurs, les exports, l’import et les alertes dans une transaction externe annulée. La suite globale comporte également les anciens tests d’intégration qui actualisent la démo de test.

## Contrôle visuel

Captures réalisées avec Chrome sans interface graphique sur le serveur Streamlit local, données de démonstration de stockguard_ai_test. Les vues longues sont étendues verticalement à largeur constante après le contrôle des dimensions. Les écrans de travail vérifiés sont 1366 × 768, 1920 × 1080 et 900 × 900. Cette vérification ne constitue ni une certification WCAG ni une recette sur tablette tactile physique.

| Écran | Capture |
|---|---|
| Accueil | [Portable](screenshots/00-dashboard.png) · [Bureau](screenshots/dashboard-wide.png) · [Tablette](screenshots/dashboard-tablet.png) · [English](screenshots/dashboard-en.png) |
| Données | [Importation](screenshots/01-import.png) |
| Intelligence prédictive | [Prévision](screenshots/02-forecast.png) |
| Gestion des stocks | [Ruptures](screenshots/03-stockouts.png) · [Surstock](screenshots/04-overstock.png) · [Réapprovisionnement](screenshots/05-replenishment.png) |
| Aide à la décision | [Optimisation](screenshots/06-optimization.png) · [Simulation](screenshots/07-simulation.png) |
| Analyse et performance | [Explicabilité](screenshots/08-explanation.png) · [Comparaison](screenshots/09-comparison.png) |
| Administration | [Alertes](screenshots/10-alerts.png) · [Paramètres](screenshots/11-settings.png) |

Référence de démonstration UCI Online Retail II, 9 décembre 2011. Les captures illustrent des résultats conditionnels. Les champs opérationnels absents du jeu de données sont simulés. Voir [la provenance UCI](DATA_UCI_ONLINE_RETAIL_II.md), [le protocole scientifique](STRATEGY_COMPARISON.md) et [le guide commerçant](USER_GUIDE.md).
