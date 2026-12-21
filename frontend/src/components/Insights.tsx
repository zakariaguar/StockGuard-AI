import { useState, Suspense, lazy } from "react"
import { useQuery } from "@tanstack/react-query"
import { useStore } from "@/layouts/Root"
import { useTheme } from "@/lib/theme"
import { useLocale } from "@/lib/locale"
import { type Item, type Value, filterItems } from "@/lib/domain"
import { request } from "@/services/api"
import { Drawer, Loading, Failure } from "./Controls"

const Chart=lazy(()=>import("./Chart"))
type Stock=Item & {arrival?:string}
type Portfolio={rows:Stock[];paths:Record<string,{date:string;remaining:Value;lost:Value}[]>}
type Policy={policy:string;service:number|null;spent:number;margin:number;feasible:boolean}

function PortfolioView({data,select}:{data:Portfolio;select:(sku:string)=>void}){
  const {n,t,dt,day}=useLocale()
  const {money,h}=useStore()
  const [tab,set]=useState(0)
  const [date,pick]=useState(0)
  const names=[t("Risque","Risk"),t("Capital","Capital"),t("Livraisons","Receipts")]
  const rows=data.rows.filter(r=>r.run)
  const days=data.paths[rows[0]?.sku]||[]
  const excess=filterItems(rows.filter(r=>!!r.excess),"","","capital",-1)
  const orders=rows.filter(r=>r.order_qty&&r.order_date&&r.arrival)
    .sort((a,b)=>a.order_date!.localeCompare(b.order_date!))
  const sorted=filterItems(rows,"","","risk",1)
  const end=days.at(-1)?.date
  const ticks=[rows[0]?.origin,...days.map(d=>d.date)]
  return <>
    <div className="segments">{names.map((name,i)=><button key={i} aria-pressed={i===tab} onClick={()=>set(i)}>{name}</button>)}</div>
    <small>{dt(rows[0]?.origin,true)} — {dt(end,true)} · {h} {day} · {n(rows.length)} SKU</small>
    {!rows.length?<p>{t("Aucune projection disponible","No projections available")}</p>:
    tab===0?<><h2>{t("Stock projeté sans nouvel achat","Projected stock without new orders")}</h2>
      <p>{t("Choisir un jour pour lire le solde de chaque référence. Sélectionner une ligne pour le détail.","Choose a day to see closing stock by SKU. Select a row for details.")}</p>
      <label className="row">{dt(days[date]?.date,true)}<input aria-label={t("Jour","Day")} type="range" value={date} min={0} max={days.length-1} onChange={e=>pick(+e.target.value)}/></label>
      <small>{t("× épuisé · − sous le seuil · + au seuil ou au-dessus","× depleted · − below safety · + at or above safety")}</small>
      {sorted.map(r=><button key={r.sku} className="matrix" title={r.name} onClick={()=>select(r.sku)}>
        <code>{r.sku}</code><span>{data.paths[r.sku].map((d,i)=>{
          const v=Number(d.remaining)
          return <i key={i} title={dt(d.date)+" · "+n(d.remaining,1)} data-active={i===date}
            className={v===0?"red":v<r.safety?"yellow":"green"}>{v===0?"×":v<r.safety?"−":"+"}</i>
        })}</span><b>{n(data.paths[r.sku][date]?.remaining,1)}</b>
      </button>)}</>:tab===1?<><h2>{t("Capital excédentaire","Excess capital")} · {money}</h2>
      {excess.length?excess.map(r=><button className="stack rank" key={r.sku} onClick={()=>select(r.sku)}>
        <span className="row"><code>{r.sku}</code><span className="name">{r.name}</span><b>{n(r.capital,2)}</b></span>
        <meter min={0} max={Number(excess[0].capital)||1} value={Number(r.capital)}/>
      </button>):<p>{t("Aucun surstock projeté","No projected overstock")}</p>}</>:
      <><h2>{t("De la commande à la réception","From order to receipt")}</h2>
        <small>{t("Propositions avant optimisation budgétaire","Suggestions before budget optimisation")}</small>
        {!orders.length&&<p>{t("Aucune commande proposée","No orders proposed")}</p>}
        {orders.map(r=><button className="stack rank" key={r.sku} title={r.name} onClick={()=>select(r.sku)}>
          <span className="row"><code>{r.sku}</code>{dt(r.order_date)} → {dt(r.arrival)}<b>{n(r.order_qty,0,"u.")}</b></span>
          <span className="track">{ticks.map(d=><i key={d} className={d===r.arrival?"green":d===r.order_date?"orange":d!>r.order_date!&&d!<r.arrival!?"blue":""}/>)}</span>
        </button>)}</>}
  </>
}

