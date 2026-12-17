-- Script 03 : Insertion idempotente du magasin de démonstration (ne supprime aucune donnée existante)

USE stockguard_ai;

INSERT IGNORE INTO stores (code, name, currency, timezone, default_overstock_days, is_demo)
VALUES ('DEMO-STORE-01', 'Magasin de démonstration StockGuard', 'EUR', 'Europe/Paris', 60, TRUE);
