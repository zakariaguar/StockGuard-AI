# Déploiement de StockGuard AI

**État** — Configuration préparée. Aucune instance publique ni base hébergée provisionnée. La recette HTTPS locale simule le protocole avec TestClient. Une publication réelle exige les contrôles ci-dessous.

## Préparer les accès

1. Utiliser un hébergeur capable de construire le Dockerfile à la racine du dépôt GitHub privé, branche `codex/react-migration`, avec un service web HTTPS et une base MySQL 8 persistante. Autoriser la lecture de ce dépôt uniquement. Vérifier les quotas et le coût avant toute activation. Un hébergement de fichiers statiques seul ne suffit pas.
2. Créer un schéma **vide et dédié** en utf8mb4, par exemple `sg_merchant`. Restreindre le réseau à l’application. Conserver la base historique, les sauvegardes locales, le dossier data et les modèles de recherche hors du déploiement. Ne jamais ouvrir le port MySQL local à Internet.
3. Créer un compte limité à ce schéma. Pour le premier déploiement, prévoir les droits de création de tables, d’index et de clés étrangères en plus des droits SELECT, INSERT, UPDATE et DELETE. Après création, utiliser un compte d’exécution à droits réduits et contrôler le redémarrage. Activer sauvegardes et restauration chez le fournisseur.
4. Réserver l’adresse HTTPS du service, activer la redirection HTTP vers HTTPS sur le proxy et préserver le champ Host du domaine public. Sécuriser les en-têtes de transfert en les réécrivant au proxy. Seul le proxy doit pouvoir joindre le port interne du conteneur.

## Configurer le service

Renseigner les valeurs dans les paramètres protégés du service. Ne jamais les mettre dans Git, dans le frontend ou dans un journal.

| Variable | Valeur attendue |
| --- | --- |
| STOCKGUARD_ENV | production, déjà définie dans l’image |
| PUBLIC_ORIGIN | Origine HTTPS exacte du service, sans chemin ni paramètres |
| DB_HOST, DB_PORT | Nom DNS du serveur MySQL hébergé correspondant au certificat, port du fournisseur |
| DB_NAME | Schéma dédié, distinct de stockguard_ai et stockguard_ai_test |
| DB_USER, DB_PASSWORD | Compte de ce seul schéma et mot de passe stocké comme secret |
| DB_CA_FILE | Si nécessaire, chemin du fichier d’autorité de certification monté en lecture seule |
| PORT | Port interne attribué par la plateforme, 8000 par défaut |
| FORWARDED_ALLOW_IPS | Adresse ou réseau du proxy de confiance. Éviter le joker pour empêcher l’usurpation des adresses |

Le pilote MySQL utilise TLS avec vérification de certificat en production. Monter un volume privé accessible en écriture par l’utilisateur merchant sur `/app/models` pour conserver les modèles entre deux déploiements. Les comptes, données, prévisions, listes et simulations enregistrées sont dans MySQL. Les requêtes de calcul sont synchrones. Dimensionner mémoire, stockage et délai du proxy après un essai représentatif. Conserver la limite de 20 Mo par fichier et prévoir l’enveloppe multipart côté proxy. Transmettre la longueur du corps des requêtes POST.

## Construire et vérifier

- Lancer la construction avec le Dockerfile fourni. Pour la reproduire sur une machine disposant de Docker, utiliser `docker build -t stockguard-merchant .`. La première étape compile React. La seconde installe Python et exécute le serveur sous un compte sans droits administrateur. Aucun secret de compilation requis.
- Utiliser la commande de démarrage de l’image. Elle exécute `python -m scripts.migrate` puis Uvicorn avec `src.api.web:app`. La migration crée les tables absentes, sans injecter de démo. Elle ne transforme pas les colonnes existantes. Pour une évolution de schéma, prévoir un script versionné et une sauvegarde vérifiée. Démarrer une instance pour la première migration.
- Vérifier le code 200 de `GET /api/v1/health` avec le Host public. Le service doit signaler une connexion MySQL et local_only à false. Cette sonde ne remplace pas un essai d’écriture. Consulter les erreurs côté serveur sans activer la journalisation des corps, cookies ou paramètres SQL.
- Dans une fenêtre privée, ouvrir le domaine HTTPS, vérifier le certificat, la redirection depuis une page protégée, l’inscription, la connexion et l’arrivée sur l’import. Vérifier que le magasin est vide et que le cookie __Host-sg porte les attributs Secure, HttpOnly et SameSite=Strict.
- Tester les cinq fichiers synthétiques autorisés, l’analyse, un panier et une simulation. Tester un second compte dans un profil indépendant. Vérifier que le premier catalogue reste invisible. Recharger une route React, se déconnecter, redémarrer le service et contrôler la persistance après reconnexion.
- Publier le lien uniquement après ces contrôles. Si la recette échoue, retirer l’accès public et rétablir l’image précédente compatible avec la base. Ne pas rediriger le trafic vers l’ancienne application sans comptes.

Le poste utilisé pour la validation locale ne dispose pas de Docker. La construction Linux, la connexion au MySQL de l’hébergeur, son certificat, le proxy et le maintien des données après redémarrage restent à vérifier.
