# StockGuard AI — Industrial Intelligence

## Deux écrans pour décider

La version 9.3 ouvre le [tableau de bord](http://127.0.0.1:5173/) et le [simulateur](http://127.0.0.1:5173/simulation). La version 9.4 active aussi les dix entrées métier et administratives. Le panneau accessible par la cloche lit les alertes déjà enregistrées. Usage local individuel, sans authentification. Voir le [guide de démarrage et les contrats](REACT_MIGRATION.md).

![Tableau de bord, 1440 × 900](industrial/stock.png)

1. Choisir 7, 14 ou 30 jours. Lire la date des dernières ventes et le nombre de références évaluées. La valeur du stock couvre le catalogue actif quand stocks et coûts sont renseignés. Les projections concernent les séries exploitables. Un tiret indique une valeur absente.
2. Comparer les ventes observées (bleu) à la projection (orange). Le trait vertical marque la première date prévue. Survoler pour lire les valeurs ou utiliser le bouton tableau pour les parcourir au clavier. Aucune bande statistique n’est inférée.
3. Filtrer par un anneau de santé via sa légende. Chaque anneau utilise le même dénominateur. Une référence peut être sous le seuil aujourd’hui et en rupture demain. Le surstock peut aussi coexister avec une tension future.
4. Ouvrir une priorité pour comprendre le délai, la perte potentielle de disponibilité, la date de commande, les seuils, la fiabilité et les contraintes. Les quatre premières priorités suivent le niveau de risque, puis les unités non servies décroissantes et enfin la référence. La liste complète s’obtient par le filtre de priorités. Le tableau conserve son propre tri.
5. Utiliser Ctrl+K pour chercher une référence ou une désignation. Le tri porte sur tous les résultats avant pagination par dix. Dans **Analyser**, le curseur de date indique le solde journalier par produit sans nouvel achat. Les signes indiquent épuisement, déficit de sécurité ou couverture du seuil. **Capital** classe les excédents en valeur. **Livraisons** relie chaque date de commande proposée à la réception possible avant optimisation. Les trois vues portent sur le magasin entier.

![Simulation E6, 1440 × 900](industrial/studio.png)

1. Choisir un scénario E0 à E6. La crise combinée est présélectionnée pour illustrer le risque budgétaire. Aucun calcul au chargement. Le budget initial proposé de 3 500 unités monétaires correspond à la valeur par défaut du modèle de requête. Il est modifiable.
2. Ajuster horizon, budget, objectif, poids et choc. Les poids de D totalisent 100 %. Les valeurs des scénarios proviennent du serveur. L’astérisque indique une modification du choc. La réinitialisation ramène au scénario neutre.
3. Lancer le calcul. A optimise la référence, B subit les perturbations avec la commande de A, C optimise à nouveau sous les contraintes perturbées. Lire les colonnes B−A et C−B. Les variations de service sont en points. Le tableau, les barres de budget et les barres de service reprennent les résultats F7. La comparaison détaillée donne les quantités par produit. Après un changement de paramètres, les anciens résultats sont masqués tant qu’ils ne correspondent plus à la demande.
4. La sensibilité recalcule un facteur à la fois, les autres à zéro. Chaque niveau ajoute une résolution. **Comparer les stratégies de référence** appelle F9 à la demande. Le sélecteur alterne service, dépenses et marge pour P1, P2, P3 et H sous les conditions de A. Ce volet prospectif ne constitue pas une évaluation historique.

### Interprétation de la démonstration

Le 9 décembre 2011 clôt les ventes de la démonstration UCI. Les ventes observées ne mesurent que la demande satisfaite. La mention **WAPE de 85,01 %** rappelle le test global UCI à 30 jours [documenté en phase 4](../PROGRESS.md), indépendamment de la période choisie. Le WAPE par produit est lu dans les prévisions. Stocks, coûts, délais, capacités et priorités de la démonstration sont simulés. Vérification humaine indispensable. Les indicateurs ne prouvent aucun gain commercial.

Sur le jeu préparé, 35 références, dont 18 à risque, 9 en surstock et 8 sous le seuil. À 30 jours, avec D et 40/35/25, la crise E6 combine +30 % de demande, 5 jours de retard, −20 % de budget et +15 % de coûts. B dépense 4 033,05 pour 2 800 disponibles. C ramène la dépense à 2 799,93. Le service recule de 70,20 % à 69,59 % lors de cette adaptation. La faisabilité a un coût.

## Principes graphiques et références publiques

L’étude porte sur les pages d’aide, présentations publiques et extraits indexés disponibles. Aucun accès à des espaces clients privés. Les références Inventory Planner et Odoo reposent sur des extraits indexés. La demande contenait du texte sans image comparative distincte. Deux études HTML/CSS statiques ont précédé l’intégration React. Les captures de cette page sont celles de l’application en fonctionnement.

| Source officielle | Observation et décision de conception |
|---|---|
| [Prediko](https://help.prediko.io/en/articles/8125041-how-to-use-the-buy-table) | La table d’achat rassemble état et chronologie par SKU. StockGuard place les dates dans le détail de la ligne. |
| [Netstock](https://www.netstock.com/executive-dashboard/) | La synthèse dirige vers les anomalies. La bande chiffrée précède les exceptions opérationnelles. |
| [EazyStock](https://www.eazystock.com/uk/optimise/inventory-kpis/) | Les indicateurs guident vers les articles. La légende de santé filtre directement l’inventaire. |
| [Inventory Planner](https://help.inventory-planner.com/en/articles/6185911-user-presets-filters-and-columns) | Les vues regroupent filtres et colonnes. Les contrôles de tri restent proches du tableau. |
| [RELEX](https://www.relexsolutions.com/resources/vendor-selection-support-demand-planning-and-sensing-for-manufacturing/) | Les seuils et la demande non satisfaite ont des sens différents. Le graphique de santé sépare ces signaux. |
| [Zoho Inventory](https://www.zoho.com/us/inventory/help/getting-started/dashboard.html) | Le passage du classement au produit inspire le volet de détail accessible depuis la file de décisions. |
| [Odoo Inventory](https://www.odoo.com/documentation/master/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/report.html) | Le rapport de réapprovisionnement relie délai, besoin et date de commande. Notre frise expose départ et réception. |
| [Linear](https://linear.app/docs/display-options) | Les options s’appliquent au contexte courant. Le choix courbe ou valeurs se situe dans le graphique. |
| [Stripe Dashboard](https://docs.stripe.com/dashboard/search) | La recherche relie saisie et résultats. Ctrl+K cible le champ qui filtre les produits. |
| [Shopify Admin](https://help.shopify.com/en/manual/products/searching-filtering) | Les vues produits associent colonnes et filtres. Les noms sont conservés et les nombres alignés. |
| [Ramp](https://support.ramp.com/accounting-filters-and-custom-views/) | Le filtrage d’opérations reste proche des lignes. Les vues analytiques s’ouvrent sans perdre le contexte. |

## Thèmes clair et sombre

Le bouton Soleil/Lune de la barre supérieure indique le mode de destination. Il est utilisable avec Tab puis Entrée ou Espace. La préférence `sg-theme` vaut `dark` ou `light` et s’applique à cette origine du navigateur. Sans choix mémorisé, le mode sombre est actif, indépendamment du système. Lorsque le stockage est bloqué, le choix reste valable pour la page courante. Le changement de thème conserve les résultats du simulateur à l’écran. Recharger la page efface ces résultats et conserve les préférences de thème et de langue si le stockage est disponible.

Les prochaines pages héritent de [themes.css](../frontend/src/themes.css) via la racine HTML, y compris les dialogues. Utiliser les rôles de surface `--bg`, `--surface`, `--raised`, les textes `--text`, `--secondary`, les états `--good`, `--warn`, `--red` et `--focus`. Réserver `--brand` aux aplats et employer `--accent-ink` pour les liens ou les petits caractères orange. Sur fond clair, les gris de lecture sont plus soutenus que la palette indicative.

Pour les graphiques SVG, utiliser les variables CSS directement. Pour ECharts, utiliser le composant [Chart](../frontend/src/components/Chart.tsx) et les couleurs résolues par [useTheme](../frontend/src/lib/theme.tsx). Inclure `colors` dans les dépendances des options mémorisées. Le thème modifie le rendu de l’instance ECharts existante. Garder le thème hors des clés de requête, des clés de montage des pages et du corps des simulations. Les transitions respectent la réduction des mouvements.

## Système graphique

Le symbole associe un bouclier ouvert à deux niveaux de stock en progression. [Principal](../frontend/public/logo.svg), [fond sombre](../frontend/public/logo-dark.svg), [symbole](../frontend/public/mark.svg), [monochrome](../frontend/public/mono.svg) et [favicon](../frontend/public/favicon.svg) sont des SVG locaux.

- [Variables et composants visuels](../frontend/src/index.css) définissent en mode sombre le fond #0B0D12, panneaux #12151C, niveaux #191D26 et #222733. L’orange #FF713D marque action ou projection, le bleu #6388FF les observations. Les états associent vert, jaune ou rouge à une mention ou un symbole. Le bleu clair #89A6FF distingue les références. Le gris du budget reste visible derrière la dépense.
- En mode sombre, contrastes sRGB sur panneau opaque de 16,74 pour le texte principal, 8,07 pour le secondaire et 6,68 pour l’orange. Le bouton primaire atteint 6,76. Sur les surfaces blanches du mode clair, ces trois contrastes valent respectivement 17,74, 6,21 et 6,53 (orange de lecture). Ces échantillons ne constituent pas une certification d’accessibilité.
- Inter variable pour les libellés et chiffres tabulaires, IBM Plex Mono pour les codes, puis Segoe UI et Consolas en repli. Titre 27 px, sections 16 px, texte 13–14 px, annotations 11–12 px. Base de 4 et 8 px, panneaux de rayon 10 px, sélecteurs de rayon 7 px. Grille de 12 colonnes avec répartition 8/4 sur ordinateur, barre de 60 px et navigation de 216 ou 64 px. Sous 761 px, menu superposé, sélecteur de scénario et défilement interne des tableaux.
- Boutons, segments, champs, listes natives, badges, en-têtes fixes et panneaux partagent les mêmes états de survol et de focus. Les info-bulles donnent les valeurs et les noms en mode compact. Les dialogues latéraux bloquent l’arrière-plan et se ferment par Échap. Les erreurs restent près du contenu avec relance. Une notification transitoire signale la reconnexion. Le chargement utilise un emplacement réservé. Les animations courtes respectent la préférence de mouvement réduit.

## Architecture et contrats utilisés

Le client React Router charge les pages puis ECharts à la demande. Le [thème](../frontend/src/lib/charts.ts) utilise le rendu SVG et un observateur de taille. Les anneaux sont un SVG dédié. La matrice, les barres de capital et les échéances sont des contrôles HTML accessibles au clavier. Les montants et les dates passent par les formateurs partagés de [domain.ts](../frontend/src/lib/domain.ts) et [locale.ts](../frontend/src/lib/locale.ts). La langue FR/EN est mémorisée localement. Les explications F5 traduites dépendent des formulations du moteur. À terme des codes structurés rendraient ce contrat plus stable.

TanStack Query conserve les lectures par clé et horizon. Le client utilise le proxy Vite local et le préfixe `/api/v1`. FastAPI choisit le magasin, y compris pour les données importées. Le client ne transmet ni identifiant de magasin ni accès MySQL. Les neuf moteurs Python restent en place.

| Appel | Effet |
|---|---|
| GET /health | Statut réel, nouvelle tentative après cinq secondes en cas d’erreur |
| GET /settings | Magasin, devise, paramètres et extension légère pour les sept scénarios du moteur |
| GET /dashboard?horizon=30 | Agrégats et données F2 à F5. Ajout côté Python des totaux, du besoin par SKU, du seuil et de la file triée |
| GET /alerts?limit=50 | Lecture à l’ouverture de la cloche |
| POST /replenishment | Projections détaillées et échéances, enregistrement des alertes désactivé |
| POST /simulation | Calcul explicite sans archivage ni modification du stock |
| POST /comparison | Comparaison prospective à la demande, sans réentraînement |

## Interfaces de la phase 9.4

Les écrans réutilisent la grille, les couleurs sémantiques, les contrôles de thème et les volets de détail. Les [routes, actions et limites](REACT_MIGRATION.md) précisent la portée des contrôles.

| Page | Composition et interactions |
|---|---|
| Importation et catalogue | Étapes source, association, qualité puis confirmation. Aperçu des rejets à droite. Onglets produits, fournisseurs, inventaire, achats, historique et ventes. Bloquer l’écriture en démo. |
| Prévision | Sélection produit à gauche, série sur huit colonnes, validation et test final séparés à droite. Tableau MAE, RMSE, WAPE et motifs d’exclusion. Aucun classement si la validation n’est pas disponible. |
| Ruptures | Matrice produit × jour en haut, table triée par urgence en dessous, trajectoire et échéances dans un volet. Séparer épuisement et seuil. |
| Surstock | Classement du capital à gauche, couverture et excédents à droite. Filtrer par fournisseur, signaler la demande nulle. |
| Réapprovisionnement | Calendrier commande–réception au-dessus du panier par fournisseur. Afficher quantités, minimums, plafonds et capacité avant validation. |
| Budget | Contraintes à gauche, allocation et solde à droite, détail du panier en bas. Distinguer solution admissible, optimum prouvé et absence de plan. |
| Explicabilité | Sélection d’une décision, facteurs et contraintes en deux colonnes, provenance et calcul détaillé dépliables. |
| Stratégies | Séparer projection et rejeu historique. Afficher fenêtres et politique sélectionnées au-dessus des graphiques de service, dépenses et marge. Détail par SKU et exclusions. |
| Alertes | File filtrable par gravité, type et résolution. Volet contexte et action de résolution autorisée avec confirmation. |
| Paramètres | Résumé du magasin en lecture, préférences et validation des seuils à droite. Préciser la portée et la durée de chaque préférence. |

## Rejouer la validation

Depuis la racine, sur Windows, avec MySQL de test et la démo UCI déjà préparée, Chrome installé à son emplacement standard et les ports 5173 et 8000 libres. Le contrôle Chrome nécessite le paquet Python facultatif `websockets` (17.4 sur la machine de validation). Il crée ses propres serveurs et son propre profil provisoire, puis les ferme. Un argument facultatif indique un répertoire de sortie existant pour les PNG. Ne pas exécuter en mode Python optimisé.

```powershell
$env:DB_NAME = "stockguard_ai_test"
.\.venv\Scripts\python.exe -B -m pytest --mysql -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -B -m scripts.check_react
```

Le parcours vérifie la navigation, les appels réels, le tableau, les sélecteurs, les dialogues, le changement de langue, les deux thèmes, la persistance au rechargement, la conservation des résultats et des filtres, la réduction des mouvements, le chargement, E6, le cas neutre, la sensibilité et la comparaison. Après contrôle des erreurs de console, le navigateur bloque volontairement deux routes pour tester la relance et la reconnexion. Les tailles 1920 × 1080, 1440 × 900, 1366 × 768, 1024 × 768 et 390 × 844 sont des fenêtres Chrome émulées. Les tableaux peuvent défiler indépendamment sur petit écran.
