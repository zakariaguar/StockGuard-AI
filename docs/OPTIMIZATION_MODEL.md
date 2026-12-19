# F6 — Optimisation des commandes sous budget

## Question de décision

Quelles quantités du plan indicatif F5 financer avec une enveloppe unique sur 7, 14 ou 30 jours ? Les dates proposées par F5 restent fixes. Le scénario de référence conserve les mêmes stocks, réservations, réceptions déjà engagées et prévisions, sans nouvel achat. Les dépenses passées sont hors budget. Il s’agit d’une optimisation déterministe par rapport aux données disponibles.

## Données et chronologie

Pour le produit i, H est le nombre de jours après la dernière vente du magasin. Le jour 0 est le 9 décembre 2011 dans cette démonstration. F3 fournit le disponible initial $S_{i0}$ (physique moins réservé), les réceptions confirmées par la règle métier $R_{it}$ et la prévision $D_{it}$. Les statuts pending et in_transit sont inclus une fois par référence et produit si la commande a déjà été passée et si la livraison est future. Les commandes échues restent à vérifier. Une commande F5 passée en fin de jour $o_i$ avec délai $L_i$ est utilisable en début de jour $a_i=o_i+L_i+1$, avant les ventes.

Les prix $p_i$, coûts $c_i$ et montants financiers sont en centimes entiers dans le modèle. La marge unitaire vaut $m_i=p_i-c_i$. Les quantités vendues peuvent être fractionnaires car elles résultent de prévisions. Une absence de prévision F2H complète, un inventaire incohérent, un coût non positif ou une date inexploitable excluent la référence avec un motif. Un produit exploitable sans besoin reste dans les indicateurs avec achat nul. Sans fournisseur associé, aucun minimum financier n’est applicable. Un fournisseur référencé mais introuvable dans le magasin provoque une exclusion.

## Stock et ventes

Pour une décision $q_i$, calculer chaque jour

$$
A_{it}=S_{i,t-1}+R_{it}+q_i\,\mathbf{1}_{t=a_i},\qquad
V_{it}=\min(A_{it},D_{it}),\qquad
S_{it}=A_{it}-V_{it},\qquad U_{it}=D_{it}-V_{it}.
$$

$U$ est perdu définitivement. Aucun reliquat client ne se reporte au lendemain. Les ventes sont servies dès que possible, même à marge négative. Le moteur utilise la projection F3 pour le scénario initial puis pour contrôler le plan final.

### Réduction exacte du nombre de variables

Une seule réception supplémentaire est permise par produit. Soit $K_i=\sum_{t=a_i}^H U^0_{it}$ le cumul des pertes **sans achat** à partir de la réception possible. Avant réception, le stock supplémentaire est nul. À réception il vaut $q_i$. À chaque jour suivant, chaque unité supplémentaire ne peut servir que la part de demande que le stock de référence aurait perdue. Le supplément restant est donc réduit de la perte de référence, avec un plancher de zéro. Par récurrence, le gain total de ventes vaut exactement $z_i=\min(q_i,K_i)$. Il ne dépend pas des pertes antérieures. Le reliquat $q_i-z_i$ s’ajoute au stock final.

Ce résultat suppose des ventes perdues, des réceptions fixes et aucune péremption, substitution ou cession. Il permet de supprimer les variables journalières du MILP. Les épuisements restent évalués quotidiennement.

## Variables et contraintes

- $n_i$ est un nombre entier non négatif de lots, $q_i=b_i n_i$ la quantité commandée. Le conditionnement $b_i$ vaut 1 en l’absence de champ dédié dans le schéma. Le moteur accepte des multiples explicites.
- $y_i$ est binaire, avec $\ell_i y_i\le q_i\le M_i y_i$. Le minimum $\ell_i$ ne s’applique qu’à une commande active. $M_i$ borne le besoin F5 par le maximum produit, le conditionnement et la capacité.
- Pour chaque jour, disponible avant vente plus réservations $\le$ capacité si connue. Le stock avant vente croît au sens large avec l’achat. Une recherche dichotomique par rejeu F3 donne donc le plus grand lot admissible. Un dépassement initial impossible à corriger par un achat est signalé.
- Par panier $g$ (même fournisseur, même date de commande), $x_g$ binaire et $F_g x_g\le\sum_{i\in g}c_i q_i\le \min(B,\sum_{i\in g}c_i M_i)x_g$. Les paniers dont le maximum est inférieur à $F_g$ sont écartés avant résolution.
- Budget total $\sum_i c_i q_i\le B$. Aucun taux minimal d’utilisation. Le plan nul est admissible pour les entrées valides.
- Pour $0<K_i<M_i$, ajouter un binaire $h_i$ et imposer $0\le z_i\le K_i$, $z_i\le q_i$, $z_i\ge q_i-(M_i-K_i)h_i$, $z_i\ge K_i h_i$. Si $h_i=0$, $z_i=q_i$. Sinon $z_i=K_i$. Les cas $K_i=0$ et $K_i\ge M_i$ sont directs. La relation reste exacte pour une marge négative.

