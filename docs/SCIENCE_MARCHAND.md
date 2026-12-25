# Prévisions et décisions dans l’espace commerçant

## Données et périmètre

Le compte utilise uniquement les données de son magasin. Le moteur traite les ventes observées. Une rupture peut masquer de la demande insatisfaite. Aucune estimation de cette demande perdue ne transforme les observations historiques en demande certaine. Le jeu [UCI Online Retail II](DATA_UCI_ONLINE_RETAIL_II.md) reste une ressource de recherche distincte, avec des stocks, coûts et paramètres logistiques simulés. Aucune donnée de ce jeu n’est créée à l’inscription.

Dans le parcours marchand, il faut un produit actif, sept dates de vente distinctes pour ce produit et un inventaire daté du dernier jour de ventes du magasin, avec des réservations au plus égales au stock physique. Ce seuil d’accès permet une estimation simple. Il ne suffit pas pour évaluer la qualité d’un modèle. Les produits non admissibles restent dans le catalogue.

## Protocole chronologique

Le calendrier de chaque produit commence à sa première observation et se termine à la date de référence du magasin. Une journée avec activité du magasin et aucune vente de ce produit reçoit zéro. Un jour sans observation du magasin reste inconnu. Une fermeture connue est distinguée d’une absence de données. Une vente constatée sur une fermeture indique une ouverture exceptionnelle. Le calendrier de fermeture de la démonstration reste propre à cette démonstration.

Le moteur de [prévision](../src/forecasting/models.py) conserve sa méthode.

1. Il réserve les 30 derniers jours au test et les 30 précédents à la validation par défaut. L’apprentissage doit contenir au moins 28 observations. En cas d’historique court ou de validation sans cible disponible, une moyenne mobile sert de repli sans métriques inventées.
2. Les candidats sont la moyenne mobile, le naïf saisonnier et la forêt aléatoire. Chacun prévoit récursivement sur la même fenêtre. Les valeurs futures observées ne servent pas à alimenter les retards de la fenêtre évaluée.
3. Le classement utilise le RMSE de validation, puis le MAE, puis la complexité en cas d’égalité. Le test chronologique mesure la performance après réapprentissage sur le passé et la validation, sans changer le gagnant.
4. Le modèle retenu utilise ensuite l’historique disponible. Les prévisions enregistrées couvrent 7, 14 et 30 jours, soit 51 valeurs par produit calculé. Le service conserve les erreurs du test final du modèle sélectionné.

## De l’erreur à la fiabilité

Le [module de mesures](../src/evaluation/metrics.py) calcule le MAE comme la moyenne des écarts absolus, le RMSE comme la racine de la moyenne des écarts au carré et le WAPE comme la somme des écarts absolus divisée par la somme des ventes absolues. Un dénominateur nul laisse le WAPE indéfini.

| WAPE du test final | Libellé commerçant |
| --- | --- |
| Inférieur à 20 % | Fiabilité élevée |
| De 20 % inclus à moins de 50 % | Fiabilité moyenne |
| À partir de 50 % inclus | Fiabilité faible |
| Mesure absente ou indéfinie | Données insuffisantes |

Ces seuils sont une convention de présentation documentée dans [merchant.py](../src/application/merchant.py). Ils ne donnent ni probabilité de réussite, ni intervalle de prédiction. La mesure est commune aux horizons issus de la même évaluation par produit. Elle peut varier en cas de saisonnalité, d’historique incomplet ou de changement de prix.

## Décisions et limites

- La trajectoire intègre disponibilités, réceptions, ventes prévues, délais et seuils pour signaler ruptures et excédents. Les explications reprennent les faits calculés. Voir [explicabilité](EXPLAINABILITY_MODEL.md).
- L’[optimisation](OPTIMIZATION_MODEL.md) utilise PuLP et HiGHS avec les contraintes de budget, de quantités et de fournisseurs. Le compromis initial conserve les poids 40, 35 et 25. La marge projetée exclut les frais généraux et dépend des quantités réellement vendues.
- La [simulation](SIMULATION_MODEL.md) sépare situation normale, panier inchangé sous perturbation et panier recalculé. Aucun mouvement de stock réel. Les six réglages initiaux sont +30 % de demande, −20 % de demande, +5 jours, −40 % de budget, +15 % de coût et un choc combiné.
- La [comparaison](STRATEGY_COMPARISON.md) présente P2, règle classique fondée sur les ventes récentes, et P3, proposition optimisée, sur le même état, le même horizon et le même budget. Les écarts sont calculés par rapport à P2. Les commandes en cours ne renseignent pas toutes les décisions d’achat passées. La restitution d’une stratégie personnelle reste donc indisponible.
- Les chiffres du parcours Chrome proviennent d’un magasin synthétique temporaire. Ils démontrent le fonctionnement de l’application. Pour les observations expérimentales de recherche et leurs limites, consulter le protocole historique de comparaison. Aucune performance de ce jeu ne se transpose automatiquement à un nouveau magasin.
