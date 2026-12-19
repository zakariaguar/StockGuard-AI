"""Messages déterministes justifiés par les trajectoires calculées."""


def advise(a, b, c):
    notes = []
    if not b["feasible"]:
        notes.append("Ne pas appliquer B. " + " ".join(b["violations"]))
    if not c["feasible"]:
        return notes + ["Aucun plan adapté validé. Vérifier les contraintes et les données."]
    if c["status"] == "Réalisable":
        notes.append("Le plan adapté est admissible sans preuve d’optimalité.")
    for label, case in (("B", b), ("C", c)):
        if case["metrics"]["late"]:
            notes.append(f"{label} : vérifier {case['metrics']['late']} réception(s) au-delà de la fenêtre.")
    if c["metrics"]["unknown"]:
        notes.append(f"Prolonger la fenêtre pour {c['metrics']['unknown']} besoins F5 non déterminés.")
    for key, text in (("lost", "Vérifier les livraisons et la demande non satisfaite"),
                      ("excess", "Examiner le surstock final")):
        row = max(c["rows"], key=lambda x: x[key])
        if row[key]:
            notes.append(f"{text} de {row['sku']} ({row[key]:.2f} unités sous C).")
    changes = [(y["qty"]-x["qty"], y["sku"]) for x, y in zip(a["rows"], c["rows"], strict=True)]
    diff, sku = max(changes, key=lambda v: abs(v[0]))
    if diff:
        notes.append(f"Revoir la proposition de {sku} : {diff:+d} unités dans C par rapport à A.")
    if b["feasible"] and c["metrics"]["lost"] < b["metrics"]["lost"]:
        notes.append(f"C sert {b['metrics']['lost']-c['metrics']['lost']:.2f} unités de plus que B dans cette projection.")
    if b["feasible"] and c["metrics"]["lost"] > b["metrics"]["lost"]:
        notes.append(f"B servirait {c['metrics']['lost']-b['metrics']['lost']:.2f} unités de plus. "
                     "Comparer les priorités et la marge avant de retenir C.")
    return notes or ["Aucun ajustement chiffré suggéré par cette comparaison."]
