# F7 — Analyse de scénarios conditionnels

## Question métier

Que devient le plan initial lorsque les hypothèses changent et que gagne-t-on à le recalculer ? On part des mêmes références, des mêmes stocks et des mêmes ventes prévues. Chaque exécution capture un état immuable du magasin avec ses séries F2H complètes. Les données absentes sont signalées et exclues sur tout le périmètre commun. Aucune réestimation du modèle de prévision ni décision réelle n’est déclenchée.

## Trois situations

- **A** optimise F5 puis F6 en conditions de référence. Elle inclut les achats retenus.
- **B** conserve quantités et dates de commande de A sous les nouvelles conditions. Elle réévalue dates de livraison, capacités avant consommation, lots, minima par fournisseur et date, prix futurs et budget. Le nouveau besoin F5 est informatif pour B. Dépasser une recommandation recalculée ne viole pas en soi une contrainte physique. Une commande arrivant après H reste payée mais n’entre pas dans les stocks de la fenêtre. Les résultats d’un plan non finançable servent uniquement de contrefactuel.
- **C** réemploie exactement les conditions de B. F5 recalcule les dates et besoins puis F6 arbitre les quantités avec les contraintes en vigueur. Les dates restent fixées par la règle F5. F6 ne recherche pas l’optimum global des dates.

B − A mesure l’impact du choc à décisions constantes. C − B mesure l’effet du changement de plan. C − A mesure l’écart total. Si B est irréalisable, C − B ne compare pas deux choix applicables. La stratégie F6 reste la même. La comparaison de politiques de gestion F9 est hors périmètre.

## Transformations et chronologie

Les pourcentages sont saisis en points entiers. Les changements partent toujours de l’instantané. La portée peut être toutes les références, des SKU, une catégorie ou un fournisseur. Le budget reste celui du magasin.

1. **S1 et S2**. Sur les références et jours sélectionnés, bornes incluses, $D'_{it}=D_{it}(1+u/100)$, avec $-100\le u\le500$. Les autres dates gardent leur valeur. Une demande nulle demeure nulle.
2. **S3**. Retard entier de 0 à 365 jours. Option réceptions existantes : décaler les commandes pending ou in_transit déjà passées avec réception future, en utilisant le fournisseur de chaque commande. Option achats futurs : $L'_i=L_i+\delta$ pour les produits concernés, selon le fournisseur du produit. Aucun décalage des commandes reçues, annulées ou échues. Une nouvelle commande en fin de jour o est disponible avant les ventes à $o+L'_i+1$.
3. **S4**. Budget $B'=\mathrm{arrondi}(B(1+b/100))$, de −100 à +500 %. Les montants sont calculés en centimes, arrondis au plus proche, demi-centime vers le haut.
4. **S5**. Coût futur $c'_i=\mathrm{arrondi}(c_i(1+k/100))$, de −99 à +500 %. Un coût arrondi nul est refusé. Les prix de vente et les minimums financiers restent fixes. Le coût des paniers est recalculé.
5. **S6**. Appliquer simultanément les variations à l’état de départ, puis seulement rejouer la chaîne métier. Les résultats d’un scénario ne servent jamais de données d’entrée au suivant.

F3 reçoit les livraisons une seule fois avant les ventes, sert au plus la quantité disponible et ne reporte pas les pertes. Les réceptions postérieures à H sont exclues. Une fenêtre trop courte pour livrer une nouvelle commande conserve la demande prévue et les risques. Le besoin inconnu est signalé séparément, avec plafond d’achat nul dans F6. Les totaux F5 portent sur les besoins connus.

## Valorisation et indicateurs

Il n’existe pas de comptabilité complète par lot. Convention économique marginale : rejouer chaque trajectoire sans nouvel achat dans les mêmes conditions, puis calculer les ventes supplémentaires $Z_i$ grâce au plan. Avec $V_i$ ventes satisfaites et $p_i$ prix de vente, la marge projetée vaut

