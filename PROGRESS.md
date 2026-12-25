# Suivi de progression — StockGuard AI

## Phase 10 · Espace commerçant et préparation au déploiement

**Version locale vérifiée. Mise en ligne en attente d’un compte d’hébergement HTTPS et d’un schéma MySQL persistant dédié.** Sauvegarde préalable dans le tag `backup/pre-commercial-a8efd0a`. Travail sur `codex/react-migration`.

- Authentification Argon2id, expiration et révocation des sessions, limitation des tentatives, contrôles d’origine et isolation des magasins sur les opérations, archives et exports.
- Parcours bilingue avec import après chaque connexion, cinq modèles localisés, aperçu, confirmation, reprise et analyse. Tableau de bord à quatre indicateurs, neuf fonctions métier, alertes, préférences et montants dans la devise du magasin.
- Recette sur stockguard_ai_test. 194 tests Python et MySQL réussis, huit tests frontend réussis, compilation TypeScript/Vite et contrôle HTTPS simulé réussis. Avertissements sur le client HTTP de Starlette et la taille du module graphique chargé à la demande. L’empreinte des 12 tables métier est identique avant et après les tests. Les tables de sessions et de tentatives sont vides à la fin de la recette.
- Chrome avec profil temporaire et données synthétiques. Trois produits, 420 ventes, un fournisseur, un inventaire et une commande. Deux thèmes, deux langues, trois largeurs. Aucun débordement de page ni erreur critique relevés sur les écrans contrôlés. [Captures](merchant/).
- Le compte de test est annulé en fin de parcours. La conservation des données au changement de session a été vérifiée dans la transaction. La recette hébergée après redémarrage, la construction Docker et le contrôle du lien public en navigation privée restent à faire. Les achats habituels ne sont pas reconstitués à partir de seules commandes en cours.

Les phases ci-dessous sont conservées pour la traçabilité. Pour les instructions actuelles, consulter le [README](README.md).

## Phase 9.5 — Confirmation et persistance des imports

Les fichiers valides restaient en aperçu car la démo UCI est protégée et le serveur ne proposait aucune destination d’écriture séparée. Sur la base de test, la confirmation cible désormais un magasin hors démo réservé à l’installation locale. Les cinq types de fichiers suivent le même parcours avec validation des références, confirmation explicite, bilan et actualisation du catalogue. Voir le [guide React et FastAPI](docs/REACT_MIGRATION.md).

Les contrôles Chrome ont enregistré cinq fournisseurs, un produit, une vente, un inventaire et une commande dans un magasin de contrôle distinct. Dix confirmations, dont cinq réimports, donnent neuf lignes métier et dix entrées de journal. Les identifiants ont été revérifiés avec des connexions MySQL indépendantes et les catalogues relus après actualisation. L’aperçu et l’annulation n’ont rien écrit. Les empreintes UCI de la base de test sont inchangées.

187 tests Python et huit tests Node réussis. TypeScript, build Vite, contrôle Chrome de l’import jusqu’à F7 et vérification du proxy local réussis. Aucun changement du schéma, des moteurs scientifiques ni de la configuration .env. L’espace local ne fournit pas d’authentification. La phase 10 reste en attente.

## Phase 9.4 — Interfaces métier React

### Bloc A — connect catalogue imports and demand forecasts

Sept onglets F1, validation avant confirmation, démo limitée aux aperçus des fichiers personnels. Prévisions F2 par SKU ou catalogue avec historique et export. Classement après entraînement ou reconstitution F8 vérifiée à la demande. Stock disponible exposé par FastAPI. Build et 30 tests ciblés réussis. Chrome a vérifié les deux langues et thèmes, les collections, les téléchargements et les erreurs d’import sur la base dédiée.

### Bloc B — project stock risks, excess capital and purchasing timelines