export function Insights({close,select}:{close:()=>void;select:(sku:string)=>void}){
  const {t}=useLocale()
  const {h,shop}=useStore()
  const q=useQuery({queryKey:["portfolio",h,shop.defaults],staleTime:0,queryFn:({signal})=>request<Portfolio>("/replenishment",{
    method:"POST",headers:{"Content-Type":"application/json"},signal,body:JSON.stringify({...shop.defaults,horizon:h,record_alerts:false})})})
  return <Drawer close={close} title={t("Analyse du stock","Stock analysis")}>
    {q.isFetching?<Loading/>:q.isError||!q.data?<Failure retry={q.refetch}/>:<PortfolioView data={q.data} select={select}/>}
  </Drawer>
}

// Baseline only. No simulated perturbation or historical replay is sent to F9.
export function Strategies({body,close}:{body:string;close:()=>void}){
  const {n,t}=useLocale()
  const {money}=useStore()
  const {colors}=useTheme()
  const {budget,horizon,strategy,weights}=JSON.parse(body)
  const args=JSON.stringify({budget,horizon,strategy,weights})
  const q=useQuery({queryKey:["comparison",args],retry:false,queryFn:({signal})=>request<{totals:Policy[]}>("/comparison",{
    method:"POST",headers:{"Content-Type":"application/json"},body:args,signal})})
  const labels=[t("Service","Fill rate"),t("Dépenses","Spend"),t("Marge estimée","Estimated margin")]
  const [metric,set]=useState(0)
  const key=(["service","spent","margin"] as const)[metric]
  const rows=q.data?.totals??[]
  const unit=metric?money:"%"
  const opts={
    grid:{left:32,right:92,top:4,bottom:4},xAxis:{type:"value",show:false,max:metric?undefined:100},
    yAxis:{type:"category",inverse:true,data:rows.map(r=>r.policy)},
    tooltip:{trigger:"axis",confine:true,renderMode:"richText",valueFormatter:(v:number)=>n(v,2,unit)},
    series:[{name:labels[metric],type:"bar",barWidth:17,itemStyle:{borderRadius:3},
      data:rows.map(r=>({value:r[key],itemStyle:{color:r.policy==="P3"?colors.orange:colors.blue}})),
      label:{show:true,position:"right",color:colors.text,formatter:({value}:{value:number})=>n(value,2)}}]}
  return <Drawer close={close} title={t("Stratégies de référence","Baseline strategies")}>
    <p>{t("Même demande prévue et même budget que le plan A, sans perturbation. Résultats simulés.","Same forecast and budget as plan A, without disruption. Simulated results.")}</p>
    <b>{n(budget,2,money)}</b>
    {q.isPending?<Loading/>:q.isError?<Failure retry={q.refetch}/>:<>
      <select aria-label={t("Indicateur","Metric")} value={metric} onChange={e=>set(+e.target.value)}>{labels.map((l,i)=><option key={l} value={i}>{l} · {i?money:"%"}</option>)}</select>
      <Suspense fallback={<Loading/>}><Chart options={opts} label={labels[metric]}/></Suspense>
      {rows.map(r=><div key={r.policy} className="row"><code>{r.policy}</code>
        <p>{({P1:t("Fixe 28 jours","Fixed 28 days"),P2:t("Moyenne mobile 7 j","7-day average"),
          P3:t("Optimisation","Optimisation"),H:t("Heuristique F2 + F5","F2 + F5 heuristic")} as Record<string,string>)[r.policy]}
          {!r.feasible&&t(" · Irréalisable"," · Infeasible")}</p><b>{n(r[key],2,unit)}</b></div>)}
    </>}
  </Drawer>
}
