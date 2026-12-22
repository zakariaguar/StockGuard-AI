export type Value = string | number | null | undefined
export type Horizon = 7 | 14 | 30
export type Factor = "demand" | "delay" | "budget" | "cost"
export type Shock = Record<Factor, number> & {
  existing:boolean; future:boolean; first:number; last:number|null
  skus:string[]; category:string|null; supplier:number|null
}
export type Settings = {
  decisions:Record<string,string>; import_workspace?:boolean; profile:string; timezone:string; default_overstock_days:number
  demo: boolean; name: string; currency: string; presets: Record<string,Shock>
  defaults: { weights:number[]; horizon:Horizon; critical:number; warning:number; review:number; cover:number; high:number; severe:number; wape:number }
}
export type Item = {
  sku:string; name:string; origin?:string; available?:number; demand?:Value; coverage?:Value; safety:number
  order_qty?:number|null; empty?:string; order_date?:string; lead:number; risk:string; run:string|null
  lost?:Value; capital?:Value; excess?:number; below_safety?:boolean; wape?:Value; reliability:string
  incoming?:number; low?:string; reason:string
}
export type DemandSeries = {dates:string[];observed:Value[];predicted:Value[];first:string|null}
export function bySku<T extends {sku:string}>(rows:T[],keys:string[]) {
  const index=new Map(rows.map(r=>[r.sku,r]))
  return keys.map(key=>index.get(key)).filter((row):row is T=>row!==undefined)
}
export type Dashboard = {
  metrics: Record<string,number|null> & { capital:Value }
  count:number; origin:string|null; value:Value; rows:Item[]; valid:Item[]; queue:string[]
  chart:DemandSeries; overview_groups:Record<string,string[]>
}
export type Plan = {
  metrics:Record<string,number|null>; feasible:boolean; violations:string[]; status:string
  rows: {sku:string;qty:number;lost:number;excess:number}[]
}
export type Simulation = Record<"A"|"B"|"C",Plan> & {
  id?:number; origin:string; horizon:Horizon; seconds:number; excluded:Record<string,string>
  gaps:Record<string,Record<string,{delta:number|null}>>
  sensitivity:Record<string,Record<string,number|null>[]>
}
export const risks = ["Critique","Élevé","Faible","Normal","Indisponible"]
export const factors:Factor[] = ["demand","delay","budget","cost"]
export const cases = ["A","B","C"] as const
export const horizons:Horizon[] = [7,14,30]

export function filterItems(rows:Item[], search:string, level:string, key:keyof Item, dir:number) {
  const text = search.trim().toLowerCase()
  return rows.filter(r => (!level || r.risk === level) &&
    (r.sku+" "+r.name).toLowerCase().includes(text)).sort((a,b) => {
    const x=a[key], y=b[key]
    if (x==null || y==null) return Number(x==null)-Number(y==null)
    if (key==="risk") return dir*(risks.indexOf(a.risk)-risks.indexOf(b.risk))
    if (key==="sku" || key==="name") return dir*String(x).localeCompare(String(y))
    return dir*(Number(x)-Number(y))
  })
}
export const localeCode = (en:boolean) => en ? "en-GB" : "fr-FR"
export function number(value:Value, en:boolean, decimals=0, unit="", signed=false) {
  if(value==null || value==="" || !Number.isFinite(Number(value))) return "—"
  return Number(value).toLocaleString(localeCode(en),{minimumFractionDigits:decimals, maximumFractionDigits:decimals,
    signDisplay:signed?"exceptZero":"auto"}) + (unit?" "+unit:"")
}
export function date(value:string|null|undefined,en:boolean, year=false) {
  return value ? new Date(value+"T12:00:00").toLocaleDateString(localeCode(en),
    {day:"numeric",month:"short",year:year?"numeric":undefined}) : "—"
}

// The current inventory API emits French sentences. Preserve all known constraints in English.
const messages: Record<string,string> = {
  "Stock absent ou réservations incohérentes.":"Missing count or inconsistent reservations.",
  "Date de comptage différente de la dernière vente. Vérifier le stock.":"The count and last sale dates differ. Check the stock.",
  "Prévision F2H absente ou incomplète. Relancer F2.":"Missing or incomplete F2H forecast. Run F2 again.",
  "Horizon inférieur au délai fournisseur. Prolonger la prévision.":"The forecast is shorter than the lead time. Extend it.",
  "Aucun jour prévu après le délai fournisseur.":"No forecast day remains after the lead time.",
  "Stock suffisant après le délai sur cet horizon.":"Stock is sufficient after the lead time within this horizon.",
  "Tension avant livraison possible. Vérifier une livraison accélérée.":"Possible shortage before receipt. Check expedited delivery.",
  "Ventes perdues possibles avant réception, envisager une urgence.":"Sales may be lost before receipt. Consider urgent delivery.",
  "Revue limitée par la fin de l’horizon.":"Review limited by the end of the forecast.",
  "Lot minimum incompatible avec la capacité ou le plafond.":"Minimum lot exceeds capacity or the order limit.",
  "Quantité ajustée au lot, au plafond ou à la capacité.":"Quantity adjusted for the minimum lot, order limit or capacity.",
  "Commande échue exclue, vérifier sa réception.":"Overdue order excluded. Check receipt.",
  "Minimum financier fournisseur à vérifier sur le panier.":"Check the minimum supplier spend across the basket.",
  "Prévision fragile ou non évaluée, validation humaine nécessaire.":"Unreliable or unassessed forecast. Review required.",
}
export function reasonText(reason:string,en:boolean){
  if(!en) return reason
  let rest=reason
  const output:string[]=[]
  const need=/^Besoin de (\d+) u\. pour préserver (\d+) u\. de sécurité sur (\d+) j\./
  const match=need.exec(rest)
  if(match){
    output.push(`${match[1]} units needed to protect ${match[2]} units of safety stock over ${match[3]} days.`)
    rest=rest.slice(match[0].length).trim()
  }
  while(rest){
    const phrase=Object.keys(messages).find(k=>rest.startsWith(k))
    if(!phrase){
      output.push("Review the original constraints in French before placing any order.")
      break
    }
    output.push(messages[phrase])
    rest=rest.slice(phrase.length).trim()
  }
  return output.join(" ")
}
