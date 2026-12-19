# Guide du commerçant

## Démarrer

Ouvrez StockGuard AI dans le navigateur avec l’adresse fournie par la personne qui a installé l’application. Vérifiez le nom du magasin en haut de la page. Le badge **Démo UCI** signale des ventes historiques et des paramètres simulés. Utilisez cette démo pour vous entraîner. Vos propres fichiers doivent être enregistrés dans un magasin distinct.

Choisissez **Français** ou **English** sous le logo. La barre latérale donne accès à toutes les fonctions. Sur petit écran, ouvrez-la avec la flèche en haut à gauche. Le lien sur fond plus clair indique votre position.

![Tableau de bord de démonstration](screenshots/00-dashboard.png)

## Préparer votre première analyse

1. Ouvrez **Importation & qualité**. Choisissez un type de fichier puis téléchargez le modèle CSV. Conservez les noms de colonnes. La liste sous le sélecteur distingue les champs obligatoires des champs facultatifs.
2. Si vos produits mentionnent des fournisseurs, importez les fournisseurs en premier. Ajoutez le catalogue avec ses références uniques, ses prix et ses coûts. Utilisez la même référence pour chaque produit dans tous les fichiers.
3. Importez vos ventes datées puis vos stocks. Vérifiez la date de comptage face à la dernière date de vente. Ajoutez les commandes en cours pour éviter de commander deux fois.
4. Déposez un CSV ou un fichier Excel XLSX. Lisez le nombre de lignes valides, rejetées et dupliquées. Corrigez les erreurs avant de confirmer. Le bouton de confirmation enregistre les lignes acceptées. Le bilan indique les ajouts et mises à jour. En démo, le dépôt d’un fichier personnel s’arrête à la prévisualisation.
5. Dans **Prévision de la demande**, choisissez un produit et un horizon. Lancez **Prévoir et enregistrer** pour ce produit, ou **Prévoir tout le catalogue** pour alimenter le tableau de bord. Le traitement complet peut prendre plusieurs minutes.

Un tiret signale une information indisponible. Un article récent peut recevoir une moyenne sans score. Un article sans historique doit d’abord avoir des ventes enregistrées. Une date de comptage incohérente ou une prévision incomplète peut empêcher le calcul du risque. Vérifiez les données avant de conclure que le risque est nul.

## Organiser la journée

- **Tableau de bord** — Lisez la date de référence et le nombre de produits couverts. Les ventes observées sont en trait plein et les prévisions en pointillé. Le service sans achat correspond à la part de la demande qui pourrait être satisfaite avec les stocks et les réceptions déjà prévues. Le montant du plan provient d’une archive compatible.
- **Risques de rupture** — Filtrez les références critiques ou à risque élevé. Consultez le stock projeté, les réceptions et les unités qui pourraient manquer. Une date d’épuisement reste une estimation.
- **Surstock** — Comparez la quantité excédentaire actuelle et celle projetée à la fin de l’horizon. Le capital est valorisé au coût d’achat. Vérifiez la saisonnalité et les livraisons prévues avant de réduire les achats.
- **Réapprovisionnement** — Filtrez par fournisseur ou urgence. Vérifiez les quantités, les dates de réception et les minima. Exportez le tableau CSV pour le partager avec votre équipe.
- **Centre d’alertes** — Depuis une analyse de stock, utilisez **Enregistrer les alertes du filtre**. Dans le centre, sélectionnez une alerte et consultez l’analyse associée. Marquez-la comme traitée après vérification. Cette action est enregistrée dans le magasin. Aucun courriel ou SMS n’est envoyé.

## Décider quoi acheter

Ouvrez **Optimisation budgétaire**. Indiquez votre budget et choisissez une stratégie. A privilégie la marge, B le volume servi, C les articles prioritaires et D un compromis entre ces objectifs. Pour D, les trois poids doivent totaliser 100 %.

Lancez le calcul. Comparez les besoins aux quantités financées, puis vérifiez les références non retenues. Un minimum fournisseur, une limite de stockage ou les objectifs choisis peuvent intervenir. Enregistrez le plan si vous souhaitez le retrouver dans l’historique. **Aucune commande fournisseur n’est envoyée.**

Dans **Simulation de scénarios**, choisissez par exemple une forte demande. Vérifiez les hypothèses puis lancez la simulation.

| Colonne | Lecture |
|---|---|
| A | Plan initial |
| B | Effet du changement si vous gardez le même plan |
| C | Résultat après adaptation du plan |

Si B dépasse le budget, il reste visible comme comparaison. Ne l’appliquez pas. Pour explorer une seule hypothèse à la fois, ouvrez la section de sensibilité. Enregistrer la simulation conserve une archive sans modifier les stocks.

## Comprendre les chiffres

Dans **Explicabilité**, choisissez une référence. Pour tester un changement, choisissez une expérience avant de cliquer sur **Expliquer**. Le niveau technique donne accès aux détails. Le calcul utilise les données disponibles au moment de la demande et les paramètres affichés. Un ancien plan avec d’autres pondérations peut donner une décision différente.

Dans **Comparaison des stratégies**, comparez P1 (règles fixes), P2 (moyenne mobile) et P3 (StockGuard AI). H sert à examiner l’effet de l’optimisation. Les meilleures valeurs par indicateur sont signalées, ex æquo compris. La projection repose sur des hypothèses. Le backtesting rejoue des périodes passées avec des stocks et prix simulés. Il peut prendre plusieurs minutes.

### Interpréter les limites

- La marge estimée n’inclut pas tous vos frais. Elle diffère du bénéfice net.
- Les ventes peuvent sous-estimer la demande quand un produit était épuisé.
- Le WAPE mesure l’erreur absolue cumulée rapportée aux ventes observées. Plus il est élevé, plus il faut vérifier les données et les recommandations. Le WAPE de 85,01 % concerne uniquement l’évaluation de démonstration UCI à 30 jours.
- Un plan optimal respecte un objectif mathématique avec les données fournies. Les essais historiques ne démontrent aucune supériorité générale.

## Préférences et confidentialité

Les **Paramètres du magasin** affichent le nom, la devise, le fuseau, la couverture et le calendrier connus. Les préférences de session permettent de choisir l’horizon, les seuils de vigilance et les poids de l’optimisation et de la simulation. Elles sont temporaires. Les contrôles propres à une analyse restent prioritaires.

Utilisez **Actualiser les données** si une autre personne a modifié le magasin. Gardez les fichiers exportés dans un emplacement privé. Cette version est réservée à un usage local encadré. La gestion des comptes et des accès reste à réaliser.

[Installation locale et captures](UI_UX_DESIGN.md)