$$
M_i=V_i(p_i-c_i)-Z_i(c'_i-c_i).
$$

Le coût article de départ sert d’approximation pour le stock physique et les réceptions engagées. Seules les ventes additionnelles portent le nouveau coût. Cela conserve la cohérence avec la [fonction de marge F6](OPTIMIZATION_MODEL.md). Le solde budgétaire est le budget moins le coût de toutes les décisions nouvelles. Un budget plus faible ne prouve aucune économie.

Le disponible initial exclut les réservations. F4 est appliqué au disponible initial puis au stock de fin de fenêtre avec la même demande moyenne prévisionnelle. Le stock cible extrapole cette moyenne sur la durée de couverture. Pour le capital excédentaire final, affecter d’abord à l’excédent les unités nouvelles reçues mais invendues, dans la limite de l’excédent. Le reste conserve son coût initial. Ces conventions ne produisent pas une marge comptable.

Le service est $100\sum V_i/\sum D_i$. Le service pondéré multiplie ventes et demande par les coefficients de priorité F6. Un dénominateur nul donne un indicateur indéfini. Les écarts relatifs utilisent $100(y-x)/|x|$ si la référence est non nulle. Les écarts de taux s’expriment aussi directement en points. Le nombre de références épuisées compte tout passage à zéro. Les indicateurs distinguent passage sous sécurité et stock final sous sécurité.

## Exemple manuel

Sept jours à deux unités par jour, disponible initial de deux, coût 1, prix 3, délai d’un jour, sécurité nulle, sans réception engagée. Le plan A achète dix unités pour un budget de dix. La réception est disponible à J+2. Douze ventes sont servies et deux perdues, pour une marge de 24. Avec un budget réduit de 40 %, B coûterait encore dix et dépasserait l’enveloppe de quatre. C peut acheter six unités, servir huit ventes et dégager une marge projetée de 16. Ce cas est contrôlé dans les tests.

## Expérience de démonstration

Le 19 décembre 2026, 35 références sélectionnées, base stockguard_ai_test, exécution F2H-5BC9AA4F8F, origine 9 décembre 2011, 30 jours. Disponible initial 75 062 unités. Budget initial 3 500, stratégie D à 40/35/25, priorités de 1 à 5 et bonus de réserve nul. Les deux effets du retard sont activés pour E3, E6 et la sensibilité au délai.

| Essai | Modification globale |
|---|---|
| E0 | Aucune |
| E1 | Demande +30 % |
| E2 | Demande −20 % |
| E3 | Retard +5 jours |
| E4 | Budget −40 % |
| E5 | Achats futurs +15 % |
| E6 | Demande +30 %, retard +5 jours, budget −20 %, coûts +15 % |

Les 14 optimisations A et C et les 20 niveaux de sensibilité ont obtenu le statut optimal avec les contrôles F6. B ne déclenche aucune résolution. Pour la sensibilité, un seul facteur change à chaque niveau, tous les autres taux restent nuls et le plan est recalculé. Les séries de sensibilité sont déterministes, sans tirage aléatoire.

### Volumes et stocks

A est identique pour les sept expériences. Une croix × indique un plan B hors budget, inexécutable. Les colonnes « sous SS », excédent et capital concernent la fin d’horizon. Les épuisements désignent des références ayant atteint zéro au moins une fois. Le service pondéré utilise les coefficients de priorité F6.

| Cas | Demande | Servie | Perdue | Service % | Pondéré % | Épuisements | Sous SS | Surstocks | Stock final | Excédent | Capital |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tous A | 63009,73 | 52065,71 | 10944,02 | 82,63 | 83,96 | 16 | 18 | 4 | 35239,29 | 9162,36 | 14652,75 |
| E0 B | 63009,73 | 52065,71 | 10944,02 | 82,63 | 83,96 | 16 | 18 | 4 | 35239,29 | 9162,36 | 14652,75 |
| E0 C | 63009,73 | 52065,71 | 10944,02 | 82,63 | 83,96 | 16 | 18 | 4 | 35239,29 | 9162,36 | 14652,75 |
| E1 B | 81912,65 | 57502,33 | 24410,32 | 70,20 | 69,94 | 19 | 21 | 4 | 29802,67 | 6393,07 | 12101,33 |
| E1 C | 81912,65 | 59197,13 | 22715,52 | 72,27 | 74,31 | 19 | 21 | 4 | 29802,87 | 6393,07 | 12101,33 |
| E2 B | 50407,79 | 44473,25 | 5934,54 | 88,23 | 88,90 | 12 | 15 | 8 | 42831,75 | 13313,65 | 18740,92 |
| E2 C | 50407,79 | 44107,05 | 6300,74 | 87,50 | 88,35 | 13 | 16 | 8 | 42476,95 | 13313,65 | 18740,92 |
| E3 B | 63009,73 | 51964,11 | 11045,62 | 82,47 | 83,76 | 16 | 18 | 4 | 35340,89 | 9162,36 | 14652,75 |
| E3 C | 63009,73 | 52061,71 | 10948,02 | 82,62 | 83,97 | 16 | 18 | 4 | 35239,29 | 9162,36 | 14652,75 |
| E4 B × | 63009,73 | 52065,71 | 10944,02 | 82,63 | 83,96 | 16 | 18 | 4 | 35239,29 | 9162,36 | 14652,75 |
| E4 C | 63009,73 | 50371,71 | 12638,02 | 79,94 | 82,06 | 16 | 18 | 4 | 35239,29 | 9162,36 | 14652,75 |
| E5 B × | 63009,73 | 52065,71 | 10944,02 | 82,63 | 83,96 | 16 | 18 | 4 | 35239,29 | 9162,36 | 14652,75 |
| E5 C | 63009,73 | 51461,71 | 11548,02 | 81,67 | 83,21 | 16 | 18 | 4 | 35239,29 | 9162,36 | 14652,75 |
| E6 B × | 81912,65 | 57502,33 | 24410,32 | 70,20 | 69,94 | 19 | 21 | 4 | 29802,67 | 6393,07 | 12101,33 |
| E6 C | 81912,65 | 57004,33 | 24908,32 | 69,59 | 71,66 | 19 | 21 | 4 | 29802,67 | 6393,07 | 12101,33 |

### Achats et économie

Le besoin F5 est recalculé dans les conditions du cas. B conserve les achats initiaux. Les montants sont en unités monétaires simulées. Les valeurs négatives du solde mesurent les déficits de financement théoriques.

| Cas | Besoin F5 | SKU achetés | Quantité | Budget | Coût | Solde | CA | Marge |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tous A | 8656 | 10 | 5697 | 3500 | 3499,74 | 0,26 | 69620,50 | 30838,36 |
| E0 B | 8656 | 10 | 5697 | 3500 | 3499,74 | 0,26 | 69620,50 | 30838,36 |
| E0 C | 8656 | 10 | 5697 | 3500 | 3499,74 | 0,26 | 69620,50 | 30838,36 |
| E1 B | 16319 | 10 | 5697 | 3500 | 3499,74 | 0,26 | 77713,02 | 34311,24 |
| E1 C | 16319 | 7 | 7392 | 3500 | 3500 | 0 | 77238,56 | 33836,58 |
| E2 B | 6454 | 10 | 5697 | 3500 | 3499,74 | 0,26 | 60063,06 | 26705,47 |
| E2 C | 6454 | 12 | 4976 | 3500 | 3500 | 0 | 60365,75 | 26789,68 |
| E3 B | 8843 | 10 | 5697 | 3500 | 3499,74 | 0,26 | 69499,09 | 30786,83 |
| E3 C | 8843 | 10 | 5693 | 3500 | 3499,78 | 0,22 | 69628,40 | 30846,22 |
| E4 B × | 8656 | 10 | 5697 | 2100 | 3499,74 | -1399,74 | 69620,50 | 30838,36 |
| E4 C | 8656 | 6 | 4003 | 2100 | 2099,99 | 0,01 | 66848,50 | 29466,11 |
| E5 B × | 8656 | 10 | 5697 | 3500 | 4033,05 | -533,05 | 69620,50 | 30305,05 |
| E5 C | 8656 | 9 | 5093 | 3500 | 3500 | 0 | 68834,70 | 30052,30 |
| E6 B × | 16733 | 10 | 5697 | 2800 | 4033,05 | -1233,05 | 77713,02 | 33777,93 |
| E6 C | 16733 | 5 | 5199 | 2800 | 2799,93 | 0,07 | 75311,72 | 32609,75 |

### Temps en secondes

| Expérience | Total A/B/C | PuLP et HiGHS (A + C) |
| --- | --- | --- |
| E0 | 0,286 | 0,189 |
| E1 | 0,289 | 0,185 |
| E2 | 0,548 | 0,360 |
| E3 | 0,919 | 0,525 |
| E4 | 1,047 | 0,567 |
| E5 | 1,061 | 0,596 |
| E6 | 1,396 | 0,959 |

La lecture et la préparation initiales ont pris 0,243 s. L’exécution complète avec les sensibilités a duré 16,056 s sur cette machine. Les temps de résolution sont les sommes des appels PuLP aux deux passes HiGHS, hors construction et contrôles indépendants. B ne lance aucun solveur.

### Sensibilité univariée

| Facteur | Niveau | Budget | Perdue | Service % | Épuisements | Marge | Durée (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Demande (%) | -20 | 3500 | 6300,74 | 87,50 | 13 | 26789,68 | 0,43 |
| Demande (%) | -10 | 3500 | 8465,05 | 85,07 | 14 | 28911,84 | 0,38 |
| Demande (%) | 0 | 3500 | 10944,02 | 82,63 | 16 | 30838,36 | 0,44 |
| Demande (%) | 10 | 3500 | 14172,42 | 79,55 | 18 | 32336,18 | 0,49 |
| Demande (%) | 20 | 3500 | 18521,27 | 75,50 | 18 | 33004,80 | 0,87 |
| Demande (%) | 30 | 3500 | 22715,52 | 72,27 | 19 | 33836,58 | 0,53 |
| Budget (%) | -50 | 1750 | 13169,02 | 79,10 | 16 | 29152,77 | 0,47 |
| Budget (%) | -40 | 2100 | 12638,02 | 79,94 | 16 | 29466,11 | 0,47 |
| Budget (%) | -20 | 2800 | 11788,02 | 81,29 | 16 | 30285,01 | 0,64 |
| Budget (%) | 0 | 3500 | 10944,02 | 82,63 | 16 | 30838,36 | 0,61 |
| Budget (%) | 20 | 4200 | 10289,08 | 83,67 | 15 | 31430,32 | 0,60 |
| Retard (j) | 0 | 3500 | 10944,02 | 82,63 | 16 | 30838,36 | 0,46 |
| Retard (j) | 2 | 3500 | 10925,02 | 82,66 | 16 | 30834,08 | 0,41 |
| Retard (j) | 5 | 3500 | 10948,02 | 82,62 | 16 | 30846,22 | 0,50 |
| Retard (j) | 10 | 3500 | 11256,14 | 82,14 | 15 | 30944,88 | 0,56 |
| Coût (%) | -10 | 3500 | 10593,02 | 83,19 | 16 | 31522,55 | 0,46 |
| Coût (%) | 0 | 3500 | 10944,02 | 82,63 | 16 | 30838,36 | 0,52 |
| Coût (%) | 10 | 3500 | 11339,02 | 82,00 | 16 | 30275,82 | 0,39 |
| Coût (%) | 15 | 3500 | 11548,02 | 81,67 | 16 | 30052,30 | 0,59 |
| Coût (%) | 25 | 3500 | 11793,02 | 81,28 | 16 | 29574,58 | 0,43 |

## Interprétation et limites

- E1 : l’adaptation sert 1 694,80 unités de plus que le plan inchangé et réduit la marge estimée de 474,66. Le compromis reflète les poids choisis. Vérifier la référence 85123A, dont les pertes projetées restent à 4 795,99 unités.
- E2 : le plan B sert 366,20 unités de plus que C. C dégage 84,20 de marge supplémentaire. Examiner le surstock final de 84991, estimé à 4 163,46 unités. F5 change les dates et l’ensemble des quantités accessibles, donc C ne domine pas nécessairement B.
- E3 : C récupère 97,60 ventes par rapport à B. Le nombre d’épuisements demeure à 16. Aucune date alternative n’a été optimisée globalement.
- E4, E5 et E6 : B dépasse le budget de 1 399,74, 533,05 et 1 233,05 respectivement. Écarter ces plans. Pour E6, C autorise 5 199 unités d’achat pour 2 799,93. Les 24 908,32 unités perdues restent une estimation conditionnelle.
- La sensibilité au délai n’est pas monotone. Les dates F5, les regroupements par date et les décisions entières sont recalculés. Ne pas conclure qu’un retard est avantageux.

Le WAPE global F2 à 30 jours atteint 85,01 %. Les variations sont des hypothèses, sans interprétation probabiliste. Les ventes UCI représentent la demande satisfaite. Les coûts, stocks, délais, capacités et priorités de démonstration sont simulés. Aucune performance commerciale n’est observée ici. Les erreurs de solveur sans plan validé interrompent la comparaison. En cas de dépassement du délai, seul un plan admissible contrôlé peut être affiché avec statut réalisable.

## Reproduction

Exécuter `python -m scripts.evaluate_phase7` dans l’environnement du projet. Le script lit les dernières prévisions de la base de test, sans écriture. Une nouvelle exécution F2 peut changer les résultats. L’historique conserve séparément l’instantané, les paramètres et les résultats. Pour rejouer une archive avec le code de cette version, utiliser `load` de `src.simulation.service`, reconstruire Scenario et Options à partir des paramètres archivés (convertir les listes de SKU, de poids et de priorités en tuples), puis appeler `run` avec le budget en centimes et la limite enregistrée.