La matrice F3, le classement F4 et le calendrier F5 utilisent les trajectoires Python, avec seuils et export des lignes filtrées. Une échéance urgente correspond à la date de référence du magasin. Les totaux du portefeuille sont calculés dans la couche application. Les alertes exigent une confirmation. Build, 48 tests ciblés et parcours Chrome réussis aux trois largeurs avec détails et exports.

### Bloc C — connect budget allocation, explanations and policy comparisons

F6 distingue le statut HiGHS, le plan, ses exclusions et son archive. F8 explique le SKU et teste une variation. F9 présente les politiques P1, P2, P3 et H sur des fenêtres communes avec écarts calculés en Python. Archivage et export F7 raccordés. Build, 124 tests ciblés et parcours Chrome réussis, y compris les archives F6 et F7 et les téléchargements JSON.

### Bloc D — activate the alert log and store-specific preferences

Les douze liens sont actifs. Journal, filtres, cloche, détail et résolution sur confirmation. Les niveaux correspondent au moteur, dont Faible et non Modéré. Les préférences métier validées par FastAPI sont conservées dans le navigateur avec une clé propre à la base et au magasin. Build et 32 tests API réussis. Chrome a vérifié le journal, la résolution, les deux langues et thèmes et la persistance après rechargement sur la base de test.

### Bilan de validation 9.4

Les quatre blocs sont intégrés sur `codex/react-migration` à partir de `f061574`. Le [guide local](docs/REACT_MIGRATION.md) décrit les douze routes, les contrats et les commandes de démarrage. Le pilote historique reste accessible par le tag `backup/streamlit-pre-react`. Pas de fusion ni de démarrage de la phase 10.

- 185 tests Python réussis avec MySQL de test et SQLite. Sept tests Node réussis. TypeScript et build Vite réussis. Avertissements de dépréciation du client HTTP de test Starlette et de taille du module ECharts différé. Aucune dépendance ajoutée.
- Chrome sur le build isolé et FastAPI. Dix pages contrôlées en français et en anglais avec les deux thèmes, en 1366 × 768, plus 1920 × 1080 et 390 × 844 en anglais clair. Vérification des téléchargements, décisions, historiques, erreurs d’import, changements de thème sans requête métier, alertes et préférences. Le parcours existant du tableau de bord et du simulateur a été rejoué sur le serveur de test isolé, y compris perte de connexion et reprise.
- Dans un magasin temporaire hors démo, le pilote Chrome importe un produit de test, 140 jours de ventes et un comptage daté. Il lance un entraînement avec 51 lignes de prévision, ouvre le calendrier F5 et exécute F7 sur la catégorie importée. Les artefacts du test sont temporaires. La date de comptage facultative utilise le champ existant. Les contrôles F7 rendent accessibles les périmètres et les deux types de retard.
- Les 12 empreintes des tables principales sont inchangées. L’empreinte agrégée SHA-256 tronquée sur les lignes triées par identifiant est `c124233269a69fca876c` avant et après. Les 19 630 ventes des 35 produits concordent avec le Parquet UCI. Seule la base de test reçoit les écritures des essais MySQL.
- Mesure locale entre le commit initial et la livraison. Fichiers suivis de code Python, TypeScript et TSX, JavaScript et MJS, CSS, HTML, SVG et SQL, fins de ligne LF, lignes non vides y compris commentaires. Python passe de 7 471 sur 9 166 lignes (81,51 %) à 7 835 sur 10 555 (74,23 %). TypeScript et TSX passent de 10,39 % à 17,81 %. Hors répertoires de tests et pilotes Chrome, Python passe de 76,73 % à 67,09 %. En octets avec tests, Python passe de 78,24 % à 66,70 %. Le seuil de 90 % n’est pas atteint. Le calcul scientifique reste en Python.

## Phase 9.3 — Industrial Intelligence

Le [guide de conception et de validation](docs/INDUSTRIAL_INTELLIGENCE.md) présente les deux routes React, les huit visualisations, les sept scénarios, les limites scientifiques et la spécification des dix autres pages. La branche et le tag de sauvegarde ont été publiés avant les changements. Les moteurs Python, le schéma et la configuration MySQL restent inchangés. Pas de phase 10.

