def explain_order(row, item, receipts):
    qty = row["order_qty"]
    label = f"{qty} u." if qty is not None else "indéterminée"
    return dict(simple=f"Commande {label} " + (f"le {item.order}, livraison le {item.arrival}. " if qty else "")
                + row["reason"],
                technique="Point de commande = sécurité + plafond(demande du délai). "
                          "Première tension accessible, couverture du pic de déficit net sur 7 jours au plus. "
                          "Réception avant ventes à la date de commande + délai + 1 jour.",
                quantity=qty, point=row["rop"], position=row["position"], target=row["order_target"],
                lead=item.lead, safety=item.safety, order=item.order, arrival=item.arrival,
                minimum=item.minimum, maximum=item.maximum, capacity=item.capacity,
                reserved=item.reserved, receipts=receipts)
