# F9 — Comparer des politiques de stock

## Protocole reproductible

Depuis la racine, lancer `.\.venv\Scripts\python.exe -B -m scripts.evaluate_phase8`. Le script vérifie stockguard_ai_test et lit le magasin DEMO-STORE-01. Il attend la démo F1 avec 35 références, 19 630 ventes journalières et ses prévisions F2H complètes à 30 jours. Mesures ci-dessous obtenues avec F2H-5BC9AA4F8F, origine 2011-12-09, Python 3.15.2, PuLP 4.3.1 et HiGHS 1.16.1. Le script émet un JSON avec résultats par produit et totaux, paramètres, trajectoires et chronométrages. Les plans à égalité peuvent dépendre du solveur. Conserver l’export et la version des données.

La page 09 propose les horizons 7, 14 et 30, les stratégies A à D, le choix des politiques et deux exports CSV plus un dossier JSON. Le contexte magasin vient de la session ou de la démonstration par défaut. Les flux sont isolés par magasin. Aucune commande transmise ni table détournée. Les paramètres financiers et physiques UCI sont simulés. Le WAPE global UCI de 85,01 % limite fortement la portée des résultats.

## Décisions et arbitre commun

Une seule nouvelle commande par produit au plus. Pas de révision après observation du futur. Chaque plan dispose du même historique arrêté en clôture, des mêmes références, stocks, réservations, échéances, coûts, prix, lots, plafonds et contraintes de panier. Le budget est en centimes. Un achat en fin de jour t arrive avant les ventes du jour t + délai + 1. Les commandes engagées sont dédupliquées et reçues une seule fois. Les pertes ne sont pas reportées. Hors horizon de réception, aucun nouvel achat.

- P1 approxime une gestion manuelle. Rythme fixe r = moyenne des 28 derniers jours actifs disponibles × fraction hebdomadaire ouverte. Dès que le disponible projeté à rythme constant plus les réceptions du délai atteint ou passe sous sécurité + plafond(r × délai), commander sept jours de rythme arrondis au lot, au moins le minimum. Classement par date, priorité décroissante puis référence.
- P2 utilise la moyenne mobile récursive des sept derniers jours actifs disponibles et le calendrier de fermeture. Elle partage la règle F5 de point de commande, tension accessible et cible à sept jours. Tri par date, priorité décroissante, pertes récupérables par centime décroissantes puis référence.
- P1 et P2 regroupent les lignes par fournisseur et date dans l’ordre de leur première apparition. Chaque panier prend successivement la quantité maximale admissible et finançable par lots entiers. Si le minimum financier n’est pas atteint, le panier est abandonné et le budget reste disponible. Cette heuristique ne recherche pas toutes les combinaisons.
- P3 utilise F2, F3, F4, F5 et F6. Stratégie D par défaut avec marge, demande servie et priorité normalisées à 40/35/25. A privilégie la marge, B la demande, C la priorité. Voir [le MILP](OPTIMIZATION_MODEL.md).
- H reprend les mêmes objets F2/F5 et les mêmes bornes que P3 avec l’allocation gloutonne de P2. Seul l’arbitrage change. H sert à isoler F6.

Le simulateur rejoue les quantités et dates figées contre une trajectoire commune et contrôle les contraintes à réception. Une éventuelle violation est visible. Les produits sans entrées exploitables sont exclus de tous les plans et signalés. Les prévisions de décision et la demande de référence figurent dans inputs. La référence prospective est F2 puis F2 × 1,30 sans prévenir les décideurs. Cela peut avantager P3 et H, particulièrement sans choc.

## Indicateurs

Budget consommé = somme des quantités commandées × coûts, solde = budget moins dépense. Demande servie = demande moins pertes. Service = 100 × somme servie / somme demandée. La version pondérée multiplie chaque terme par la priorité de 1 à 5. Taux indéfini si dénominateur nul. Les colonnes shortage, short_days et outage_days comptent les références, jours-produit et jours distincts avec pertes. empty indique l’épuisement même sans perte. below compte les références sous sécurité à la fin. inventory_value valorise le disponible final au coût. capital valorise sa seule part excédentaire selon F4 au rythme de la trajectoire commune. Chiffre d’affaires = unités servies × prix. Marge commerciale = unités servies × (prix − coût), hors frais et fiscalité. Aucune estimation de bénéfice net ou de ROI.

Exemple de contrôle unitaire avec 12 unités et sept jours à deux unités sans livraison. Les 12 ventes représentent 19,20 à 1,60 l’unité. Deux unités perdues le dernier jour, service 85,71 %. Une réception de deux unités au troisième jour suffit pour atteindre 100 %.

## Résultats mesurés

Toutes les lignes sont réalisables. Les dix résolutions P3 ont atteint le statut Optimal. Le tableau donne le service en pourcentage sur 35 références.

