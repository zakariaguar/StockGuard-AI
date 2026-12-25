# Guide du commerçant

## Ouvrir son magasin

Créez un compte avec votre nom, le nom du magasin, votre adresse e-mail et un mot de passe d’au moins 12 caractères. Choisissez la devise de vos fichiers. Le dirham marocain s’affiche en DH, l’euro en € et le dollar américain en $. Les montants ne sont jamais convertis.

Connectez-vous. Chaque connexion ouvre l’importation. Un nouveau magasin est vide. Après un premier enregistrement, vous retrouvez la date de votre dernier import et un accès au tableau de bord. La langue et l’apparence sont mémorisées sur cet appareil.

## Préparer ses fichiers

Téléchargez le modèle de chaque étape dans la langue choisie. Remplissez les lignes sous les en-têtes, sans les renommer. Utilisez un fichier CSV UTF-8 séparé par des virgules ou le premier onglet d’un classeur XLSX. Écrivez les dates au format AAAA-MM-JJ, les décimales avec un point et les montants sans symbole. Pour préserver les zéros initiaux, gardez les références au format texte dans votre tableur.

| Étape | Quand la fournir | Champs nécessaires du modèle français |
| --- | --- | --- |
| Fournisseurs | Si un produit ou une commande indique un code fournisseur | code, nom |
| Produits | Toujours | reference_produit, nom, prix_vente, cout_achat |
| Ventes | Pour analyser le magasin | reference_produit, date_vente, quantite_vendue |
| Stock | Pour analyser le magasin | reference_produit, quantite_en_stock, date_comptage |
| Commandes | Si des livraisons sont attendues | reference_commande, reference_produit, quantite_commandee, cout_unitaire, date_commande, livraison_prevue |

Renseignez les délais en jours, les quantités réservées, les limites de commande et le stock de sécurité quand ils sont connus. Pour un article essentiel, indiquez une priorité élevée sur une échelle de 1 à 5. Une commande sans statut est en attente. Le modèle français accepte en_attente, en_transit, recue et annulee.

**Pour une première analyse**, fournissez au moins sept dates de vente distinctes par produit et un comptage à la date du dernier jour de ventes du magasin. La quantité physique inclut les réservations. Par exemple, sur 20 unités dont 3 réservées, saisissez 20 en stock et 3 réservées. Si vos ventes se terminent le 20 mai, importez le stock de clôture du 20 mai. Un historique de plusieurs mois permet de mieux mesurer la fiabilité.

## Importer sans perdre de données

1. Déposez un fichier de 20 Mo maximum. L’aperçu ne change rien au magasin.
2. Vérifiez les exemples, les lignes écartées et les références manquantes. Importez d’abord les fournisseurs ou produits cités. Regroupez les ventes d’un même produit le même jour sur une seule ligne.
3. Cliquez sur **Confirmer l’importation**. Relisez l’avertissement avant de choisir **Enregistrer**. Seules les lignes valides sont enregistrées. Une référence existante est actualisée, y compris les champs laissés vides. Gardez vos originaux.
4. Contrôlez les nombres de lignes ajoutées, actualisées et ignorées. Consultez le catalogue ou continuez. Vous pouvez reprendre plus tard à la dernière étape sur le même appareil. Les fichiers non confirmés doivent être sélectionnés à nouveau.
5. Cliquez sur **Analyser mon magasin** et laissez la page ouverte. Recommencez après avoir corrigé les ventes ou actualisé le stock. Si un produit manque, contrôlez ses dates et ses quantités.

## Prendre une décision

- **Tableau de bord**. Vérifiez la date, la valeur du stock, les risques de rupture, les surplus et les articles à commander. Ouvrez une ligne pour en connaître la raison.
- **Prévisions**. Consultez tous les articles ou un seul sur 7, 14 ou 30 jours. Vérifiez manuellement une quantité si la fiabilité est faible ou inconnue.
- **Ruptures, surstock et réapprovisionnement**. Commencez par les achats urgents. Vérifiez le prix, le fournisseur et les dates proposées. Aucune commande n’est envoyée automatiquement.
- **Budget**. Saisissez le montant disponible et gardez l’équilibre proposé ou choisissez une priorité. Téléchargez la liste d’achats. La marge brute estimée ne tient pas compte de tous vos frais.
- **Simulateur**. Essayez une hausse des ventes, un retard ou une baisse de budget. Comparez la situation normale, les achats inchangés et les achats adaptés. Le stock réel reste intact.
- **Mes décisions et stratégies**. Vérifiez la justification d’un achat et comparez les dépenses, ruptures et marges prévues à budget égal. Les commandes en cours ne suffisent pas pour reproduire vos habitudes passées.
- **Alertes**. Consultez les alertes enregistrées puis marquez celles que vous avez traitées.

Sur un appareil partagé, utilisez le bouton de déconnexion avant de fermer l’onglet. La session expire après huit heures. Les données enregistrées persistent dans votre magasin.
