# Migration locale React et FastAPI

Cette branche expose une API fonctionnelle, un tableau de bord et un simulateur. Voir la [conception, les captures et la validation Chrome](INDUSTRIAL_INTELLIGENCE.md). Les illustrations, les descriptions Streamlit du guide utilisateur et les comptes rendus des phases 1 à 9 représentent la version historique. Le tag publié `backup/streamlit-pre-react` conserve également les travaux du pilote. Pour les inspecter sans changer de branche, utiliser `git show backup/streamlit-pre-react:app.py`. Pour repartir du point de sauvegarde sur une autre branche une fois le répertoire propre, utiliser `git switch -c codex/restore-pilot backup/streamlit-pre-react` et les dépendances Python de cette version dans un environnement distinct.

## Démarrage

Prérequis de la machine validée, Python 3.15 avec .venv, Node 26 et npm 11. En cas d'installation neuve seulement, exécuter `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` et `npm.cmd --prefix frontend ci`. La configuration locale MySQL doit exister. Ne pas recréer les tables d'une base existante.

Depuis la racine, dans un premier terminal PowerShell pour la démo de test préparée

```powershell
$env:DB_NAME = "stockguard_ai_test"
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Dans un deuxième terminal à la racine

```powershell
npm.cmd --prefix frontend run dev
```

Ouvrir [le tableau de bord](http://127.0.0.1:5173/) puis [les contrats OpenAPI](http://127.0.0.1:8000/docs). Le bouton d’état de connexion relit la santé du serveur et contrôle que la base répond pour le magasin configuré. Pour compiler le client, utiliser `npm.cmd --prefix frontend run build`. Pour les tests d'intégration, suivre les prérequis UCI du README puis exécuter `.\.venv\Scripts\python.exe -B -m pytest --mysql -q`. Les tests écrivent dans stockguard_ai_test, notamment pour vérifier l’import idempotent. Les tests API utilisent une transaction annulée ou SQLite en mémoire.

## Frontières

- Le préfixe est `/api/v1`. Usage individuel local uniquement. Les permissions du compte MySQL configuré s’appliquent. Pas de connexion utilisateur ni de protection pour un déploiement public. CORS limité aux deux origines locales du port 5173. Aucun en-tête ou paramètre de magasin côté client. La dépendance `store_code` utilise STOCKGUARD_LOCAL_STORE ou le code de démonstration. Elle pourra ultérieurement être remplacée par une résolution authentifiée.
- La couche src/api valide avec Pydantic, limite les requêtes au magasin résolu et forme les réponses HTTP. Les erreurs de validation indiquent les champs. Les exceptions SQL ne renvoient pas les paramètres. JSON utilise des dates ISO et conserve les décimaux exacts sous forme de chaînes. Les codes d’erreur sont stables. /settings/validate ne change aucune donnée durable. Réappliquer les valeurs validées dans les requêtes suivantes.
- src/application centralise les agrégats, les jointures produit/fournisseur, les échéances, les filtres et les appels des moteurs. Le vocabulaire bilingue est conservé séparément. Les deux anciens adaptateurs src/inventory/dashboard.py et src/evaluation/ui.py étaient exclusivement graphiques. Les moteurs dans ces répertoires ne changent pas.
- frontend/src contient services HTTP, hooks TanStack Query, layouts, pages, composants au format shadcn/ui avec Radix et CVA, et l’adaptateur ECharts chargé à la demande. Pas de CSS repris de l'ancien client. Le verrou npm fixe les versions. Aucun secret ne doit être transmis à Vite.
- Aucune opération ne transmet une commande commerciale. Une simulation, une comparaison ou une optimisation n'écrit pas de stock. Les calculs sont synchrones et peuvent être longs, en particulier l’évaluation historique.

## Contrats

| Usage | Routes et effets |
|---|---|
| État | GET /health, /settings, /translations. POST /settings/validate pour les préférences de session |
| Synthèse | GET /dashboard?horizon=30 ou POST /dashboard avec les seuils |
| Catalogue | GET /products, /suppliers, /sales, /inventory, /purchase-orders, /imports, /forecasts, /alerts. Pagination par offset et limit, indicateur has_more, filtre sku pour les ressources produit. format=csv exporte la fenêtre demandée |
| F1 | GET /templates/{kind}. POST /imports/{kind} en multipart avec champ file, CSV ou XLSX jusqu’à 20 Mo. Types products, suppliers, sales, inventory et purchase_orders. Prévisualiser, puis soumettre de nouveau le même fichier avec confirm_digest pour écrire hors démo. Le condensat lie fichier et périmètre et ne sert pas d’autorisation. POST /imports/demo?confirm=true recharge exclusivement le magasin de démo |
| F2 | POST /forecasts avec confirm=true dans le JSON pour calculer **et enregistrer** les trois horizons, skus facultatif. GET /forecasts/series avec sku, horizon et run_id facultatif pour les observations, les totaux et le CSV. GET /forecasts pour les lignes archivées |
| F3 à F5 | POST /stockouts, /overstock, /replenishment avec {} ou seuils et filtres. Calcul commun et détail des trajectoires. record_alerts=true écrit uniquement les alertes des références retenues. POST /alerts/{alert_id}/resolve clôture une alerte ouverte |
| F6 | POST /optimization avec budget en unités monétaires, strategy et horizon. persist=true pour archiver le résultat calculé. GET /optimization et /optimization/{run_id} |
| F7 | POST /simulation avec paramètres du plan, scenario et factors. Pour la crise, scenario contient demand=30, delay=5, budget=-20 et cost=15. save_as ajoute une archive nommée. GET /simulation et /simulation/{key} |
| F8 | POST /explainability avec sku et paramètres du plan, résultat JSON incluant le détail technique |
| F9 | POST /comparison pour les quatre méthodes, backtest=true pour la simulation historique, count de 1 à 3. En projection, shock vaut 0 ou 30. Résultats JSON, export format=csv avec section=totals ou rows |

Les calculs F3 à F7 acceptent également format=csv en paramètre de requête. Le client doit réutiliser le résultat reçu pour éviter de rejouer involontairement un calcul avec écriture. La disponibilité des prévisions dépend du magasin et des exécutions F2H. Les ventes, les paramètres simulés et les limites scientifiques demeurent documentés dans les notes de chaque phase.
