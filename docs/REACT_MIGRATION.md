# Migration locale React et FastAPI

Cette branche relie les douze routes React à FastAPI. Voir la [conception, les captures et la validation Chrome](INDUSTRIAL_INTELLIGENCE.md). Les illustrations, les descriptions Streamlit du guide utilisateur et les comptes rendus des phases 1 à 9 représentent la version historique. Le tag publié `backup/streamlit-pre-react` conserve également les travaux du pilote. Pour les inspecter sans changer de branche, utiliser `git show backup/streamlit-pre-react:app.py`. Pour repartir du point de sauvegarde sur une autre branche une fois le répertoire propre, utiliser `git switch -c codex/restore-pilot backup/streamlit-pre-react` et les dépendances Python de cette version dans un environnement distinct.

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

- Le préfixe est `/api/v1`. Usage individuel local uniquement. Les permissions du compte MySQL configuré s’appliquent. Pas de connexion utilisateur ni de protection pour un déploiement public. CORS limité aux deux origines locales du port 5173. Les identifiants de magasin envoyés par le client sont refusés. Le seul espace alternatif autorisé est décrit plus bas. La dépendance `store_code` utilise STOCKGUARD_LOCAL_STORE ou le code de démonstration. Elle pourra ultérieurement être remplacée par une résolution authentifiée.
- La couche src/api valide avec Pydantic, limite les requêtes au magasin résolu et forme les réponses HTTP. Les erreurs de validation indiquent les champs. Les exceptions SQL ne renvoient pas les paramètres. JSON utilise des dates ISO et conserve les décimaux exacts sous forme de chaînes. Les codes d’erreur sont stables. /settings/validate ne change aucune donnée durable. Réappliquer les valeurs validées dans les requêtes suivantes.
- src/application centralise les agrégats, les jointures produit/fournisseur, les échéances, les filtres et les appels des moteurs. Le vocabulaire bilingue est conservé séparément. Les deux anciens adaptateurs src/inventory/dashboard.py et src/evaluation/ui.py étaient exclusivement graphiques. Les moteurs dans ces répertoires ne changent pas.
- frontend/src contient services HTTP, hooks TanStack Query, layouts, pages, composants au format shadcn/ui avec Radix et CVA, et l’adaptateur ECharts chargé à la demande. Pas de CSS repris de l'ancien client. Le verrou npm fixe les versions. Aucun secret ne doit être transmis à Vite.
- Aucune opération ne transmet une commande commerciale. Une simulation, une comparaison ou une optimisation n'écrit pas de stock. Les calculs sont synchrones et peuvent être longs, en particulier l’évaluation historique.

## Contrats

| Usage | Routes et effets |
|---|---|
| État | GET /health, /settings, /translations. POST /settings/validate pour les préférences locales par magasin |
| Synthèse | GET /dashboard?horizon=30 ou POST /dashboard avec les seuils |
| Catalogue | GET /products, /suppliers, /sales, /inventory, /purchase-orders, /imports, /forecasts, /alerts. Pagination par offset et limit, indicateur has_more, filtre sku pour les ressources produit. format=csv exporte la fenêtre demandée |
| F1 | GET /templates/{kind}. POST /imports/{kind} en multipart avec champ file, CSV ou XLSX jusqu’à 20 Mo. Types products, suppliers, sales, inventory et purchase_orders. Le modèle inventory accepte la date facultative last_counted_at. GET /inventory expose aussi available. Prévisualiser, puis soumettre de nouveau le même fichier avec confirm_digest pour écrire hors démo. Le condensat lie fichier et périmètre et ne sert pas d’autorisation. POST /imports/demo?confirm=true recharge exclusivement le magasin de démo |
| F2 | POST /forecasts avec confirm=true dans le JSON pour calculer **et enregistrer** les trois horizons, skus facultatif. GET /forecasts/series avec sku, horizon et run_id facultatif pour les observations, les totaux et le CSV. GET /forecasts pour les lignes archivées |
| F3 à F5 | POST /stockouts, /overstock, /replenishment avec {} ou seuils et filtres. Calcul commun, détail des trajectoires, moyenne quotidienne, urgence et agrégats summary. record_alerts=true écrit uniquement les alertes des références retenues. POST /alerts/{alert_id}/resolve clôture une alerte ouverte |
| F6 | POST /optimization avec budget en unités monétaires, strategy et horizon. persist=true pour archiver le résultat calculé. GET /optimization et /optimization/{run_id} |
| F7 | POST /simulation avec paramètres du plan, scenario et factors. Pour la crise, scenario contient demand=30, delay=5, budget=-20 et cost=15. save_as ajoute une archive nommée. GET /simulation et /simulation/{key} |
| F8 | POST /explainability avec sku et paramètres du plan, résultat JSON incluant le détail technique |
| F9 | POST /comparison pour les quatre méthodes, backtest=true pour la simulation historique, count de 1 à 3. En projection, shock vaut 0 ou 30. Résultats JSON avec référence et écarts gaps par fenêtre, export format=csv avec section=totals ou rows |

