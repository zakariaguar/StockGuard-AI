import { useState } from "react"
import { useStore } from "@/layouts/Root"
import { useLocale } from "@/lib/locale"
import { bySku } from "@/lib/domain"
import { Drawer, Loading, Failure } from "./Controls"
import { type Portfolio, ProjectionCells, DeliveryTrack, usePortfolio } from "./Portfolio"


function PortfolioView({data,select}:{data:Portfolio;select:(sku:string)=>void}){
  const {n,t,dt,day}=useLocale()
  const {money,h}=useStore()
  const [tab,set]=useState(0)
  const [date,pick]=useState(0)
  const names=[t("Risque","Risk"),t("Capital","Capital"),t("Livraisons","Receipts")]
  const rows=data.rows.filter(r=>r.run)
  const days=data.paths[rows[0]?.sku]||[]
  const excess=bySku(rows,data.views.overstock).filter(r=>r.excess)
  const orders=bySku(rows,data.views.replenishment).filter(r=>r.order_qty&&r.order_date&&r.arrival)
  const sorted=bySku(rows,data.views.stockouts)
  const end=days.at(-1)?.date
  return <>
    <div className="segments">{names.map((name,i)=><button key={i} aria-pressed={i===tab} onClick={()=>set(i)}>{name}</button>)}</div>
    <small>{dt(rows[0]?.origin,true)} — {dt(end,true)} · {h} {day} · {n(rows.length)} {t("produits","products")}</small>
    {!rows.length?<p>{t("Aucune projection disponible","No projections available")}</p>:
    tab===0?<><h2>{t("Stock projeté sans nouvel achat","Projected stock without new orders")}</h2>
      <p>{t("Choisir un jour pour lire le solde de chaque référence. Sélectionner une ligne pour le détail.","Choose a day to see closing stock by product. Select a row for details.")}</p>
      <label className="row">{dt(days[date]?.date,true)}<input aria-label={t("Jour","Day")} type="range" value={date} min={0} max={days.length-1} onChange={e=>pick(+e.target.value)}/></label>
      <small>{t("× épuisé · − sous le seuil · + au seuil ou au-dessus","× depleted · − below safety · + at or above safety")}</small>
      {sorted.map(r=><button key={r.sku} className="matrix" title={r.name} onClick={()=>select(r.sku)}>
        <code>{r.sku}</code><ProjectionCells days={data.paths[r.sku]} active={date} name={r.name}/><b>{n(data.paths[r.sku][date]?.remaining,1)}</b>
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
          <DeliveryTrack row={r} days={days}/>
        </button>)}</>}
  </>
}

export function Insights({close,select}:{close:()=>void;select:(sku:string)=>void}){
  const {t}=useLocale()
  const {h,shop}=useStore()
  const q=usePortfolio("replenishment",{...shop.defaults,horizon:h})
  return <Drawer close={close} title={t("Analyse du stock","Stock analysis")}>
    {q.isFetching?<Loading/>:q.isError||!q.data?<Failure retry={q.refetch}/>:<PortfolioView data={q.data} select={select}/>}
  </Drawer>
}