| Budget | Choc | P1 | P2 | P3 | H |
|---:|---:|---:|---:|---:|---:|
| 1 750 | 0 | 77,46 | 77,55 | 79,10 | 77,55 |
| 3 500 | 0 | 80,17 | 81,74 | 82,63 | 81,74 |
| 5 250 | 0 | 81,60 | 82,68 | 84,62 | 83,71 |
| 7 000 | 0 | 82,88 | 82,68 | 85,71 | 85,71 |
| 1 750 | +30 % | 66,40 | 66,47 | 67,48 | 66,47 |
| 3 500 | +30 % | 68,82 | 69,69 | 70,20 | 69,69 |
| 5 250 | +30 % | 70,67 | 72,16 | 71,73 | 71,20 |
| 7 000 | +30 % | 72,35 | 75,47 | 72,57 | 72,78 |

Détail normal à 3 500 unités monétaires simulées.

| Plan | Dépense | Achat | Non servi | Service pondéré (%) | Réf. avec pertes | Jours-produit | Stock final | Marge |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P1 | 3 498,26 | 4 688 | 12 491,84 | 81,69 | 14 | 172 | 35 778,11 | 30 349,48 |
| P2 | 3 498,63 | 5 299 | 11 503,87 | 82,98 | 15 | 150 | 35 401,13 | 30 651,40 |
| P3 | 3 499,74 | 5 697 | 10 944,02 | 83,96 | 15 | 171 | 35 239,29 | 30 838,36 |
| H | 3 498,75 | 5 346 | 11 504,87 | 82,90 | 15 | 155 | 35 449,13 | 30 632,91 |

À 3 500, F6 apporte face à H 560,85 unités servies et 205,45 de marge estimée pour 0,99 de dépense en plus, avec 16 jours-produit de pertes supplémentaires. P2 limite mieux leur durée. À 7 000 sans choc, H et P3 ont même service et même marge de 33 097,15 mais des dépenses de 6 718,37 et 6 591,51. Sous choc à ce budget, H dépasse P3 en service et en marge (36 655,57 contre 36 572,37). Aucun des dix couples H/P3 n’a exactement les mêmes quantités par produit.

## Backtesting

Règle fixée avant mesure, deux dernières fenêtres complètes disjointes de 30 jours à partir de la dernière date disponible. Une date sans activité hors fermeture connue empêche de retenir la fenêtre. Un samedi de démo est fermé sauf observation. Un article déjà connu absent sur jour actif vaut zéro vente. Les produits apparus après la décision sont exclus. Les quantités futures n’entrent ni dans F2 ni dans les paramètres simulés. Le protocole interne F2 garde ses propres validation et test antérieurs à chaque décision.

Chaque fenêtre repart à neuf. Soit m la moyenne arrondie au supérieur des 28 derniers jours actifs disponibles, au moins 1. Stock 6m, sécurité 2m, capacité 40m, seuil de couverture 21 jours, délai 3, priorité 3, coût 1, prix 1,60, lot et minimum 1, fournisseur commun sans minimum financier, sans réservation ni commande engagée. Ces constantes indépendantes du futur isolent l’effet des quantités et dates. Elles réduisent la diversité économique du problème. Chaque politique dépense ici 3 500 pour 3 500 unités.

| Période incluse en 2011 | Politique | Service (%) | Pertes | Jours-produit | Marge |
|---|---|---:|---:|---:|---:|
| 11 oct. au 9 nov. | P1 / P2 | 30,02 | 38 711 | 509 / 574 | 9 966,00 |
| 11 oct. au 9 nov. | P3 / H | 29,52 | 38 992 | 557 / 564 | 9 797,40 |
| 10 nov. au 9 déc. | P1 / P2 | 23,76 | 50 821 | 669 / 724 | 9 505,20 |
| 10 nov. au 9 déc. | P3 / H | 23,76 | 50 821 | 718 / 725 | 9 505,20 |

Sur la première fenêtre P3 termine avec 281 unités disponibles contre zéro pour P1 et P2. Sur la seconde tous finissent à zéro. F6 ne gagne ni service global ni marge sur H dans ces fenêtres mais réduit les jours-produit de pertes de sept dans chacune. Une seule commande, le petit stock de départ et le budget strict limitent fortement le service. Ne pas comparer directement ces taux aux projections sur un stock différent.

Durées observées, 11,32 s pour la préparation et les 32 projections puis 261,76 et 232,79 s pour les deux fenêtres avec réentraînement. Total F9 de 505,90 s. Le temps par ligne couvre l’allocation et le rejeu après préparation. Les durées varient selon la machine. Le script inclut aussi [un exemple F8](EXPLAINABILITY_MODEL.md).

## Synthèse pour le jury

Une décision mathématiquement optimale peut se tromper sur les ventes futures. L’expérience H sépare ce qui relève du solveur de ce qui relève de la prévision. Les niveaux de service historiques inférieurs ou égaux aux règles simples empêchent de conclure à une supériorité générale. Les ventes observées ne mesurent pas les demandes perdues. La cohorte UCI de 35 références actives a été présélectionnée sur l’ensemble du jeu, ce qui limite la portée externe même avec des entraînements chronologiques. Deux périodes proches de Noël ne suffisent pas à établir un effet statistique ou commercial.