Les calculs F3 à F7 acceptent également format=csv en paramètre de requête. Le client doit réutiliser le résultat reçu pour éviter de rejouer involontairement un calcul avec écriture. La disponibilité des prévisions dépend du magasin et des exécutions F2H. Les ventes, les paramètres simulés et les limites scientifiques demeurent documentés dans les notes de chaque phase.

## Parcours React de la phase 9.4

Démarrer les serveurs comme indiqué plus haut. Relancer FastAPI après mise à jour du code si le serveur a été lancé sans rechargement automatique. La navigation latérale donne accès aux douze pages. La cloche ouvre les 50 dernières alertes et donne accès au journal complet.

| Écran | Chemin depuis le port 5173 | Action et garde-fou |
|---|---|---|
| Tableau de bord | `/` | Choisir l’horizon, filtrer et ouvrir une décision. Les projections dépendent des séries F2H disponibles. |
| Données et catalogue | `/data` | Sept onglets. Télécharger le modèle CSV, déposer un CSV ou XLSX, contrôler l’aperçu et les erreurs, confirmer les lignes valides. Aucun éditeur de fiche ou de suppression. |
| Prévisions | `/forecasts` | Parcourir les exécutions par SKU. Lancer un calcul sur un produit ou le catalogue après confirmation. Chaque calcul enregistre 7, 14 et 30 jours. |
| Ruptures | `/stockouts` | Lire la matrice des soldes quotidiens, ouvrir les réceptions et le seuil de sécurité par SKU. Les risques sont estimés. |
| Surstock | `/overstock` | Examiner couverture, cible, quantité excédentaire et capital au coût d’achat. Une demande nulle ne produit pas de couverture finie. |
| Réapprovisionnement | `/replenishment` | Filtrer le calendrier par fournisseur, urgence ou date. Le détail renvoie vers les prévisions et le budget. |
| Budget | `/optimization` | Configurer les objectifs A à D, le budget, les poids, les priorités et la réserve. Lire le statut HiGHS avant d’interpréter le plan. Archivage facultatif. |
| Simulateur | `/simulation` | Sélectionner un scénario, sa portée et les effets du retard. Une fenêtre en jours limite le choc de demande. Le budget reste global. Saisir un nom pour archiver. |
| Explicabilité | `/explainability` | Recalculer une décision sur les données courantes et tester un changement isolé. Un plan archivé peut différer si le contexte a évolué. |
| Stratégies | `/comparison` | Choisir projection ou rejeu historique. Comparer P1, P2, P3 et H au sein de la même fenêtre. Les écarts prennent la première méthode sélectionnée comme référence. |
| Centre d’alertes | `/alerts` | Enregistrer les constats du magasin après confirmation. Explorer les alertes ouvertes et résolues. Résoudre une alerte ne change ni les stocks ni les propositions. |
| Paramètres | `/settings` | Lire les informations du magasin, ajuster l’affichage, l’horizon, les seuils et les poids. Valider puis appliquer. |

### Utiliser ses propres données

### Import local séparé de la démo · phase 9.5

Sur une installation de test déjà initialisée, préparer une seule fois l’espace local. La commande est idempotente et vérifie la base réelle avant toute création. Depuis la racine dans PowerShell, lorsque le port 8000 est libre, exécuter

