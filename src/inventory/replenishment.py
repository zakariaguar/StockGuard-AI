"""F5 : besoin jusqu’à la prochaine revue, sans rattraper les ventes perdues."""
from math import ceil, floor

from .projection import DAY


def recommend(origin, available, days, safety, lead, minimum, maximum, capacity, reserved, policy):
    position = available + sum(d.incoming for d in days[:lead])
    base = dict(position=position, rop=None, order_date=None, order_qty=None, order_target=None)
    if lead > len(days):
        return base | {"reason": "Horizon inférieur au délai fournisseur. Prolonger la prévision."}
    base["rop"] = safety + ceil(sum(x.demand for x in days[:lead]))
    if lead == len(days):
        return base | {"reason": "Aucun jour prévu après le délai fournisseur."}

    # La commande passée en fin de jour t est utilisable au début de t + L + 1.
    breach = next((i for i in range(lead, len(days))
                   if days[i].remaining < safety or days[i].lost > 0), None)
    if breach is None:
        reason = "Stock suffisant après le délai sur cet horizon."
        if any(x.lost or x.remaining < safety for x in days[:lead]):
            reason = "Tension avant livraison possible. Vérifier une livraison accélérée."
        return base | dict(order_qty=0, reason=reason)

    start = breach
    end = min(len(days), start + policy.review_days)
    before = days[start-1].remaining if start else available
    # Maximum des déficits cumulés : une livraison tardive ne couvre pas les jours précédents.
    net = 0
    deficits = []
    for d in days[start:end]:
        net += d.demand - d.incoming
        deficits.append(net)
    need = max(deficits)
    target = safety + ceil(need)
    raw = max(0, ceil(safety + need - before))
    qty = max(raw, minimum)
    notes = [f"Besoin de {raw} u. pour préserver {safety} u. de sécurité sur {end-start} j."]
    if any(x.lost for x in days[:lead]):
        notes.append("Ventes perdues possibles avant réception, envisager une urgence.")
    if end - start < policy.review_days:
        notes.append("Revue limitée par la fin de l’horizon.")
    if maximum is not None:
        qty = min(qty, maximum)
    if capacity is not None:
        # Vérifier aussi la place aux réceptions suivantes avant consommation.
        balance = before
        for d in days[start:]:
            balance += d.incoming
            qty = min(qty, max(0, floor(capacity - reserved - balance)))
            balance -= d.demand
    if qty < minimum:
        qty = 0
        notes.append("Lot minimum incompatible avec la capacité ou le plafond.")
    elif qty != raw:
        notes.append("Quantité ajustée au lot, au plafond ou à la capacité.")
    return base | dict(order_qty=qty, order_date=origin + DAY * (start-lead) if qty else None,
                       order_target=target, reason=" ".join(notes))
