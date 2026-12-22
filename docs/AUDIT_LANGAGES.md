# StockGuard AI · audit des langages et de la répartition des traitements

**Conclusion** — L’estimation Python sur la branche `codex/react-migration` progresse de **68,85 % à 69,93 %** avec les tests, et de **60,34 % à 61,59 %** hors tests. L’objectif de 90 % sur l’ensemble du livrable reste hors de portée d’une refactorisation raisonnable à interface constante. La méthode d’évaluation et le périmètre doivent être confirmés par l’encadrant.

## Méthode

Les tableaux se lisent **avant → après**. La référence antérieure à toute modification est le commit `2694ce89958b7c8870084b83c2948b025cee6dce`, sauvegardé sous le tag annoté `backup/pre-python-refactor-2694ce8`. La seconde mesure porte sur les sources de la révision qui ajoute ce rapport. Aucun changement de classification Git.

- Les octets et lignes physiques sont mesurés dans les objets Git, sans les conversions de fin de ligne prévues par Windows. Pour les reproduire, utiliser `git ls-tree -rl <révision>` pour les tailles et lire les blobs avec `git cat-file`. Les fichiers TS et TSX sont regroupés, les MJS sont comptés en JavaScript.
- Le périmètre brut inclut également les scripts SQL et les SVG. Les fichiers de configuration, jeux de données CSV, documents, images binaires, environnements locaux, dépendances et builds sont hors périmètre. Les tests comprennent les dossiers `tests/`, les scripts `scripts/check_*` et `scripts/chrome_driver.py`. Le second calcul les exclut uniquement du décompte.
- ¹ Estimation des lignes de code hors lignes vides, commentaires seuls et docstrings Python. Analyse Python avec AST et tokenize, suppression des blocs de commentaires et lignes de commentaires pour les autres formats. Ce comptage physique dépend du formatage.
- ² Reconstitution locale de la [méthode GitHub Linguist](https://github.com/github-linguist/linguist/blob/main/docs/how-linguist-works.md) à partir des tailles Git. Les octets Python, TypeScript, JavaScript, CSS et HTML forment ici le dénominateur. Les données SQL et SVG sont exclues. Le binaire officiel n’était pas disponible. Les heuristiques et versions de Linguist peuvent faire varier le résultat. La barre GitHub publique porte sur la branche par défaut `main`, restée inchangée. Un contrôle indépendant peut être fait avec `github-linguist --breakdown` sur les deux révisions.

### Tests inclus

| Langage | Fichiers | Lignes physiques | Lignes de code¹ | Octets | % octets bruts | % lignes de code¹ | % Linguist² |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 88 → 90 | 9 308 → 9 520 | 7 865 → 8 038 | 413 337 → 423 456 | 66,983 → 68,050 | 73,864 → 74,488 | 68,848 → 69,928 |
| TypeScript | 32 → 32 | 2 017 → 1 995 | 1 943 → 1 918 | 154 580 → 150 052 | 25,050 → 24,114 | 18,248 → 17,774 | 25,748 → 24,779 |
| JavaScript | 2 → 2 | 87 → 87 | 81 → 81 | 4 208 → 4 208 | 0,682 → 0,676 | 0,761 → 0,751 | 0,701 → 0,695 |
| CSS | 3 → 3 | 486 → 481 | 478 → 473 | 27 514 → 27 120 | 4,459 → 4,358 | 4,489 → 4,383 | 4,583 → 4,479 |
| HTML | 1 → 1 | 17 → 17 | 16 → 16 | 723 → 723 | 0,117 → 0,116 | 0,150 → 0,148 | 0,120 → 0,119 |
| SQL | 3 → 3 | 293 → 293 | 260 → 260 | 15 055 → 15 055 | 2,440 → 2,419 | 2,442 → 2,409 | exclu → exclu |
| SVG | 5 → 5 | 5 → 5 | 5 → 5 | 1 657 → 1 657 | 0,269 → 0,266 | 0,047 → 0,046 | exclu → exclu |

Total brut de 134 → 136 fichiers, 12 213 → 12 398 lignes physiques, 10 648 → 10 791 lignes de code et 617 074 → 622 271 octets. Total retenu pour Linguist de 600 362 → 605 559 octets.

### Hors tests

| Langage | Fichiers | Lignes physiques | Lignes de code¹ | Octets | % octets bruts | % lignes de code¹ | % Linguist² |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 71 → 73 | 6 258 → 6 417 | 5 273 → 5 397 | 278 096 → 285 284 | 58,225 → 59,448 | 66,119 → 66,886 | 60,336 → 61,593 |
| TypeScript | 32 → 32 | 2 017 → 1 995 | 1 943 → 1 918 | 154 580 → 150 052 | 32,364 → 31,268 | 24,364 → 23,770 | 33,538 → 32,396 |
| JavaScript | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0,000 → 0,000 | 0,000 → 0,000 | 0,000 → 0,000 |
| CSS | 3 → 3 | 486 → 481 | 478 → 473 | 27 514 → 27 120 | 5,761 → 5,651 | 5,994 → 5,862 | 5,969 → 5,855 |
| HTML | 1 → 1 | 17 → 17 | 16 → 16 | 723 → 723 | 0,151 → 0,151 | 0,201 → 0,198 | 0,157 → 0,156 |
| SQL | 3 → 3 | 293 → 293 | 260 → 260 | 15 055 → 15 055 | 3,152 → 3,137 | 3,260 → 3,222 | exclu → exclu |
| SVG | 5 → 5 | 5 → 5 | 5 → 5 | 1 657 → 1 657 | 0,347 → 0,345 | 0,063 → 0,062 | exclu → exclu |

Total brut de 115 → 117 fichiers, 9 076 → 9 208 lignes physiques, 7 975 → 8 069 lignes de code et 477 625 → 479 891 octets. Total retenu pour Linguist de 460 913 → 463 179 octets.

## Diagnostic et interventions

| Dossier | Fichiers | Lignes physiques | Octets bruts |
|---|---:|---:|---:|
| `frontend/` | 43 → 43 | 2 612 → 2 585 | 188 682 → 183 760 |
| `frontend/src/pages/` | 14 → 13 | 1 069 → 1 016 | 96 349 → 92 186 |
| `frontend/src/components/` | 8 → 9 | 480 → 506 | 33 274 → 32 577 |
| `src/` | 61 → 63 | 5 773 → 5 932 | 257 607 → 264 795 |

La majeure partie du TypeScript se trouve dans les pages. Le rendu bilingue, les contrôles, la navigation, l’accessibilité, les états de chargement et la mise en page constituent une part structurelle du client. Les modèles de prévision, la projection du stock, le solveur, les simulations et les comparaisons étaient déjà en Python. Les calculs des écarts F9, par exemple, sont exécutés par `benchmark`. La sélection interactive d’une fenêtre reste côté navigateur.

| Constat initial | Traitement après refactorisation |
|---|---|
| Le catalogue joignait plusieurs listes dans le navigateur. | `src/application/catalogue.py` effectue les jointures par magasin et le calcul du disponible en SQLAlchemy. `details=true` enrichit une page. Les appels simples gardent leur contrat. |
| Le centre d’alertes reparcourait les listes et décodait les instantanés. | Le service extrait le motif et groupe les alertes par état et niveau sur l’ensemble filtré. Les compteurs arrivent avec la première page. |
| Le tableau de bord et F2 alignaient deux fois les courbes. | `src/application/indicators.py` fournit dates, observations, prévisions et coupure. Les inconnues restent absentes. F2 valide le seuil WAPE et signale les valeurs inconnues ou au-dessus du seuil, égalité comprise. |
| Les pages F3–F5 et le volet d’analyse classaient séparément les produits et les jours. | Python renvoie des listes ordonnées de SKU, les groupes du tableau de bord et l’état quotidien du stock. La création des alertes utilise toujours les données métier initiales. |
| Le client reclassait le budget et les variables du modèle et découpait une phrase pour obtenir le verdict. | Classement F6 en direct et sur archive, importance F8, titre explicite de décision et dictionnaire des libellés de décision fournis par FastAPI. |

Les composants `DemandChart`, `Plot`, `Weights`, `ProjectionCells` et `DeliveryTrack` sont partagés. Les hooks `useCollection` et `usePortfolio` centralisent le chargement et la pagination ou la requête de projection. Les tableaux réutilisent `Grid`. Les filtres locaux, le formatage par langue, les contrôles immédiats du formulaire et les exports de la vue courante restent dans React. Les exports CSV complets des routes analytiques et les validations de référence restent dans FastAPI. La page non routée `Diagnostic.tsx` et les styles des anciens liens désactivés ont été retirés. Le témoin de connexion actif est conservé.

Les nouveaux champs analytiques accompagnent les champs existants pour assurer la compatibilité des consommateurs. Cette décision augmente la taille de certaines réponses. La récupération successive de toutes les pages reste un point à surveiller pour les catalogues volumineux.

## Seuil académique

Pour P octets Python et N octets des autres langages retenus, P / (P + N) ≥ 0,90 équivaut à N ≤ ⌊P / 9⌋. Le tableau suppose P constant. La dernière colonne montre l’autre hypothèse, à N constant.

| Périmètre | P | N | N maximal | Réduction nécessaire | Python supplémentaire à N constant |
|---|---:|---:|---:|---:|---:|
| Avant, tests inclus | 413 337 | 187 025 | 45 926 | 141 099 (75,44 %) | 1 269 888 |
| Après, tests inclus | 423 456 | 182 103 | 47 050 | 135 053 (74,16 %) | 1 215 471 |
| Avant, hors tests | 278 096 | 182 817 | 30 899 | 151 918 (83,10 %) | 1 367 257 |
| Après, hors tests | 285 284 | 177 895 | 31 698 | 146 197 (82,18 %) | 1 315 771 |

Même après refactorisation, les pages seules représentent 92 186 octets, presque le double du budget total admissible. Ajouter du volume sans justification fonctionnelle irait à l’encontre de l’objectif pédagogique.

| Option | Estimation | Avantage | Limite |
|---|---|---|---|
| Évaluation académique séparée du noyau `src/` et du client | 100 % Python des sources de `src/`, 69,93 % pour le projet complet | L’encadrant peut vérifier indépendamment les algorithmes et l’API tout en examinant tout le client. | Nécessite l’accord explicite sur le périmètre. |
| Continuer à mutualiser les composants React et les formulaires | 72,10 à 74,40 % si N diminue encore de 10 à 20 % à P constant | Conserve l’interface et la pile. | Hypothèse de sensibilité, aucune garantie de gain. Même une baisse de 50 % donne 82,30 %. |
| Repenser en profondeur la présentation avec un client beaucoup plus réduit | 90 % à P actuel uniquement sous 47 051 octets non Python | Possible en théorie avec un périmètre d’interface différent. | Oblige à revoir le design, les interactions ou la technologie. Nécessite une décision distincte. |

## Vérifications

- **189 tests Python réussis** avec MySQL, contre 187 tests préexistants. Un avertissement de dépréciation Starlette/httpx. Les contrats supplémentaires couvrent notamment les alertes paginées, la résolution, l’isolation et les jointures. Les assertions couvrent aussi les groupes et trajectoires à 7, 14 et 30 jours.
- **8 tests frontend réussis**. `npm --prefix frontend run build` valide TypeScript puis Vite. Le module différé des graphiques représente 546,98 kB minifiés et déclenche l’avertissement de taille de Vite.
- **Chrome** sur le build et un serveur privé relié à `stockguard_ai_test`. Les parcours de `scripts/check_business.py` couvrent le catalogue, les prévisions, les projections, les décisions, les comparaisons, les alertes et les préférences. Le mode I a confirmé cinq CSV dans un magasin temporaire, puis entraîné F2 sur 140 jours et vérifié F5 et F7. Les transactions ont été annulées à la fin. Le parcours de `scripts/check_react.py` a été exécuté sur ce même type de serveur isolé pour éviter les ports occupés. Français, anglais, clair, sombre, largeurs de 390 à 1 920 pixels, changement de thème, reconnexion et reprise après échec contrôlés.
- **Comparaison scientifique** sur les mêmes entrées UCI. Les huit réponses de référence hors simulation concordent après retrait des champs de présentation ajoutés et des chronométrages. Pour F7, un premier écart d’empreinte a conduit à rejouer directement le service du commit de sauvegarde. Seuls les temps `seconds`, `solver` et `transform_seconds` différaient. Cette vérification porte sur les cas rejoués et ne constitue pas une preuve pour tous les scénarios.
- **Repères** à 30 jours, demande 63 009,7319, service sans achat 73,5898 %, 18 références à risque, 9 en surstock et 8 656 unités proposées. F6 optimal, 3 499,74 dépensés, 10 produits retenus. F9, service P1 80,1747 %, P2 81,7427 %, P3 82,6312 %, H 81,7411 %.
- **Intégrité** vérifiée en lecture seule. Les 12 tables de test relues par identifiant ont conservé la même empreinte SHA-256 des lignes avant et après les tests, `ca6c0865df24e58b807b56ffe3ddf78b24af7fb703db91e50c8dc7cc6f20eaaa`. La démo conserve 35 produits et 19 630 ventes journalières. La mesure porte sur les données, hors compteurs internes d’auto-incrément. Aucune écriture sur la base principale ni modification de `.env`.