181 tests Python, dont les 177 existants, et sept tests Node réussis. Chrome a vérifié la démo en français et anglais, le chargement, les filtres, le scénario E6, la sensibilité, la comparaison et la récupération après coupure. Le build signale la taille du module ECharts différé. Le client est réservé à un usage local. Les pages supplémentaires attendent validation.

### Part des langages

Comparaison au point d’entrée `d2d60bd`. Les lignes non vides et les octets UTF-8 avec fins de ligne LF sont comptés dans les sources suivies Python, SQL, TS, TSX, JS, MJS, JSX, HTML, CSS et SVG. Documentation, PNG, JSON, dépendances, données et builds exclus. Le périmètre hors tests retire aussi `scripts/check_react.py`. TypeScript inclut TSX.

| Mesure | Python avant | Python 9.3 | TypeScript avant | TypeScript 9.3 |
|---|---:|---:|---:|---:|
| Lignes avec tests | 94,31 % | 82,75 % | 1,55 % | 9,68 % |
| Lignes hors tests | 92,99 % | 78,43 % | 2,03 % | 12,61 % |
| Octets avec tests | 94,33 % | 79,31 % | 1,26 % | 12,45 % |
| Octets hors tests | 93,06 % | 74,30 % | 1,65 % | 16,03 % |

**Le seuil de 90 % de Python n’est plus atteint.** Sur 8 944 lignes, 7 401 relèvent de Python, 866 de TypeScript, 323 de CSS, 277 de SQL, 62 de MJS, 10 de HTML et 5 de SVG. Les algorithmes restent en Python. Cette mesure locale diffère des statistiques de GitHub.

## Historique de migration React et FastAPI avant 9.3

La sauvegarde `backup/streamlit-pre-react` (5052d7c) conserve le pilote historique. Les sections antérieures décrivent les étapes historiques. Les instructions actives figurent dans le [guide de migration](docs/REACT_MIGRATION.md).

Le client React se limitait alors au diagnostic. Les moteurs F1 à F9 sont disponibles via 31 opérations sur 27 chemins OpenAPI. Le build TypeScript/Vite et deux appels de santé depuis Chrome vers FastAPI et MySQL de test ont réussi. Les 177 tests passent en bloquant les imports Streamlit et Plotly. Starlette avertit que le transport HTTPX actuel du client de test sera à remplacer. Les empreintes des 12 tables principales n'ont pas changé et les ventes concordent avec le Parquet UCI.

Mesure par extension sur les sources Python, SQL, CSS, SVG, HTML, JS, TS et TSX suivies. Les fichiers de verrouillage, dépendances, configurations JSON, documentation, données et builds générés sont exclus. Le code embarqué reste attribué au fichier hôte.

| Python | Sauvegarde | Migration |
|---|---:|---:|
| Lignes non vides, tests inclus | 94,76 % | 94,94 % |
| Lignes non vides hors tests | 93,40 % | 93,39 % |
| Octets hors tests, fins de ligne LF | 91,94 % | 93,34 % |

À code Python constant hors tests, 217 lignes supplémentaires dans les autres langages suffiraient à passer sous 90 %. Refaire la mesure lors de la réalisation des écrans. Aucun déploiement public, aucune authentification et aucune fusion dans main à ce stade.

## État des phases

