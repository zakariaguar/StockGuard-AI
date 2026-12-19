"""Journal F7 en ajout seul. Aucune persistance F3–F6."""
from dataclasses import asdict
from datetime import date
from decimal import Decimal
import json

from sqlalchemy import select

from src.database import Product, Simulation
from src.inventory.projection import Day
from src.optimization.preparation import Item
from .snapshot import ProductState, Snapshot


def freeze(state):
    return json.loads(json.dumps(asdict(state), default=str, allow_nan=False))


def restore(data):
    products = []
    for row in data["products"]:
        fields = dict(row["item"])
        fields["days"] = tuple(Day(date.fromisoformat(d["date"]), d["incoming"], Decimal(d["demand"]),
                                   Decimal(d["remaining"]), Decimal(d["lost"])) for d in fields["days"])
        for key in ("origin", "order"):
            if fields[key]:
                fields[key] = date.fromisoformat(fields[key])
        if fields["wape"] is not None:
            fields["wape"] = Decimal(fields["wape"])
        receipts = tuple((ref, date.fromisoformat(dt), n, sup) for ref, dt, n, sup in row["receipts"])
        products.append(ProductState(Item(**fields), row["category"], row["threshold"], receipts))
    return Snapshot(data["store"], data["horizon"], tuple(products), tuple(map(tuple, data["excluded"])))


def save(session, store, name, state, result):
    name = name.strip()
    if not 1 <= len(name) <= 150:
        raise ValueError("Nom de 1 à 150 caractères attendu.")
    products = dict(session.execute(select(Product.id, Product.sku).where(Product.store_id == store)).all())
    if (store != state.store or store != result["store"] or state.horizon != result["horizon"]
            or any(r.item.store != store or products.get(r.item.pid) != r.item.sku for r in state.products)):
        raise ValueError("Instantané étranger au magasin.")
    scenario = result["scenario"]
    entry = Simulation(store_id=store, scenario_name=name, horizon_days=state.horizon,
                       demand_change_pct=scenario["demand"], budget_change_pct=scenario["budget"],
                       supplier_delay_days=scenario["delay"], cost_change_pct=scenario["cost"],
                       baseline_metrics_json={"state": freeze(state), "A": result["A"]},
                       simulated_metrics_json={k: v for k, v in result.items() if k != "A"})
    session.add(entry)
    session.flush()
    return entry.id


def history(session, store):
    return session.execute(select(Simulation.id, Simulation.scenario_name, Simulation.created_at)
                           .where(Simulation.store_id == store).order_by(Simulation.id.desc())).all()


def load(session, store, key):
    entry = session.scalar(select(Simulation).where(Simulation.id == key, Simulation.store_id == store))
    if entry is None or "state" not in entry.baseline_metrics_json:
        raise ValueError("Simulation F7 introuvable dans ce magasin.")
    return (restore(entry.baseline_metrics_json["state"]),
            entry.simulated_metrics_json | {"A": entry.baseline_metrics_json["A"]})