## Objectifs

Les parties constantes sans achat sont omises dans le solveur puis rétablies dans les indicateurs.

1. **A — marge.** Maximiser $G_A=\sum_i m_i z_i$. La marge totale publiée est $\sum_{it}m_i V_{it}$. Le chiffre d’affaires est $\sum_{it}p_i V_{it}$. La dépense d’achat est $\sum_i c_i q_i$. Les unités invendues ne génèrent aucune marge.
2. **B — service.** Maximiser $G_B=\sum_i z_i$, ce qui minimise $\sum_{it}U_{it}$ à prévisions fixées. Le nombre de références épuisées est un autre indicateur.
3. **C — priorité.** Maximiser $G_C=\sum_i w_i(z_i+\rho r_i)$. Les coefficients des niveaux 1 à 5 valent par défaut 1, 2, 3, 4 et 5. Avec $d_i=\max(0,SS_i-S^0_{iH})$, la réserve restaurée est $r_i=\min(q_i,K_i+d_i)-z_i$. La même linéarisation s’applique. La valeur souple $\rho$ est réglable entre 0 et 1, nulle par défaut. La sécurité intervient déjà dans F5 et ne crée jamais une obligation d’achat. Le service pondéré affiché est $100\sum_{it}w_i V_{it}/\sum_{it}w_i D_{it}$, hors bonus de réserve, indéfini sans demande.
4. **D — équilibre.** Pour chaque critère j, calculer l’amplitude $T_j=\sum_i |G_{ji}(M_i)|$ sur la boîte des quantités éligibles avant la contrainte budgétaire. Chaque contribution étant monotone sur son intervalle, cette expression représente l’écart entre les deux extrêmes indépendants. Maximiser $\sum_{j:T_j>0}\alpha_j G_j/T_j$. Le décalage par le minimum serait constant et n’affecte pas le choix. Un terme d’amplitude nulle n’influence pas la décision. Les poids 40 %, 35 %, 25 % donnent un léger avantage à la marge, suivi du volume servi et des priorités. Ils sont modifiables et doivent totaliser 100 %. Les poids sont multipliés par une constante commune pour la stabilité numérique.

### Résolution et validation

PuLP 4.3.1 et HiGHS 1.16.1, écarts absolu et relatif demandés nuls. Une première passe maximise le score. Une seconde minimise la dépense à score au moins égal au meilleur score moins $10^{-7}$ en unités internes. Le temps est partagé entre les passes. Une quantité à plus de $10^{-6}$ de l’entier le plus proche est rejetée. Après chaque solution, vérifier en centimes le budget et les paniers, les lots, les dates, les stocks, la capacité et les ventes par rejeu. Le statut optimal exige deux passes optimales contrôlées. Une interruption peut laisser un plan réalisable sans certificat. Une erreur ou une limite sans solution validée ne produit pas de plan enregistrable. Une irréalisabilité est anormale dans le modèle standard puisque tous les achats sont facultatifs.

## Exemple vérifiable

Disponible nul, demandes 8, 2, 2 et réception existante de 3 unités au deuxième jour. Une nouvelle commande passée en jour 0 avec délai 1 arrive au deuxième jour. Sans achat, pertes 8, 0, 1. Avec un budget permettant trois unités et un minimum d’une unité, une seule vente supplémentaire est possible. Avec une marge positive, A retient une unité après départage. La perte initiale de 8 demeure. Acheter trois unités n’ajouterait aucune vente supplémentaire.

## Expérience de démonstration du 19 décembre 2026

35 références sélectionnées, série F2H-5BC9AA4F8F de stockguard_ai_test, 30 jours, paramètres par défaut. Les ventes historiques UCI sont observées. Stocks, coûts, priorités, seuils et délais sont simulés. Toutes les valeurs financières sont des unités monétaires simulées. Sans nouvel achat, 46 368,71 unités servies, 16 641,02 perdues, 16 épuisements, service pondéré 76,23 %, chiffre d’affaires 62 889,75 et marge 27 607,35.

F5 propose 8 656 unités sur 18 références pour 7 260,73. Les paniers de 20725, 21790, 22382 et 84879 ont des plafonds de 69,36, 95,00, 84,75 et 293,25, sous leurs minima respectifs de 250, 150, 300 et 300. Les dates F5 sont fixes. Après filtrage, 14 références, 7 880 unités, plafond de 6 718,37. Les budgets sont les fractions de ce montant arrondies au centime supérieur en cas de demi-centime.

