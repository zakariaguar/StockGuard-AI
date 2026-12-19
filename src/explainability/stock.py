"""Justification des flux F3 et de la cible F4 avant nouvelle commande."""
from dataclasses import asdict


def explain_stock(row, path):
    cumulative = served = 0
    daily = []
    for d in path:
        cumulative += d.demand
        served += d.demand-d.lost
        daily.append(dict(**asdict(d), cumul_demande=cumulative, cumul_servi=served))
    final = max(0, path[-1].remaining-row["target"])
    return dict(simple=f"Disponible {row['available']} u. Sécurité {row['safety']} u. Risque {row['risk']}. "
                f"Épuisement estimé {row['empty'] or 'non atteint'}. Demande non servie {row['lost']:.2f} u. "
                f"Excédent actuel {row['excess']} u. valant {row['capital']:.2f}. Excédent final {final:.2f} u.",
                technique="Réceptions avant ventes. Pertes = max(0, demande − disponible après réception). "
                          "Couverture = disponible / demande moyenne (indéfinie si nulle). "
                          "Cible = sécurité + plafond(moyenne × seuil en jours). Sans achat supplémentaire.",
                mean=cumulative/len(path), final_excess=final, daily=daily, **row)
