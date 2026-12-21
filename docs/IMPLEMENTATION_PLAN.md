# Plan d'implémentation — StockGuard AI

## Feuille de route en 11 phases

| Phase | Périmètre | Livrables clés | Critère de validation |
|---|---|---|---|
| **Phase 1** | Architecture, structure et documentation | Arborescence, `.env.example`, `.streamlit/config.toml`, `docs/`, `PROGRESS.md`, tests socle | `pytest` Phase 1 vert, GitHub à jour |
| **Phase 2** | Base de données MySQL et connexion | Scripts SQL `sql/`, modèles SQLAlchemy, pool PyMySQL, seed magasin démo | Connexion MySQL OK, CRUD & contraintes testés |
| **Phase 3** | Dataset UCI Online Retail II & Import (**F1**) | Script téléchargement/nettoyage, modèles CSV vides, pipeline import CSV/Excel | Tests nettoyage, validation colonnes & import MySQL |
| **Phase 4** | Machine Learning & Évaluation (**F2**) | Features sans fuite, Random Forest + baselines, prévision récursive 7/14/30j, MAE/RMSE/WAPE | Tests absence de fuite & sélection meilleur modèle |
| **Phase 5** | Ruptures, Surstock & Réappro (**F3, F4, F5**) | Projection stock, détection ruptures/surstock, point de commande & stock de sécurité | Tests cas limites (stock nul, demande nulle, commandes en cours) |
| **Phase 6** | Optimisation budgétaire (**F6**) | Modèle MILP PuLP 4.3.1 + HiGHS, 4 stratégies dont équilibrée normalisée | Tests intégralité, budget nul, problèmes irréalisables |
| **Phase 7** | Simulateur de scénarios (**F7**) | Moteur what-if (demande, délai, budget, coûts combinés) avec recalcul complet | Tests comparatifs scénario initial vs simulé |
| **Phase 8** | Explication & Comparaison (**F8, F9**) | Explications déterministes (sélectionnés & non sélectionnés) + benchmark 3 stratégies | Tests cohérence explications & métriques hors-échantillon |
| **Phase 9** | Migration React et FastAPI | 12 routes, ECharts, distinction démo et magasin, thèmes clair et sombre, FR/EN | Parcours bout-en-bout fonctionnel sans erreur |
| **Phase 10** | Authentification & Sécurité | Inscription/connexion, Argon2, sessions, isolation stricte par `store_id` | Tests sécurité, autorisations & isolation |
| **Phase 11** | Documentation finale & Hackathon | Guide utilisateur, jeu de démo reproductible, support présentation | Suite de tests complète verte, dépôt finalisé |

## Garde-fous techniques et scientifiques

1. **Aucune fuite de données** : découpage strictement chronologique ; les variables retardées (`lag_*`, `rolling_*`) sont construites uniquement avec des observations antérieures à la date prédite, et les prévisions multi-jours sont produites de façon récursive.
2. **Sélection honnête du modèle** : Random Forest est comparé aux baselines simples (moyenne mobile, prévision naïve saisonnière) sur MAE, RMSE et WAPE ; la meilleure méthode mesurée est retenue.
3. **Limites des ventes historiques** : les ventes historiques sous-estiment la demande réelle lorsqu'il y a eu rupture de stock (demande censurée). Ce biais est documenté.
4. **Optimisation réaliste** : les quantités commandées au-delà du besoin vendable sur l'horizon étudié ne doivent pas être valorisées comme du chiffre d'affaires/marge réalisé.
5. **Explications déterministes** : chaque recommandation ou rejet d'un produit par l'optimiseur est justifié par les valeurs numériques exactes issues des calculs, jamais par un LLM.

## Critères de clôture F2 révisés

- [x] Sélection sur validation, test final indépendant et comparaison équitable des trois modèles.
- [x] Fenêtres calendaires, conservation des exceptions, gestion des séries courtes et scores par horizon.
- [x] Test des parcours Streamlit sur données éphémères, consultation de MySQL et contrôle des volumes de démonstration.
- [x] Évaluation reproductible sur le sous-ensemble UCI et publication des limites dans PROGRESS.md.
- [x] Valider les sept tests d’intégration avec `python -m pytest --mysql -v` sur stockguard_ai_test uniquement.
- [x] Contrôler les empreintes de la base principale, le diff et les secrets avant publication.

## Validation de la phase 5

- [x] Projection des stocks avec réceptions datées et ventes perdues séparées.
- [x] F3, F4, F5 avec paramètres, contraintes, avertissements et CSV.
- [x] Journal MySQL sans migration et isolation par magasin.
- [x] Contrôle sur 35 produits, tests de non-régression et essais Streamlit.

La phase 6 reste à autoriser séparément.

## Validation F6

- [x] MILP en lots entiers, budget strict, paniers datés et réceptions sans rétroactivité.
- [x] Quatre stratégies, réserve souple facultative, départage et validation indépendante.
- [x] Énumération exhaustive, tests MySQL isolés, interface, export et historique.
- [x] Expérience à quatre budgets sur 35 références. Voir [OPTIMIZATION_MODEL.md](OPTIMIZATION_MODEL.md).

Le simulateur F7 reste en attente d’autorisation.

## Validation F7

- [x] Six types de scénario sur état immuable, périmètres et fenêtres de demande.
- [x] Rejeu du plan initial, contrôle de faisabilité et réoptimisation avec les moteurs existants.
- [x] Sensibilités, recommandations, export et historique isolé.
- [x] Sept expériences et vingt niveaux de sensibilité sur les 35 produits de démo.

## Validation F8 et F9

- [x] Explications simples et techniques, quatre contrefactuels et exports.
- [x] Trois politiques, contrôle H, quatre budgets et choc de demande commun.
- [x] Backtesting chronologique sur deux fenêtres, résultats et limites publiés.
- [x] Parcours indépendant d’UCI et contrôles Streamlit, 153 tests réussis.

## Validation historique de la phase 9 avant migration

- [x] Tableau de bord, F1 à F9, centre d’alertes et paramètres de session.
- [x] Navigation par groupes, identité vectorielle, traduction française et anglaise.
- [x] Démonstration isolée, accueil de magasin vide, cache invalidé et erreurs contrôlées.
- [x] Contrôles AppTest et Chrome sur trois dimensions, [captures](UI_UX_DESIGN.md) et [guide](USER_GUIDE.md).

## Phase 9.4 · Parcours métier sur React

- [x] A. Catalogue, imports confirmés, prévisions et comparaison sur validation.
- [x] B. Trajectoires, risques, capital immobilisé et calendrier des achats.
- [x] C. Allocation, explications et évaluation comparative. Vérification de F7, de son périmètre et de ses archives.
- [x] D. Alertes du magasin et préférences locales validées.
- [x] Vérification sur la démo de test et dans un magasin temporaire hors démo. Voir le [protocole de validation](REACT_MIGRATION.md).

La phase 10 requiert une autorisation distincte.
