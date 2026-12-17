-- Script 02 : Création des 12 tables de StockGuard AI (idempotent)
-- Respecte les clés primaires, clés étrangères, contraintes d'intégrité, index et l'isolation par store_id.

USE stockguard_ai;

-- 1. Utilisateurs (authentification complète prévue en Phase 10)
CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'owner',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    default_store_id BIGINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_email UNIQUE (email),
    INDEX idx_users_default_store (default_store_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Magasins (isolation des données par magasin)
CREATE TABLE IF NOT EXISTS stores (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(50) NOT NULL,
    name VARCHAR(150) NOT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'EUR',
    timezone VARCHAR(64) NOT NULL DEFAULT 'Europe/Paris',
    default_overstock_days INT NOT NULL DEFAULT 60,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    owner_user_id BIGINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_stores_code UNIQUE (code),
    CONSTRAINT chk_stores_overstock_days CHECK (default_overstock_days > 0),
    CONSTRAINT fk_stores_owner FOREIGN KEY (owner_user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_stores_owner (owner_user_id),
    INDEX idx_stores_demo (is_demo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Fournisseurs
CREATE TABLE IF NOT EXISTS suppliers (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    code VARCHAR(64) NOT NULL,
    name VARCHAR(150) NOT NULL,
    contact_email VARCHAR(255) NULL,
    lead_time_days INT NOT NULL DEFAULT 7,
    min_order_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    is_demo_generated BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_suppliers_store_code UNIQUE (store_id, code),
    CONSTRAINT chk_suppliers_lead_time CHECK (lead_time_days >= 0),
    CONSTRAINT chk_suppliers_min_order CHECK (min_order_amount >= 0),
    CONSTRAINT fk_suppliers_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    INDEX idx_suppliers_store (store_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Produits
CREATE TABLE IF NOT EXISTS products (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    supplier_id BIGINT NULL,
    sku VARCHAR(64) NOT NULL,
    name VARCHAR(255) NOT NULL,
    category VARCHAR(100) NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    purchase_cost DECIMAL(12, 2) NOT NULL,
    lead_time_days INT NOT NULL DEFAULT 7,
    safety_stock INT NOT NULL DEFAULT 0,
    min_order_qty INT NOT NULL DEFAULT 1,
    max_order_qty INT NULL,
    priority_level TINYINT NOT NULL DEFAULT 2,
    overstock_threshold_days INT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo_generated BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_products_store_sku UNIQUE (store_id, sku),
    CONSTRAINT chk_products_unit_price CHECK (unit_price >= 0),
    CONSTRAINT chk_products_purchase_cost CHECK (purchase_cost >= 0),
    CONSTRAINT chk_products_lead_time CHECK (lead_time_days >= 0),
    CONSTRAINT chk_products_safety_stock CHECK (safety_stock >= 0),
    CONSTRAINT chk_products_min_order CHECK (min_order_qty >= 0),
    CONSTRAINT chk_products_max_order CHECK (max_order_qty IS NULL OR max_order_qty >= 0),
    CONSTRAINT chk_products_priority CHECK (priority_level BETWEEN 1 AND 5),
    CONSTRAINT chk_products_overstock_days CHECK (overstock_threshold_days IS NULL OR overstock_threshold_days > 0),
    CONSTRAINT fk_products_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    CONSTRAINT fk_products_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE SET NULL,
    INDEX idx_products_store (store_id),
    INDEX idx_products_supplier (supplier_id),
    INDEX idx_products_store_priority (store_id, priority_level)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Historique des importations
CREATE TABLE IF NOT EXISTS imports (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    uploaded_by BIGINT NULL,
    filename VARCHAR(255) NOT NULL,
    file_format VARCHAR(20) NOT NULL,
    import_type VARCHAR(40) NOT NULL,
    rows_total INT NOT NULL DEFAULT 0,
    rows_valid INT NOT NULL DEFAULT 0,
    rows_rejected INT NOT NULL DEFAULT 0,
    status VARCHAR(30) NOT NULL DEFAULT 'completed',
    report_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_imports_rows_total CHECK (rows_total >= 0),
    CONSTRAINT chk_imports_rows_valid CHECK (rows_valid >= 0),
    CONSTRAINT chk_imports_rows_rejected CHECK (rows_rejected >= 0),
    CONSTRAINT fk_imports_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    CONSTRAINT fk_imports_user FOREIGN KEY (uploaded_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_imports_store_created (store_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Ventes agrégées par produit et par jour
CREATE TABLE IF NOT EXISTS sales (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    import_id BIGINT NULL,
    sale_date DATE NOT NULL,
    quantity_sold INT NOT NULL,
    revenue DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    avg_unit_price DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    is_censored_stockout BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_sales_store_product_date UNIQUE (store_id, product_id, sale_date),
    CONSTRAINT chk_sales_quantity CHECK (quantity_sold >= 0),
    CONSTRAINT chk_sales_revenue CHECK (revenue >= 0),
    CONSTRAINT chk_sales_avg_price CHECK (avg_unit_price >= 0),
    CONSTRAINT fk_sales_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    CONSTRAINT fk_sales_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT fk_sales_import FOREIGN KEY (import_id) REFERENCES imports(id) ON DELETE SET NULL,
    INDEX idx_sales_store_date (store_id, sale_date),
    INDEX idx_sales_product_date (product_id, sale_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. État des stocks courants
CREATE TABLE IF NOT EXISTS inventory (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity_on_hand INT NOT NULL DEFAULT 0,
    quantity_reserved INT NOT NULL DEFAULT 0,
    storage_capacity INT NULL,
    is_demo_generated BOOLEAN NOT NULL DEFAULT FALSE,
    last_counted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_inventory_store_product UNIQUE (store_id, product_id),
    CONSTRAINT chk_inventory_on_hand CHECK (quantity_on_hand >= 0),
    CONSTRAINT chk_inventory_reserved CHECK (quantity_reserved >= 0),
    CONSTRAINT chk_inventory_capacity CHECK (storage_capacity IS NULL OR storage_capacity >= 0),
    CONSTRAINT fk_inventory_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    CONSTRAINT fk_inventory_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    INDEX idx_inventory_store (store_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Prévisions de demande ML / baselines
CREATE TABLE IF NOT EXISTS forecasts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    run_id VARCHAR(64) NOT NULL,
    forecast_created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    target_date DATE NOT NULL,
    horizon_days INT NOT NULL,
    predicted_qty DECIMAL(12, 4) NOT NULL,
    model_name VARCHAR(64) NOT NULL,
    mae DECIMAL(12, 4) NULL,
    rmse DECIMAL(12, 4) NULL,
    wape DECIMAL(12, 4) NULL,
    CONSTRAINT uq_forecasts_run_prod_date_horizon UNIQUE (run_id, product_id, target_date, horizon_days),
    CONSTRAINT chk_forecasts_horizon CHECK (horizon_days IN (7, 14, 30)),
    CONSTRAINT chk_forecasts_qty CHECK (predicted_qty >= 0),
    CONSTRAINT chk_forecasts_mae CHECK (mae IS NULL OR mae >= 0),
    CONSTRAINT chk_forecasts_rmse CHECK (rmse IS NULL OR rmse >= 0),
    CONSTRAINT chk_forecasts_wape CHECK (wape IS NULL OR wape >= 0),
    CONSTRAINT fk_forecasts_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    CONSTRAINT fk_forecasts_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    INDEX idx_forecasts_store_prod_date (store_id, product_id, target_date),
    INDEX idx_forecasts_store_run (store_id, run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Commandes fournisseurs (en cours et recommandées)
CREATE TABLE IF NOT EXISTS purchase_orders (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    supplier_id BIGINT NULL,
    order_reference VARCHAR(64) NOT NULL,
    quantity_ordered INT NOT NULL,
    unit_cost DECIMAL(12, 2) NOT NULL,
    total_cost DECIMAL(14, 2) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    order_date DATE NOT NULL,
    expected_delivery_date DATE NOT NULL,
    source VARCHAR(30) NOT NULL DEFAULT 'manual',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_po_store_ref_product UNIQUE (store_id, order_reference, product_id),
    CONSTRAINT chk_po_qty CHECK (quantity_ordered > 0),
    CONSTRAINT chk_po_unit_cost CHECK (unit_cost >= 0),
    CONSTRAINT chk_po_total_cost CHECK (total_cost >= 0),
    CONSTRAINT fk_po_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    CONSTRAINT fk_po_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT fk_po_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE SET NULL,
    INDEX idx_po_store_status_delivery (store_id, status, expected_delivery_date),
    INDEX idx_po_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Alertes automatiques (ruptures et surstock)
CREATE TABLE IF NOT EXISTS alerts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    alert_type VARCHAR(30) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    estimated_stockout_date DATE NULL,
    shortage_qty DECIMAL(12, 2) NULL,
    excess_qty DECIMAL(12, 2) NULL,
    immobilized_capital DECIMAL(14, 2) NULL,
    explanation TEXT NOT NULL,
    is_resolved BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at DATETIME NULL,
    CONSTRAINT chk_alerts_shortage CHECK (shortage_qty IS NULL OR shortage_qty >= 0),
    CONSTRAINT chk_alerts_excess CHECK (excess_qty IS NULL OR excess_qty >= 0),
    CONSTRAINT chk_alerts_capital CHECK (immobilized_capital IS NULL OR immobilized_capital >= 0),
    CONSTRAINT fk_alerts_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    CONSTRAINT fk_alerts_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    INDEX idx_alerts_store_status (store_id, is_resolved, severity),
    INDEX idx_alerts_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Simulations de scénarios what-if
CREATE TABLE IF NOT EXISTS simulations (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    scenario_name VARCHAR(150) NOT NULL,
    demand_change_pct DECIMAL(6, 2) NOT NULL DEFAULT 0.00,
    supplier_delay_days INT NOT NULL DEFAULT 0,
    budget_change_pct DECIMAL(6, 2) NOT NULL DEFAULT 0.00,
    cost_change_pct DECIMAL(6, 2) NOT NULL DEFAULT 0.00,
    horizon_days INT NOT NULL DEFAULT 30,
    baseline_metrics_json JSON NOT NULL,
    simulated_metrics_json JSON NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_sim_delay CHECK (supplier_delay_days >= 0),
    CONSTRAINT chk_sim_horizon CHECK (horizon_days > 0),
    CONSTRAINT fk_simulations_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    INDEX idx_simulations_store_created (store_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Résultats d'optimisation budgétaire (PuLP / HiGHS)
CREATE TABLE IF NOT EXISTS optimization_results (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    store_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    run_id VARCHAR(64) NOT NULL,
    strategy VARCHAR(40) NOT NULL,
    solver_name VARCHAR(30) NOT NULL DEFAULT 'HiGHS',
    solver_status VARCHAR(30) NOT NULL,
    budget_limit DECIMAL(14, 2) NOT NULL,
    recommended_qty INT NOT NULL,
    allocated_cost DECIMAL(14, 2) NOT NULL,
    expected_margin DECIMAL(14, 2) NOT NULL,
    unmet_demand_qty DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    explanation TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_opt_run_product UNIQUE (run_id, product_id),
    CONSTRAINT chk_opt_budget CHECK (budget_limit >= 0),
    CONSTRAINT chk_opt_qty CHECK (recommended_qty >= 0),
    CONSTRAINT chk_opt_cost CHECK (allocated_cost >= 0),
    CONSTRAINT chk_opt_unmet CHECK (unmet_demand_qty >= 0),
    CONSTRAINT fk_opt_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    CONSTRAINT fk_opt_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    INDEX idx_opt_store_run (store_id, run_id),
    INDEX idx_opt_store_strategy (store_id, strategy)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