```powershell
$env:DB_NAME = "stockguard_ai_test"
$env:STOCKGUARD_LOCAL_STORE = "DEMO-STORE-01"
.\.venv\Scripts\python.exe -B -m scripts.prepare_import_store
.\.venv\Scripts\python.exe -B -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

1. Ouvrir [Données et catalogue → Importation](http://127.0.0.1:5173/data?tab=import). Vérifier que le panneau indique **Importer dans · Mon magasin**. Le bandeau supérieur peut encore indiquer la démo pendant l’aperçu.
2. Sélectionner le type et déposer le fichier CSV ou XLSX. **Prévisualiser et valider** lit les références dans le magasin destinataire. L’aperçu et l’annulation n’écrivent rien. Les doublons du fichier font partie des rejets.
3. Si un code est absent, importer le fichier Fournisseurs ou Produits indiqué, puis valider à nouveau. Les commandes nécessitent le produit et, si renseigné, le fournisseur. Les ventes et stocks nécessitent le produit. Le lot reste bloqué tant qu’une dépendance manque.
4. Cliquer sur **Confirmer l’importation**, relire la destination puis **Enregistrer dans Mon magasin**. La transaction regroupe le journal et les écritures. La confirmation revérifie le fichier et les dépendances. Le bilan donne les créations, les mises à jour et les lignes ignorées. Un fichier identique met à jour les mêmes clés et ajoute une entrée au journal.
5. Utiliser **Voir** pour contrôler le catalogue. Le choix du magasin dure dans l’onglet, y compris après actualisation. **Voir la démo UCI** et **Ouvrir Mon magasin** permettent de changer de vue. Un nouvel onglet peut démarrer sur la démo.

Le serveur limite l’en-tête `X-StockGuard-Workspace` à la valeur fixe `local`, uniquement depuis la configuration de démonstration de `stockguard_ai_test`. La destination est le magasin réservé `LOCAL-IMPORTS`, hors démo et sans propriétaire. Aucun identifiant de magasin libre. Usage local individuel. Cet espace est partagé par les navigateurs de cette installation. Utiliser des fichiers de test sans données confidentielles.

Pour une autre installation avec un magasin hors démo existant, le serveur conserve son paramètre `STOCKGUARD_LOCAL_STORE`. La démo elle-même refuse les confirmations personnelles. La consultation de ses ventes et produits reste disponible indépendamment du catalogue d’import.

Importer les fournisseurs avant les produits qui les référencent, puis les ventes, le stock et les éventuelles commandes en cours. La colonne facultative `last_counted_at` du fichier de stock reçoit la date réelle du comptage au format AAAA-MM-JJ. Sans date, une création utilise la date du serveur et une mise à jour conserve le comptage précédent. Hors démo, les calculs F3 à F9 exigent un comptage aligné sur la dernière vente et des prévisions à jour. En cas de décalage, vérifier les données à la source. Le journal des imports liste les lots réellement enregistrés.

### Interpréter les résultats

- Le modèle est sélectionné sur la validation. L’archive des séries fournit les métriques de test du modèle choisi. Les trois modèles sont comparés après entraînement ou sur vérification de la dernière série si F8 peut en reproduire les conditions. Un historique court limite les métriques disponibles. Le WAPE peut être élevé ou indéfini. Les ventes observées peuvent être inférieures à la demande.
- Les tableaux filtrés se téléchargent en CSV. Les réponses complètes des calculs peuvent être exportées en JSON quand le bouton est proposé. Ces actions réutilisent le résultat reçu. Une archive F6 ou F7 est en lecture seule.
- Sur F3 à F5 les totaux et l’enregistrement explicite des alertes concernent tout le magasin. Les filtres visuels s’appliquent aux graphiques et au tableau. La recherche affine le tableau et son export. Le moteur fournit les niveaux Critique, Élevé, Faible, Normal et Indisponible. Aucune nouvelle gravité n’est déduite dans React.
- Les écarts F9 sont calculés en Python par rapport à la valeur absolue de la référence. Une base nulle ne donne pas d’écart relatif. Un écart de taux de service se lit en points de pourcentage. Les résultats restent des simulations.
- Les préférences d’affichage sont locales. Les règles validées sont stockées dans le navigateur sous une clé séparée par base et magasin puis revalidées au chargement. En cas de stockage indisponible elles restent en mémoire. Les seuils concernent le tableau de bord et F2 à F5. Les calculs F6 à F9 gardent leur politique de stock standard et utilisent les poids de l’objectif équilibré. Aucun compte utilisateur.

### Vérifier les interfaces

Après compilation et préparation de la démo F2H sur la base de test, depuis la racine sous Windows avec Chrome installé, exécuter les commandes suivantes séparément.

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -B -m scripts.check_business
.\.venv\Scripts\python.exe -B -m scripts.check_business .\captures I
```

Le premier parcours ouvre les dix pages sur une instance locale temporaire servant le build et FastAPI. Le second vérifie un magasin hors démo, l’import, l’entraînement F2, le calendrier et le simulateur. Les transactions sont annulées sur `stockguard_ai_test`. Le pilote utilise un profil Chrome éphémère. Pour enregistrer les captures des dix pages, passer un dossier de sortie suivi de `ABCD` à la place de `I`. Les captures restent locales. Pour le contrôle complémentaire de la page d’accueil et de F7 avec Vite, avec les ports 5173 et 8000 libres, exécuter `.\.venv\Scripts\python.exe -B -m scripts.check_react`.

### Preuve de persistance F1 dans MySQL

Après le build, lancer `.\.venv\Scripts\python.exe -B -m scripts.check_imports .\captures-f1` avec un dossier de sortie externe au dépôt de préférence. Ce contrôle crée volontairement un magasin QA distinct dans `stockguard_ai_test`, utilise Chrome et FastAPI, puis conserve les imports validés pour inspection. Il ne cible ni le magasin local ni la démo. Une connexion MySQL indépendante vérifie les identifiants avant et après les aperçus, les annulations, les confirmations et les réimports. Les captures et `mysql.json` sont écrits dans le dossier choisi.
