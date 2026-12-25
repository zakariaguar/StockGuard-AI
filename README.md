# StockGuard AI

**What should you order, when should you order it, and how much can you afford?**

StockGuard AI helps independent retailers turn sales records and stock counts into a purchasing plan that fits their budget.

[Product tour](#application-screenshots) · [Forecasting](#machine-learning-methodology) · [Optimization](#inventory-optimization) · [Local setup](#installation-and-local-setup) · [Tests](#testing-and-validation)

![Northstar Market dashboard with inventory value, projected sales, stockout risks and priority orders](docs/screenshots/retail-us/dashboard.png)

*Northstar Market is a fictional grocery store. All screenshots show the English interface with synthetic prices and costs entered directly in USD.*

## Project Overview

StockGuard AI combines machine learning for demand forecasting with mathematical optimization for purchasing. Each account starts with an empty, private store. Retailers can review recommendations and export a shopping list for their suppliers. The web interface supports English and French, light and dark themes, and a choice of store currencies.

## Problem Statement

A grocer can have months of olive oil on the shelf and less than four days of oat milk left. When cash is limited, the buyer needs to know which orders can wait and which must go out today.

## Our Solution

StockGuard AI combines sales forecasts, stock counts, expected receipts and supplier lead times to recommend what to buy.

At Northstar Market, **78 units of oat milk** remain on October 31. The forecast puts the stockout on November 4. With a two-day supplier lead time, the application recommends ordering **159 units for USD 437.25** on October 31 for delivery on November 3.

## Key Features

| Retail decision | What the application provides |
| --- | --- |
| Can I trust the input? | Guided CSV and Excel imports for suppliers, products, sales, inventory and open orders. Preview errors and duplicates before confirming. |
| What will sell? | Product and store forecasts over 7, 14 or 30 days, with historical sales and reliability labels. |
| Where is cash tied up? | Excess quantities and their purchase value, alongside projected shortages and alerts. |
| What should I buy first? | Prioritized quantities, suppliers, costs, order dates and expected deliveries, with an explanation for each recommendation. |
| What fits the budget? | Four purchasing objectives, a spending breakdown and an exportable shopping list. |
| What if conditions change? | Six scenarios covering demand increases or decreases, late deliveries, budget cuts, supplier price increases and combined disruptions. |
| How does the plan compare? | Side-by-side spending, projected stockouts and estimated gross profit for two purchasing strategies. |

## Application Screenshots

The walkthrough uses 184 days of sales across ten products, three suppliers and two outstanding orders. Select an image to inspect the details.

| Forecast sales | Review a replenishment decision |
| --- | --- |
| [![Past sales, projected demand and reliability by product](docs/screenshots/retail-us/forecasts.png)](docs/screenshots/retail-us/forecasts.png) | [![Oat milk order showing supplier, expected delivery, cost and remaining stock](docs/screenshots/retail-us/replenishment.png)](docs/screenshots/retail-us/replenishment.png) |

### Build a shopping list and stress-test it

With **USD 1,250** available, the balanced plan allocates **USD 1,249.97** across four products. The simulator shows how a 30% increase in demand changes the quantities the store can buy with the same budget.

| Allocate the budget | Simulate higher demand |
| --- | --- |
| [![Budget allocation and supplier shopping list](docs/screenshots/retail-us/optimization.png)](docs/screenshots/retail-us/optimization.png) | [![Simulator showing normal sales, unchanged orders and adjusted orders](docs/screenshots/retail-us/simulation.png)](docs/screenshots/retail-us/simulation.png) |

### Compare purchasing strategies

Under the original demand forecast, the balanced plan buys 68 more units. The conventional approach projects USD 64 more gross profit. Both project six products running out. This trade-off is specific to the example.

![Spending, stockouts, estimated gross profit and units ordered under the same budget](docs/screenshots/retail-us/comparison.png)

## Machine Learning Methodology

The [forecasting pipeline](src/forecasting/models.py) estimates future sales. Stockouts can hide unmet demand, so historical sales may understate what customers wanted to buy.

1. **Prepare daily observations.** If the store traded but an item had no recorded sales, assign it zero units for that day. Days without store observations stay unknown. The engine handles known closures separately.
2. **Compare models.** A moving average, a seasonal naïve model and a random forest forecast recursively over the same dates. The default chronological split uses at least 28 training observations, followed by 30 validation days and 30 test days.
3. **Keep the test independent.** Select the lowest root mean squared error (RMSE) on validation data. Break ties by mean absolute error (MAE), then by model simplicity. After evaluation on the held-out test period, the selected model uses all available history for the next forecast.
4. **Report uncertainty.** [Reliability labels](src/application/merchant.py) reflect [weighted absolute percentage error](src/evaluation/metrics.py) on the test period. Short histories can use a moving average without an accuracy rating. Undefined scores stay unrated.

## Inventory Optimization

The [purchasing model](src/optimization/constraints.py) uses PuLP and HiGHS to select integer quantities within the budget. It accounts for pack sizes, order limits, storage capacity and minimum supplier spend. Buyers can prioritize estimated gross profit, stockout prevention, essential products or a balance of all three.

The [comparison engine](src/evaluation/comparison.py) evaluates both strategies against the same inventory, budget and projected sales. Estimated gross profit excludes overhead.

## System Architecture

```mermaid
flowchart LR
    UI["Retailer · React"] <--> API["FastAPI · session and store access"]
    API <--> DB[("MySQL")]
    API --> Services["Python application services"]
    Services <--> DB
    Services --> Forecast["Demand forecasting"]
    Services --> Stock["Inventory projections"]
    Services --> Plan["Purchasing and simulation"]
```

FastAPI serves the compiled React application and the API from one origin. The server checks the session and store ownership before granting access to private data, including exports and saved plans. Passwords are hashed with Argon2id. Sessions expire after eight hours and can be revoked at sign-out.

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Interface | React, TypeScript, Vite, TanStack Query, Apache ECharts |
| Application | Python, FastAPI, SQLAlchemy, MySQL |
| Data and forecasting | pandas, NumPy, scikit-learn |
| Optimization | PuLP, HiGHS |
| Verification | pytest, Node.js test runner, Chrome |

## Competitive Advantages

- **Low setup overhead.** Retailers can start with spreadsheet exports and downloadable templates.
- **Traceable decisions.** Buyers can check a proposed order against the forecast, current inventory and delivery schedule.
- **Safe experimentation.** A buyer can test a disruption and revise the basket without changing physical stock or sending a supplier order.

## Installation and Local Setup

The local setup uses Python 3.15, Node.js 26 with npm, and MySQL 8. Run the commands from the repository root. Create a dedicated `stockguard_ai_test` database with `utf8mb4` and a user with schema creation and data access rights limited to that database.

**1. Set up a virtual environment and install dependencies.**

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
```

On Windows PowerShell, use `py -3.15 -m venv .venv` and `.\.venv\Scripts\Activate.ps1` for the first two commands.

**2. Configure local database access.** Supply `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD` through your environment or an untracked root `.env` file. Set `DB_NAME` to `stockguard_ai_test` and leave `STOCKGUARD_ENV` unset for local use. Never commit credentials.

**3. Initialize the empty schema, build the interface and start the server.**

```bash
python -m scripts.migrate
npm --prefix frontend run build
python -m uvicorn src.api.web:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open the [local application](http://127.0.0.1:8000), register a store and sign in. For the first analysis, import products, at least seven distinct sales dates per eligible product and a stock count dated to the store’s latest sales day. Import suppliers first if your files reference them. Add any outstanding orders before analyzing the store.

## Testing and Validation

Run the following commands in the activated environment.

```bash
python -m pytest -q
npm --prefix frontend test
npm --prefix frontend run build
```

For database checks, use only the isolated local schema.

```bash
python -m pytest --mysql -q tests/test_merchant.py
python -m scripts.check_production
```

The [merchant tests](tests/test_merchant.py) cover session expiry, cross-store access, duplicate imports, budget limits and unchanged stock after simulations. The production check uses an HTTPS test client. The full suite (`python -m pytest --mysql -q`) also includes research tests that require historical fixtures.

## Future Improvements

- Connect point-of-sale systems to reduce repeated file imports.
- Add store-specific trading calendars for holidays and exceptional closures.
- Evaluate forecasts across more retail categories and seasonal patterns.
- Compare recommendations with actual purchasing habits when complete order histories are available.