| Phase | Description | Statut |
|---|---|---|
| Phase 0 | Vérification environnement, Git/GitHub, `.venv` et PuLP 4.3.1 + HiGHS | Terminée |
| Phase 1 | Architecture, structure des dossiers, configuration socle et documentation technique | Terminée |
| Phase 2 | Base de données MySQL (`stockguard_ai`) et connexion SQLAlchemy / PyMySQL | Terminée |
| Phase 3 | Dataset UCI Online Retail II, nettoyage et importation (**F1**) | Terminée |
| Phase 4 | Prévision de la demande ML & évaluation (**F2**) | Terminée |
| Phase 5 | Ruptures, surstock et réapprovisionnement (**F3, F4, F5**) | Terminée |
| Phase 6 | Optimisation budgétaire PuLP / HiGHS (**F6**) | Terminée |
| Phase 7 | Simulateur de scénarios (**F7**) | Terminée |
| Phase 8 | Explication des décisions et comparaison des stratégies (**F8, F9**) | Terminée |
| Phase 9 | Interface Streamlit bilingue (12 pages) et intégration | Terminée |
| Phase 10 | Authentification Argon2, sessions et isolation multi-magasins | À faire |
| Phase 11 | Documentation finale, démonstration et préparation hackathon | À faire |

---

## Journal des décisions techniques

### Phase 0 — Environnement (2026-12-17)
- **Python 3.15.2** et environnement virtuel `.venv` validés.
- **PuLP 4.3.1 + HiGHS (`highspy 1.16.1`)** : PuLP 4.x ne contient pas de solveur par défaut sans extra. HiGHS a été installé et validé en LP et ILP avec `prob.add_variable(...)`, `prob.solve(pulp.HiGHS(msg=False))` et `LpSolveStatus`.

