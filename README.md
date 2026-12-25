# StockGuard AI

**Que commander, quand et avec quel budget ?** StockGuard AI aide les commerçants à repérer les ruptures à venir, à limiter le capital immobilisé dans les surplus et à préparer une liste d’achats à partir de leurs propres ventes.

L’application web propose un espace privé par magasin, en français et en anglais, en mode sombre ou clair. Chaque compte démarre vide. Le commerçant choisit sa devise et consulte les résultats sur ordinateur, tablette ou téléphone.

**Disponibilité** — Recette locale effectuée. La publication HTTPS attend un hébergement et une base MySQL dédiée. Aucun lien public n’est encore vérifié.

![Tableau de bord du magasin synthétique dans Chrome](docs/merchant/dashboard.png)

## Du premier fichier à la décision

1. **Importer et consulter** les fournisseurs, produits, ventes, stocks et commandes en CSV ou Excel. L’aperçu signale les erreurs avant l’enregistrement.
2. **Prévoir les ventes** par produit ou pour le magasin sur 7, 14 et 30 jours, avec une indication de fiabilité quand elle est mesurable.
3. **Anticiper les ruptures** et leurs dates probables.
4. **Identifier les surplus** et leur valeur.
5. **Préparer les réapprovisionnements** par fournisseur, quantité, coût et échéance.
6. **Répartir un budget** selon quatre objectifs et exporter une liste d’achats.
7. **Simuler six situations** sans modifier les stocks réels.
8. **Comprendre chaque conseil** à partir des données qui le motivent.
9. **Comparer les stratégies** classique et optimisée dans les mêmes conditions. Une commande en cours ne suffit pas pour déduire les habitudes d’achat.

Les captures utilisent un magasin synthétique temporaire. Les montants illustrent les calculs sur cet exemple uniquement.

| Contrôle avant enregistrement | Simulation |
| --- | --- |
| ![Aperçu des produits](docs/merchant/preview.png) | ![Comparaison des situations](docs/merchant/simulation.png) |

[Inscription](docs/merchant/registration.png) · [Import guidé](docs/merchant/import.png) · [Prévisions](docs/merchant/forecasts.png) · [Réapprovisionnement](docs/merchant/replenishment-detail.png) · [Budget sur mobile](docs/merchant/optimization-mobile.png) · [Tablette](docs/merchant/dashboard-tablet.png)

## Documentation

- [Guide du commerçant et préparation des cinq fichiers](docs/USER_GUIDE.md)
- [Architecture, authentification et séparation des magasins](docs/ARCHITECTURE.md)
- [Méthode scientifique et limites](docs/SCIENCE_MARCHAND.md)
- [Déploiement HTTPS et persistance MySQL](docs/DEPLOYMENT.md)
- [Résultats de vérification et historique](PROGRESS.md)

## Technologies

React, TypeScript, Vite, TanStack Query et Apache ECharts assurent l’interface. Python, FastAPI, SQLAlchemy et MySQL portent le service. Pandas, NumPy et scikit-learn traitent les ventes. PuLP et HiGHS calculent les plans d’approvisionnement. Argon2id protège les mots de passe.

## Vérification par les développeurs

Sur un poste de développement doté de Python, Node.js et MySQL, créer un environnement virtuel et installer les dépendances de `requirements.txt` et `frontend/package-lock.json` si elles manquent. Préparer une base locale dédiée nommée `stockguard_ai_test`. Fournir ses paramètres de connexion au processus, sans enregistrer de secrets dans Git. Les commandes PowerShell suivantes supposent l’environnement déjà installé.

```powershell
$env:DB_NAME="stockguard_ai_test"
$env:STOCKGUARD_ENV="local"
.\.venv\Scripts\python.exe -m scripts.migrate
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn src.api.web:app --host 127.0.0.1 --port 8000 --no-access-log
```

Les tests de recherche historiques supposent certaines données de démonstration dans la base de test. Ne jamais les charger en production. Depuis un terminal de développement configuré sur la même base isolée, lancer les vérifications suivantes. Le parcours Chrome nécessite Google Chrome sous Windows.

```powershell
.\.venv\Scripts\python.exe -m pytest --mysql -q
npm.cmd --prefix frontend test
.\.venv\Scripts\python.exe -m scripts.check_production
.\.venv\Scripts\python.exe -m scripts.check_merchant
```

Le script de recette marchand crée un compte temporaire dans une transaction annulée à la fin. Un chemin de destination facultatif passé à ce script permet de conserver les captures Chrome. La préparation de l’image Docker et la mise en ligne sont détaillées dans le [guide d’exploitation](docs/DEPLOYMENT.md).
