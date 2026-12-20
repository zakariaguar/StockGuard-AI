import { createContext, useContext } from "react"
import { date, number, reasonText, type Value } from "./domain"

export const Language = createContext(false)
export function useLocale() {
  const en = useContext(Language)
  const t = (fr:string, english:string) => en ? english : fr
  return {en,t,day:t("j","d"),unit:t("UM","MU"),
    reason:(s:string)=>reasonText(s,en),
    n:(x:Value,d=0,u="",signed=false)=>number(x,en,d,u,signed),
    dt:(x?:string|null,y=false)=>date(x,en,y),
    levels:t("Critique|Élevé|Faible|Normal|Indisponible","Critical|High|Low|Normal|Unavailable").split("|"),
    plans:t("Initial|Perturbé|Adapté","Baseline|Disrupted|Adapted").split("|"),
    shocks:t("Demande|Retard|Budget|Coûts","Demand|Delay|Budget|Costs").split("|"),
    danger:t("Données indisponibles. Vérifie la connexion au magasin.","Data unavailable. Check the store connection."),
    presetNames:t("Neutre|Forte demande|Baisse de demande|Retard fournisseur|Budget réduit|Inflation|Crise combinée",
      "Neutral|Demand surge|Demand drop|Supplier delay|Budget cut|Inflation|Combined crisis").split("|"),
    demo:t("Démo UCI · Paramètres simulés","UCI demo · Simulated settings"),
    warning:t("WAPE global démo à 30 j · 85,01 %","30-day demo WAPE · 85.01%"),
    nav:t("Tableau de bord|Données et catalogue|Risques de rupture|Surstock|Réapprovisionnement|Prévisions|Budget|Simulateur|Explicabilité|Stratégies|Centre d’alertes|Paramètres",
      "Dashboard|Data & catalogue|Stockout risk|Excess stock|Replenishment|Forecasts|Budget|Simulator|Explainability|Strategies|Alert centre|Settings").split("|"),
    groups:t("Vue d’ensemble|Opérations|Planification|Intelligence|Administration",
      "Overview|Operations|Planning|Intelligence|Administration").split("|")
  }
}