### Phase 1 — Architecture et documentation (2026-12-17)
- Création de l'arborescence complète (`app.py`, `pages/`, `src/*`, `data/*`, `models/`, `scripts/`, `sql/`, `tests/`, `docs/`, `.streamlit/`).
- Ajout de [.env.example](file:///c:/Users/pc/Documents/StockGuard-AI/.env.example), [.streamlit/config.toml](file:///c:/Users/pc/Documents/StockGuard-AI/.streamlit/config.toml), `src/utils/config.py` et `src/utils/i18n.py` (`fr` par défaut, socle `en` prêt).
- Ajustement de [.gitignore](file:///c:/Users/pc/Documents/StockGuard-AI/.gitignore) pour conserver les dossiers vides via `.gitkeep` tout en continuant d'exclure les fichiers de données et modèles entraînés.
- Rédaction de l'architecture ([docs/ARCHITECTURE.md](file:///c:/Users/pc/Documents/StockGuard-AI/docs/ARCHITECTURE.md)), du modèle relationnel à 12 entités ([docs/DATABASE_DESIGN.md](file:///c:/Users/pc/Documents/StockGuard-AI/docs/DATABASE_DESIGN.md)), du plan d'implémentation ([docs/IMPLEMENTATION_PLAN.md](file:///c:/Users/pc/Documents/StockGuard-AI/docs/IMPLEMENTATION_PLAN.md)) et du positionnement ([docs/POSITIONING.md](file:///c:/Users/pc/Documents/StockGuard-AI/docs/POSITIONING.md)).

### Phase 2 — Base de données MySQL et connexion (2026-12-17)
- Création des scripts SQL idempotents dans `sql/` (`01_create_database.sql`, `02_create_tables.sql`, `03_seed_demo_store.sql`).
- Implémentation des 12 modèles ORM SQLAlchemy 2.x (`src/database/models.py`), de la connexion PyMySQL sécurisée par `URL.create` (`src/database/connection.py`) et du dépôt cloisonné par `store_id` (`src/database/repository.py`).
- Correction de `get_database_config` (`src/utils/config.py`) avec `dotenv_values` afin de ne jamais muter `os.environ` lors du chargement d'un `.env` de test.
- Configuration locale via utilisateur dédié `stockguard_user` et `.env` (exclu de Git), création des 12 tables (21 FK, 37 `CHECK`, 35 index) et du magasin démo `DEMO-STORE-01`.
- Validation complète par 13 tests `pytest` (Phases 1 et 2 : connexion réelle, schéma, CRUD, isolation multi-magasins, réexécution idempotente).

### Phase 3 — Dataset UCI Online Retail II & Importation intelligente F1 (2026-12-17)
- Script reproductible de téléchargement ([scripts/download_uci_dataset.py](file:///c:/Users/pc/Documents/StockGuard-AI/scripts/download_uci_dataset.py)) vers `data/raw/` (exclu de Git).
- Pipeline EDA, nettoyage et agrégation ([src/preprocessing/uci_pipeline.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/preprocessing/uci_pipeline.py), [scripts/prepare_uci_data.py](file:///c:/Users/pc/Documents/StockGuard-AI/scripts/prepare_uci_data.py)) : 1 067 371 lignes brutes → 1 003 342 ventes valides (4 726 produits, 529 862 lignes produit-jour), distinction jours ouverts sans vente (604 jours) vs jours fermés (135 jours).
- Sous-ensemble démonstration de 35 produits (19 630 lignes de ventes réelles) + paramètres simulés (`is_demo_generated=True`) générés de façon reproductible et chargés dans `DEMO-STORE-01`.
- Importateur intelligent F1 ([src/preprocessing/importer.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/preprocessing/importer.py), [src/preprocessing/templates.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/preprocessing/templates.py)) : 5 modèles CSV vides dans `data/templates/`, lecture CSV/Excel, validation, détection d'erreurs/doublons, upsert transactionnel isolé par `store_id`.
- Page Streamlit fonctionnelle [pages/01_Importation_des_donnees.py](file:///c:/Users/pc/Documents/StockGuard-AI/pages/01_Importation_des_donnees.py).
- Validation complète par 19 tests `pytest` (Phases 1, 2 et 3).
- **Tests manuels F1 validés dans Streamlit (2026-12-18)** : téléchargement des modèles CSV, chargement du jeu démo UCI, validation et réimportation des produits (`Import #22 enregistré : 0 insertion(s), 3 mise(s) à jour, 0 ligne(s) rejetée(s)`). Vérification MySQL effectuée : aucun doublon sur `TEST-P001`, `TEST-P002`, `TEST-P003`, suppression propre de ces 3 produits fictifs et intégrité confirmée des 35 produits UCI (`19 630` lignes de ventes, `3` fournisseurs, `35` stocks, `7` commandes).

### Version historique de la phase 4 — Machine Learning & Évaluation F2 (2026-12-18)
- Métriques d'évaluation ([src/evaluation/metrics.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/evaluation/metrics.py)) : `MAE`, `RMSE` et `WAPE` (retourne `None` lorsque la demande réelle cumulée est nulle).
- Ingénierie de variables causales sans fuite ([src/forecasting/features.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/forecasting/features.py)) : variables calendaires/cycliques (`day_of_week`, `month`, `sin`/`cos`), retards (`lag_1`..`lag_28`), moyennes mobiles décalées (`rolling_mean_7/14/28`, `rolling_std_7`), tendance et détection des jours de fermeture récurrents (ex. samedis dans UCI).
- Modèles et sélection chronologique ([src/forecasting/models.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/forecasting/models.py), [src/forecasting/service.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/forecasting/service.py)) : comparaison récursive de `RandomForestRegressor` vs moyenne mobile (7 j) et naïve saisonnière sur fenêtre chronologique hors-échantillon ; sélection honnête par plus faible `RMSE`/`MAE`.
- Résultats réels mesurés sur les 35 produits démo UCI (fenêtre test 30 j) : **19 produits** retenus avec `random_forest`, **15** avec `moving_average` et **1** avec `seasonal_naive`.
- Page Streamlit [pages/02_Prevision_de_la_demande.py](file:///c:/Users/pc/Documents/StockGuard-AI/pages/02_Prevision_de_la_demande.py) avec graphiques Plotly interactifs (historique, test, prévisions 7/14/30 j) et sauvegarde dans MySQL (`forecasts`).
- Validation complète par 24 tests `pytest` (Phases 1 à 4).

### Reprise F2 du 19 décembre 2026

Le protocole ci-dessous remplace les résultats historiques 19/15/1 et la validation de 24 tests mentionnés plus haut. F1 accepte CSV et XLSX. F2 conserve les trois modèles. Les fenêtres de validation et test couvrent chacune 30 jours calendaires. Le modèle retenu pour chaque produit minimise la RMSE de validation, puis la MAE, puis la complexité. Sur 35 références de démo, 19 moyennes mobiles, 13 Random Forest et 3 naïves saisonnières. Calcul en mémoire en 191,79 s hors lecture du Parquet, avec `python -m scripts.evaluate_phase4`.

| Fenêtre | Jours depuis l’origine | Observations produit-jour | MAE | RMSE | WAPE |
|---|---:|---:|---:|---:|---:|
| Validation | 7 | 210 | 44,65 | 73,17 | 82,18 % |
| Validation | 14 | 420 | 46,86 | 75,10 | 96,36 % |
| Validation entière | 30 | 910 | 56,83 | 130,98 | 93,48 % |
| Test | 7 | 210 | 67,72 | 137,94 | 74,67 % |
| Test | 14 | 420 | 63,14 | 118,92 | 78,45 % |
| Test entier | 30 | 910 | 62,28 | 135,30 | 85,01 % |

Scores regroupés sur les couples produit-date observés, avec les prédictions non arrondies. La validation sert à choisir le modèle. Le test évalue ce choix sur une seule période. La forte erreur sur les volumes limite l’usage opérationnel. Les références de démonstration ont été choisies sur la période complète, donc ces résultats ne permettent pas de généraliser à tous les commerces.

42 tests réussis en 94,29 s, dont 35 locaux et 7 sur stockguard_ai_test. Serveur Streamlit local HTTP 200 et pages chargées via AppTest. Parcours individuel et global contrôlés sur SQLite en mémoire. Une exécution individuelle via Streamlit sur MySQL de test a produit 51 lignes avec trois jeux de scores distincts. Les empreintes des 12 tables principales sont identiques avant et après les essais. Les 19 630 ventes concordent avec le Parquet démo et les 1 836 anciennes prévisions sont conservées.

### Phase 5 — 19 décembre 2026

Projection, rupture estimée, surstock et recommandations sans budget dans `src/inventory/`. Trois pages Streamlit avec filtres, projections, indicateurs et export CSV. Les tests d’intégration ont utilisé uniquement stockguard_ai_test. Les empreintes des 12 tables principales concordent avec la fin de phase 4.

Résultats de la démo sur 35 produits sélectionnés, référence du 9 décembre 2011, exécution de test F2H-5BC9AA4F8F (1 785 lignes). Les ventes UCI sont observées, les paramètres physiques et financiers sont simulés. Les horizons sont alternatifs et ne doivent pas être additionnés.

| Jours | Épuisements | Sous sécurité | Unités non satisfaites | Produits excédentaires | Capital excédentaire | Produits à commander | Unités proposées | Quantités inconnues |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 7 | 7 | 10 | 631,44 | 8 | 23 424,70 | 2 | 394 | 23 |
| 14 | 11 | 12 | 3 819,28 | 9 | 22 126,96 | 12 | 5 166 | 0 |
| 30 | 16 | 18 | 16 641,02 | 9 | 22 723,98 | 18 | 8 656 | 0 |

À 30 jours, 10 commandes proposées dès la référence. Le stock physique vaut 66 581,05 unités monétaires simulées, dont 17 735 unités de produit excédentaires. 34 références atteignent le seuil WAPE de 50 %. Le calcul illustre la méthode sans mesurer la performance en exploitation.

60 tests réussis dont les 42 préexistants. Contrôles AppTest des trois pages sur les 35 produits. Enregistrement de 45 alertes à 30 jours, puis 0 ajout lors de la répétition. Aucun ordre fournisseur créé.

### Phase 6 — 19 décembre 2026

F6 utilise PuLP 4.3.1 et HiGHS 1.16.1. Les quatre objectifs sont la marge, le volume servi, la priorité et le compromis normalisé. Le départage minimise les achats. La page Streamlit comporte une comparaison sans achat, trois graphiques, les contraintes par produit, le CSV et la sauvegarde explicite des plans. Aucune commande créée.

La [note scientifique](docs/OPTIMIZATION_MODEL.md) détaille l’évaluation. Sur 35 produits à 30 jours, F5 brut 7 260,73 et éligible 6 718,37 après minima par fournisseur et date. Les 16 calculs ont abouti à deux passes optimales. À budget complet, 7 639 unités, dépense 6 591,51, marge estimée 33 097,15 et demande non satisfaite 9 002,93. Les montants sont simulés et le WAPE global élevé limite leur portée.

87 tests réussis en 107,32 secondes, dont les 60 précédents. Parcours Streamlit contrôlé par AppTest avec sauvegarde et relecture de 35 lignes dans la base dédiée. Empreintes des 12 tables principales inchangées. Phase 7 en attente.

### Phase 7 — 19 décembre 2026

Simulateur F7 à six types de scénario, trois situations et quatre stratégies F6. L’état initial est immuable. Les essais sur les 35 produits de stockguard_ai_test ont utilisé la série F2H-5BC9AA4F8F à 30 jours, un budget de 3 500 et les poids 40/35/25. Les sept expériences et vingt niveaux de sensibilité sont documentés dans [SIMULATION_MODEL.md](docs/SIMULATION_MODEL.md). Durée totale observée 16,056 s. B dépasse le budget dans E4, E5 et E6. En crise combinée C utilise 2 799,93 sur 2 800 et sert 69,59 % de la demande projetée. Ces résultats restent conditionnels au WAPE élevé de F2.

121 tests réussis dont 34 nouveaux. Le parcours Streamlit de crise combinée avec sensibilité au budget a permis de sauvegarder puis de relire les 35 lignes de détail par situation et de réinitialiser les paramètres. Empreintes des onze tables de test hors simulations inchangées lors de ce parcours et des expériences F7. Intégrité des douze tables principales vérifiée. Phase 8 validée ensuite.

### Phase 8 — 19 décembre 2026

F8 et F9 livrées avec les pages 08 et 09, exports, [méthodes F8](docs/EXPLAINABILITY_MODEL.md) et [expériences F9](docs/STRATEGY_COMPARISON.md). 40 plans réalisables sur 35 produits, dont dix résolutions P3 optimales. Service projeté normal à 3 500 de 82,63 % pour P3 contre 81,74 % pour P2. Sur les deux fenêtres historiques P3 reste en dessous puis à égalité avec P2.

153 tests réussis en 134,95 s, dont 32 nouveaux. Parcours F1 à F9 sans UCI dans une transaction de test annulée, références récente et sans historique incluses. Pages vérifiées avec AppTest. Aucun changement de schéma. Phase 9 en attente d’autorisation.

### Phase 9 — 19 décembre 2026

Interface FR/EN réunissant le tableau de bord, les neuf fonctionnalités, le centre d’alertes et les paramètres. Les composants et le catalogue sont dans src/ui. Aucun changement d’algorithme ou de schéma. Le magasin local est distinct de la démo UCI, qui autorise uniquement la prévisualisation des imports personnels. Les deux parcours d’écriture F1 et F2 libèrent la transaction de lecture avant d’appeler leur service.

173 tests réussis en 160,12 s dont 20 nouveaux. Chrome a affiché les douze pages sur la base dédiée. Contrôles de largeur à 1366, 1920 et 900 pixels. Le parcours de crise combinée reproduit le service de 69,59 % et la dépense de 2 799,93 pour le plan adapté. La comparaison normale à 3 500 affiche 80,17 %, 81,74 %, 82,63 % et 81,74 % pour P1, P2, P3 et H. Les limites du backtesting et le WAPE UCI de 85,01 % restent applicables.

[Guide commerçant](docs/USER_GUIDE.md) · [Choix d’interface et 15 captures](docs/UI_UX_DESIGN.md). Phase 10 en attente d’autorisation.
