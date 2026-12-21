import {useState,type ReactNode} from "react"
import {useQuery} from "@tanstack/react-query"
import {useLocation} from "react-router-dom"
import {Play,History} from "lucide-react"
import {useLocale} from "@/lib/locale"
import {useStore} from "@/layouts/Root"
import {request} from "@/services/api"
import {type Row,Numeric,Field,QueryState,Export} from "./Business"

export function usePlan(){
  const {shop,h}=useStore()
  const {state}=useLocation()
  const [plan,update]=useState({budget:3500,strategy:"D",weights:shop.defaults.weights,priorities:[1,2,3,4,5],reserve:0,...state?.plan} as
    {budget:number;strategy:string;weights:number[];priorities:number[];reserve:number})
  const {budget,strategy,priorities,reserve,weights}=plan
  return {plan,update,args:{horizon:h,budget,strategy,priorities,reserve,weights:strategy==="D"?weights:shop.defaults.weights}}
}
export function Planner({config,children,pending,run,label,disabled=false}:{config:ReturnType<typeof usePlan>;children?:ReactNode;pending:boolean;run:()=>void;label:string;disabled?:boolean}){
  const {t}=useLocale(),{money}=useStore()
  const {plan:p,update:set}=config
  const weights=p.strategy==="D",valid=!weights||p.weights.reduce((a,b)=>a+b,0)===100
  return <form className="panel" onSubmit={e=>{e.preventDefault();if(valid&&!pending&&!disabled)run()}}><fieldset className="stack" disabled={pending}>
    <h2>{t("Configuration","Configuration")}</h2>
    <Numeric label={"Budget · "+money} min={0} max={999999999} step={0.01} value={p.budget} change={budget=>set({...p,budget})}/>
    <Field label={t("Objectif","Objective")}><select value={p.strategy} onChange={e=>set({...p,strategy:e.target.value})}>
      {t("A · Maximiser la marge|B · Réduire les pertes|C · Produits prioritaires|D · Objectifs équilibrés","A · Maximise margin|B · Minimise unmet demand|C · Prioritise essentials|D · Balanced objectives").split("|").map(s=><option key={s[0]} value={s[0]}>{s}</option>)}</select></Field>
    {weights&&<div className="triple">{p.weights.map((w,i)=><Numeric key={i} label={[t("Marge","Margin"),"Service",t("Priorité","Priority")][i]+" %"} max={100} value={w} change={v=>set({...p,weights:p.weights.map((x,k)=>k===i?v:x)})}/>)}</div>}
    {!valid&&<div className="notice" role="alert">{t("Total attendu de 100 %","Weights must total 100%")}</div>}
    <details><summary>{t("Priorités et réserve","Priorities and reserve")}</summary>
      <div className="triple">{p.priorities.map((w,i)=><Numeric label={"P"+(i+1)} key={i} min={1} max={100} value={w} change={v=>set({...p,priorities:p.priorities.map((x,k)=>i===k?v:x)})}/>)}
        <Numeric label={t("Réserve %","Reserve %")} value={p.reserve} change={reserve=>set({...p,reserve})} max={100}/></div>
    </details>
    {children}
    <button type="submit" className="btn primary" disabled={disabled||pending||!valid}><Play size={14}/>{pending?t("Calcul en cours…","Computing…"):label}</button>
    <small>{t("Calcul indicatif · Aucune commande transmise","Projections only · No orders placed")}</small>
  </fieldset></form>
}

export function Archive({path,render}:{path:"optimization"|"simulation";render:(r:Row)=>ReactNode}){
  const {t}=useLocale()
  const [show,set]=useState(false),[id,pick]=useState("")
  const q=useQuery({queryKey:["history",path],enabled:show,queryFn:()=>request<Row[]>("/"+path)})
  const archive=useQuery({queryKey:["archive",path,id],enabled:!!id,queryFn:()=>request<Row>("/"+path+"/"+encodeURIComponent(id))})
  return <section className="panel stack archive">
    <button className="link" aria-expanded={show} onClick={()=>{set(!show);pick("")}}><History size={16}/>{t("Historique des calculs enregistrés","Saved runs")}</button>
    {show&&<><QueryState q={q}/>{q.data&&(!q.data.length?<small>{t("Aucune archive dans ce magasin","No archives for this store")}</small>:
      <select aria-label={t("Archive","Archive")} value={id} onChange={e=>pick(e.target.value)}><option value="">{t("Sélectionner une archive","Choose a saved run")}</option>
        {q.data.map(r=><option key={r.run_id??r.id} value={r.run_id??r.id}>{r.scenario_name??r.strategy} · {r.run_id??r.created_at}</option>)}</select>)}
      {id&&<QueryState q={archive}/>}
      {id&&archive.data&&<><div className="row"><small>{t("Archive · lecture seule","Archive · read only")}</small><Export name={path+"-archive"} data={archive.data}/></div>{render(archive.data)}</>}
    </>}
  </section>
}

export function useStatus(){
  const {t,en,reason}=useLocale()
  const words:Record<string,string>={
    "Optimal":"Optimal","Heuristique":"Heuristic","Réalisable":"Feasible · optimum unproven","Irréalisable":"Infeasible",
    "Besoin F5 couvert.":"F5 requirement covered.","Aucun achat proposé par F5.":"No F5 order suggested.",
    "Aucun lot compatible avec les bornes et la capacité.":"No lot fits the limits and capacity.",
    "Montant maximal du panier inférieur au minimum fournisseur à cette date.":"The largest basket cannot meet the supplier minimum on this date.",
    "Fournisseur absent du magasin.":"Missing supplier in this store.",
    "Coût, lot ou quantités invalides.":"Invalid cost, lot or quantities.",
    "Priorité, minimum ou prévisions invalides.":"Invalid priority, minimum or forecast.",
    "Plafond inférieur au lot minimum.":"Cap below minimum lot.",
    "Date de commande ou de réception non exploitable.":"Invalid order or receipt date.",
    "Fournisseur requis pour le minimum financier.":"Supplier required for minimum spend.",
    "Capacité incorrecte.":"Invalid capacity.","Réception ou date incohérente.":"Inconsistent receipt or date.",
    "Projection incohérente ou capacité déjà dépassée sans achat.":"Inconsistent projection or capacity exceeded without buying.",
    "Besoin indéterminé, horizon insuffisant":"Unknown need, short horizon",
    "Aucune quantité F5 commandable":"No orderable F5 quantity",
    "Minimum du panier fournisseur inaccessible":"Supplier basket minimum unreachable",
    "Capacité insuffisante":"Insufficient capacity","Lot ou plafond incompatible":"Lot or cap incompatible",
    "Aucune vente récupérable, achat sans gain pour cet objectif":"No recoverable sales or gain for this objective",
    "Non retenu dans ce plan sous objectifs et contraintes communs":"Not selected under the joint constraints and objective",
    "Entièrement financé":"Fully funded","Partiellement financé":"Partially funded"
  }
  return (s:string)=>{
    if(!s)return "—"
    if(s==="Réalisable")return t("Réalisable · optimalité non prouvée",words[s])
    if(!en)return s
    if(s.startsWith("Arbitrage global"))return s.replace("Arbitrage global","Portfolio trade-off").replace("Reste","Remaining").replace("u. du besoin F5.","units of F5 need.").replace("Aucune vente supplémentaire estimée au-delà.","No additional sales expected beyond this quantity.").replace("Solde inférieur au coût d’un conditionnement.","Balance below pack cost.")
    return words[s]||reason(s)
  }
}