Chaque ligne est optimale selon les deux passes. Les temps en secondes sont ceux de l’appel à l’optimiseur, hors lectures SQL et affichage. Les pourcentages de service sont pondérés. Ép. compte les références atteignant un stock disponible nul au moins une fois.

| Budget | Stratégie | SKU | Unités | Dépense | Marge | Servies | Perdues | Ép. | Service % | s |
|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 679,59 | A | 6 | 2534 | 1679,57 | 29390,68 | 48902,71 | 14107,02 | 16 | 79,66 | 0,220 |
| 1 679,59 | B | 5 | 3420 | 1679,21 | 29158,14 | 49788,71 | 13221,02 | 16 | 80,81 | 0,344 |
| 1 679,59 | C | 4 | 2952 | 1679,56 | 29047,99 | 49320,71 | 13689,02 | 16 | 81,37 | 0,238 |
| 1 679,59 | D | 6 | 3366 | 1679,57 | 29090,28 | 49734,71 | 13275,02 | 16 | 81,25 | 0,348 |
| 3 359,19 | A | 10 | 4899 | 3359,15 | 30855,75 | 51267,71 | 11742,02 | 16 | 82,29 | 0,884 |
| 3 359,19 | B | 9 | 5557 | 3358,99 | 30706,11 | 51925,71 | 11084,02 | 16 | 83,81 | 0,291 |
| 3 359,19 | C | 9 | 5164 | 3359,17 | 30416,08 | 51532,71 | 11477,02 | 16 | 84,20 | 0,445 |
| 3 359,19 | D | 9 | 5545 | 3359,01 | 30719,79 | 51913,71 | 11096,02 | 16 | 83,81 | 0,208 |
| 5 038,78 | A | 13 | 6436 | 5038,77 | 32053,02 | 52804,65 | 10205,08 | 15 | 85,12 | 0,360 |
| 5 038,78 | B | 13 | 6832 | 5038,34 | 32006,01 | 53200,71 | 9809,02 | 16 | 85,60 | 0,272 |
| 5 038,78 | C | 10 | 6121 | 5038,70 | 31552,34 | 52489,65 | 10520,08 | 15 | 86,23 | 0,243 |
| 5 038,78 | D | 12 | 6829 | 5038,65 | 31995,79 | 53197,65 | 9812,08 | 15 | 85,77 | 0,215 |
| 6 718,37 | A | 14 | 7639 | 6591,51 | 33097,15 | 54006,80 | 9002,93 | 15 | 87,20 | 0,160 |
| 6 718,37 | B | 14 | 7639 | 6591,51 | 33097,15 | 54006,80 | 9002,93 | 15 | 87,20 | 0,168 |
| 6 718,37 | C | 14 | 7639 | 6591,51 | 33097,15 | 54006,80 | 9002,93 | 15 | 87,20 | 0,139 |
| 6 718,37 | D | 14 | 7639 | 6591,51 | 33097,15 | 54006,80 | 9002,93 | 15 | 87,20 | 0,176 |

À 50 %, D perd 12 unités de plus que B mais dégage 13,68 de marge supplémentaire estimée. À 75 %, B sert le plus d’unités et laisse 16 épuisements contre 15 pour D. À 100 %, les quatre stratégies atteignent les mêmes indicateurs avec 126,86 de budget non utilisé. Ce solde ne mesure aucune économie commerciale réalisée.

## Limites et reproductibilité

Le WAPE du test global à 30 jours est de 85,01 %. 34 produits sur 35 atteignent le seuil de vigilance de 50 %. Les performances sont conditionnelles aux prévisions fournies. Ce calcul n’est pas une mesure sur des ventes futures observées. Les ventes UCI mesurent la demande satisfaite d’un sous-ensemble choisi sur toute la période. Il n’y a ni probabilités de rupture, ni transport, coûts fixes, coûts de détention ou trésorerie journalière. Les capacités sont indépendantes par produit. Les dates et le plafond F5 peuvent empêcher des achats utiles à plus long terme. Aucun regroupement interdate ou fractionnement des ordres n’est décidé. Un optimum ne vaut que pour cette formulation.

Depuis la racine, exécuter `python -m scripts.evaluate_phase6` dans le venv. Le script vérifie la base dédiée et lit une seule fois les séries F2H courantes. Des réimportations ou de nouvelles prévisions peuvent modifier le résultat. Les tests comparent aussi les quatre scores et le coût minimal à une énumération exhaustive de 100 plans candidats avant filtrage du budget.
