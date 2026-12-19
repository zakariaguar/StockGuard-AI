"""F3 : premier épuisement et première entrée sous le seuil de sécurité."""


def stockout(origin, available, days, safety, lead, policy):
    empty = origin if not available else next((x.date for x in days if not x.remaining), None)
    low = origin if available < safety else next((x.date for x in days if x.remaining < safety), None)
    delay = (empty - origin).days if empty else None
    if empty and delay <= policy.critical_days:
        risk = "Critique"
    elif empty and delay <= max(lead, policy.warning_days):
        risk = "Élevé"
    else:
        risk = "Faible" if low or empty else "Normal"
    return dict(risk=risk, empty=empty, delay=delay, low=low, lost=sum(x.lost for x in days))
