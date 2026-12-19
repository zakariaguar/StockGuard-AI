# F8 — Expliquer une décision

## Périmètre et preuve

La page 08 recalcule un plan à partir du magasin de la session, de la date de dernière vente, de la référence, de l’horizon et du budget. Sans contexte elle ouvre la démonstration. Le JSON conserve ces clés, le numéro F2H, les exclusions et les indicateurs. Ce calcul ne relit pas un plan historique F6. Une nouvelle exécution peut changer si le catalogue ou les stocks ont changé. Aucune écriture métier.

Le niveau simple résume la décision. Le niveau technique fournit les chiffres et les règles. Le texte est déterministe, produit en Python sans service de génération. Une prévision absente ou une date de comptage incohérente empêche l’inférence du besoin. Un horizon inférieur ou égal au délai empêche une nouvelle réception. Une absence de vente connue ne justifie aucune demande nulle.

## Prévision

F2 conserve le gagnant et le test, mais le classement complet de validation reste en mémoire. F8 reconstitue le protocole standard uniquement pour le produit demandé. Vérification du modèle, des quantités à quatre décimales et des scores du test à la précision SQL. Si le contrôle échoue, le classement est masqué. Une concordance ne prouve pas que l’historique n’a jamais été corrigé. Les métriques du JSON sont en fractions pour le WAPE. Le WAPE global UCI à 30 jours de 85,01 % impose de vérifier les choix humainement.

Sur historique suffisant, apprentissage puis validation de 30 jours puis test de 30 jours. Minimum de RMSE en validation, puis MAE puis simplicité (moyenne, saisonnier, forêt). Le test reste indépendant de cette sélection. Recalage final sur tout le passé. Moyenne mobile récursive sur sept jours actifs ou répétition du dernier cycle d’ouverture. Sous sept jours, moyenne historique. Un historique trop court ne reçoit aucun faux score.

La forêt expose les importances globales par réduction d’impureté du modèle final réellement entraîné, potentiellement biaisées par les corrélations. Elles ne donnent ni causalité ni contribution locale à une date. Les moyennes hebdomadaires et les effectifs par jour décrivent les observations. Les ventes peuvent être censurées par des ruptures.

## Décisions

- F3 crédite les réceptions engagées avant consommation. Servi = min(disponible après livraison, demande). Le reste de la demande est perdu. La première fin de journée à zéro et les pertes sont distinctes. Critique à deux jours ou moins, élevé jusqu’au maximum de sept jours et du délai, faible au-delà en cas de tension. Aucune probabilité.
- F4 mesure la couverture en jours au rythme moyen calendaire. Elle est indéfinie si le rythme est nul. Cible = sécurité + arrondi supérieur du rythme multiplié par le seuil. Excédent positif au-dessus de la cible, valorisé au coût d’achat. Même cible appliquée au stock final sans nouvel achat.
- F5 indique le point de commande, la position, les engagements, la première tension accessible, la date et la quantité recommandées. Le besoin couvre le pic cumulé net sur sept jours au plus, majoré de la sécurité et diminué du stock précédent. Vérification du minimum, du plafond et de la place avant consommation.
- F6 sépare quantité proposée, plafond admissible avant budget, quantité financée et solde non retenu. Le panier daté maximal sous le minimum prouve un blocage. Un achat sans vente récupérable ne gagne rien avec la réserve désactivée. Dans les autres cas, une exclusion seule ne permet pas de conclure à une cause unique. Aucun prix dual utilisé.
- Un seul changement par expérience, avec une résolution supplémentaire. Budget majoré de 10 % arrondi au centime, priorité plafonnée à 5, délai de la nouvelle commande diminué d’un jour sans passer sous zéro avec recalcul F7, ou quantité contrainte à au moins une unité dans le MILP avec lots et minimum maintenus. Une limite de temps sans solution ne prouve pas l’irréalisabilité. Aucun budget minimal revendiqué.

## Exemple reproductible

Sur stockguard_ai_test, exécution F2H-5BC9AA4F8F, produit 20724 au 9 décembre 2011, 30 jours, stratégie D. La forêt obtient 61,93 de RMSE en validation contre 67,57 pour la moyenne et 67,89 pour le saisonnier. RMSE de test 67,51 et WAPE de test 52,12 %. Moyenne des sept derniers jours actifs 116,86 contre 85,71 précédemment.

606 unités disponibles, sécurité de 199, point de commande de 800. Sans achat, épuisement le 18 décembre et 2 040,83 unités non servies projetées. F5 propose 853 unités le 9 pour réception le 17. F6 retient les 853 pour 383,85 au coût unitaire de 0,45. Marge supplémentaire estimée de 853 × (0,85 − 0,45) = 341,20. À budget 3 850 au lieu de 3 500, cette ligne ne bouge pas. Le service global projeté passe de 82,63 % à 83,14 %. Durée mesurée de l’explication avec expérience après lecture initiale du magasin, 9,83 s.

Voir [le protocole de reproduction](STRATEGY_COMPARISON.md).
