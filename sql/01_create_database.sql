-- Script 01 : Création de la base de données StockGuard AI (idempotent)
-- Ce script ne modifie aucune autre base existante sur le serveur MySQL.

CREATE DATABASE IF NOT EXISTS stockguard_ai
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
