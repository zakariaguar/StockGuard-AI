import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Link, useLocation } from "react-router-dom"
import { Archive, ArrowDown, ArrowUp, ArrowUpRight, ArrowUpDown, CalendarDays, ChevronLeft, ChevronRight,
  CircleAlert, Coins, ListFilter, RefreshCw, Search, ShoppingCart, SlidersHorizontal } from "lucide-react"
import { useStore } from "@/layouts/Root"
import { useLocale } from "@/lib/locale"
import { type Dashboard as Data, type Item, filterItems, risks } from "@/lib/domain"
import { request } from "@/services/api"
import { Loading, Failure, Period, Drawer } from "@/components/Controls"
import Demand from "@/components/Demand"
import { Insights } from "@/components/Insights"
import Health from "@/components/Health"

function Risk({item}:{item:Item}){
  const {levels}=useLocale()
  const i=risks.indexOf(item.risk)
  return <span className={"tag "+["red","orange","yellow","green","dim"][i]}><i className="dot"/>{levels[i]||"—"}</span>
}

function Details({r,close}:{r:Item;close:()=>void}){
  const {t,dt,n,day,reason}=useLocale()
  const {money}=useStore()
  const facts=[
    [t("Stock disponible","Available stock"),n(r.available)],
    [t("Stock de sécurité","Safety stock"),n(r.safety)],
    [t("Entrées attendues","Expected receipts"),n(r.incoming)],
    [t("Demande prévue","Forecast demand"),n(r.demand,1)],
    [t("Première rupture estimée","First projected stockout"),dt(r.empty,true)],
    [t("Délai fournisseur","Supplier lead time"),n(r.lead,0,day)],
    [t("Commander le","Order date"),dt(r.order_date,true)],
    [t("Quantité proposée","Recommended quantity"),n(r.order_qty)],
    [t("Capital excédentaire","Excess capital"),n(r.capital,2,money)],
    ["WAPE",r.wape==null?"—":n(Number(r.wape)*100,2,"%")]
  ]
  return <Drawer title={r.name} close={close}>
    <div className="row"><code>{r.sku}</code><Risk item={r}/></div>
    {facts.map(([k,v])=><div key={k} className="row"><p>{k}</p><b>{v}</b></div>)}
    <hr/>
    {!r.run?<p>{reason(r.reason)}</p>:
      <><p>{t("Ventes observées utilisées comme estimation de la demande.","Observed sales are used as a proxy for demand.")}</p>
      <p className={r.reliability!=="Sous le seuil"?"notice":""}>{reason(r.reason)}</p></>}
    <Link className="btn" to={"/stockouts?sku="+encodeURIComponent(r.sku)}>{t("Projection quotidienne","Daily projection")}</Link>
    <small>{t("Aucune commande transmise.","No order submitted.")}</small>
  </Drawer>
}

const colors=["blue","orange","yellow","green"]
function Band({data}:{data:Data}){
  const {n,t}=useLocale()
  const {money}=useStore()
  const m=data.metrics
  const items=[
    [t("Valeur du stock","Inventory value"),n(data.value),money,t("Produits actifs","Active products")+" · "+n(data.count)],
    [t("Risque de rupture","At risk of stockout"),n(m.at_risk),"/ "+data.valid.length,t("Sur la période","Within horizon")],
    [t("Capital immobilisé","Tied-up capital"),n(m.capital),money,t("Produits en surstock","Excess SKUs")+" · "+n(m.excess_count)],
    [t("À réapprovisionner","To replenish"),n(m.order_count),t("réf.","SKUs"),n(m.order_units)+" "+t("unités proposées","units suggested")]
  ]
  return <section className="band">{items.map(([label,value,unit,sub],i)=>{
    const Icon=[Archive,CircleAlert,Coins,ShoppingCart][i]
    return <div key={label}><div className="icon-label">{label}<Icon className={colors[i]} size={17}/></div>
      <b>{value} <small>{unit}</small></b><p>{sub}</p></div>
  })}</section>
}

function Inventory({data}:{data:Data}){
  const {n,t,levels,dt,day}=useLocale()
  const location=useLocation()
  const [active,setActive]=useState(-1)
  const [analyze,inspect]=useState(false)
  const [search,setSearch]=useState("")
  const [risk,setRisk]=useState("")
  const [selected,select]=useState<Item>()
  const [sort,setSort]=useState<keyof Item>("risk")
  const [dir,setDir]=useState(1)
  const [page,setPage]=useState(0)
  useEffect(()=>{if(location.hash==="#inventory") document.getElementById("product-search")?.focus()},[location])
  const index=new Map(data.rows.map(r=>[r.sku,r]))
  const queue=data.queue.map(sku=>index.get(sku)).filter((r):r is Item=>!!r)
  const subset=active===4?queue:active===-1?data.rows:data.valid.filter(r=>
    [r.risk==="Normal",r.risk!=="Normal",!!r.excess,r.below_safety][active])
  const rows=filterItems(subset,search,risk,sort,dir)
  const columns:[keyof Item,string][]=[["sku",t("Réf.","SKU")],["name",t("Désignation","Product")],
    ["available",t("Dispo.","Stock")],["demand",t("Demande","Demand")],["coverage",t("Couv.","Cover")],
    ["risk",t("Risque","Risk")],["order_qty",t("À commander","Order qty")]]
  const setGroup=(i:number)=>{
    setActive(i===active?-1:i);setRisk("");setSearch("");setPage(0)
    if(i===4||window.innerWidth<1000)document.getElementById("inventory")?.scrollIntoView()
  }
  return <div className="grid12">
    <Demand data={data}/><Health data={data} active={active} select={setGroup}/>
    <section className="panel major tablepanel" id="inventory">
      <div className="row wrap"><h2>{t("Inventaire","Inventory")} <small> / {rows.length}</small></h2>
        <div className="grouped wrap">
          <button className="link insights" onClick={()=>inspect(true)}>{t("Analyser","Analyse")} <ArrowUpRight size={13}/></button>
          {active>=0&&<button className="link" onClick={()=>setGroup(-1)}>{t("Tout afficher","Clear view")}</button>}
          <label className="filter"><Search size={14}/><input id="product-search" placeholder={t("Produit ou réf.","Product or SKU")} aria-label={t("Chercher","Search")} value={search} onChange={e=>{setSearch(e.target.value);setPage(0)}}/></label>
          <label className="filter"><ListFilter size={14}/><select value={risk} aria-label={t("Filtrer le risque","Filter risk")} onChange={e=>{setRisk(e.target.value);setPage(0)}}>
            <option value="">{t("Tous risques","All risks")}</option>{risks.map((k,i)=><option key={k} value={k}>{levels[i]}</option>)}</select></label>
        </div></div>
      <div className="scroll"><table><thead><tr>{columns.map(([k,label])=><th key={k} aria-sort={sort!==k?"none":dir===1?"ascending":"descending"}>
        <button onClick={()=>{setPage(0);setDir(k===sort?-dir:1);setSort(k)}}>{label}{sort===k?(dir===1?<ArrowUp size={12}/>:<ArrowDown size={12}/>):<ArrowUpDown size={11}/>}</button>
      </th>)}</tr></thead>
      <tbody>{rows.slice(page*10,page*10+10).map(r=><tr key={r.sku} onClick={()=>select(r)}>
        <td><button className="mono blue" aria-label={r.name}>{r.sku}</button></td>
        <td title={r.name}><div className="name">{r.name}</div></td>
        <td>{n(r.available)}</td><td>{n(r.demand,1)}</td><td>{n(r.coverage,1,day)}</td>
        <td><Risk item={r}/></td><td>{r.order_qty===0?t("Aucun","None"):n(r.order_qty,0,"u.")}</td>
      </tr>)}</tbody></table></div>
      {!rows.length&&<p className="empty">{t("Aucun produit correspondant","No matching product")}</p>}
      <footer><span>{t("10 lignes par page","10 rows per page")}</span><div className="grouped">
        <button className="icon" aria-label={t("Précédent","Previous")} disabled={!page} onClick={()=>setPage(page-1)}><ChevronLeft size={16}/></button>
        {page+1} / {Math.max(1,Math.ceil(rows.length/10))}
        <button className="icon" aria-label={t("Suivant","Next")} disabled={(page+1)*10>=rows.length} onClick={()=>setPage(page+1)}><ChevronRight size={16}/></button>
      </div></footer>
    </section>
    <section className="panel minor queue"><div className="row"><h2>{t("Décisions prioritaires","Priority decisions")}</h2>
      <span className="tag orange">{queue.length}</span></div>
      {queue.slice(0,4).map((r,i)=><button className="decision" key={r.sku} onClick={()=>select(r)}>
        <span className="mono dim">0{i+1}</span><span className="decisionText"><strong>{r.name}</strong>
        <small>{r.empty?t("Rupture","Stockout")+" "+dt(r.empty):t("Seuil","Threshold")+" "+dt(r.low)} · {t("Délai","Lead")} {n(r.lead,0,day)}</small></span>
        <b className="orange">{r.order_qty==null?t("Vérifier","Review"):n(r.order_qty,0,"u.")}</b><ChevronRight className="dim" size={14}/>
      </button>)}
      {!queue.length?<p className="empty">{data.valid.length?t("Aucune urgence","No urgent action"):t("Prévisions indisponibles","Forecasts unavailable")}</p>:
        <button className="link" onClick={()=>setGroup(4)}>{active===4?t("Tout afficher","Show all"):t("Filtrer les priorités","Filter priorities")} <ArrowUpRight size={14}/></button>}
    </section>
    {analyze&&<Insights close={()=>inspect(false)} select={sku=>{inspect(false);select(data.rows.find(r=>r.sku===sku))}}/>}
    {selected&&<Details r={selected} close={()=>select(undefined)}/>}
  </div>
}

export default function Dashboard(){
  const {t,dt,nav}=useLocale()
  const {h,setH,shop,original}=useStore()
  const q=useQuery({queryKey:["dashboard",h,shop.defaults],queryFn:({signal})=>
    JSON.stringify(shop.defaults)===JSON.stringify(original)?request<Data>("/dashboard?horizon="+h,{signal}):
      request<Data>("/dashboard",{method:"POST",signal,headers:{"Content-Type":"application/json"},body:JSON.stringify({...shop.defaults,horizon:h})})})
  const d=q.data
  return <div className="page">
    <div className="row title wrap"><div><h1>{nav[0]}</h1><p className="grouped"><CalendarDays size={14}/>{t("Situation au","As of")} {dt(d?.origin,true)}</p></div>
      <div className="grouped wrap">
        <button aria-label={t("Actualiser","Refresh")} className="icon" disabled={q.isFetching} onClick={()=>q.refetch()}><RefreshCw size={15}/></button>
        <Period value={h} change={setH}/><Link className="btn primary" to="/simulation"><SlidersHorizontal size={16}/>{t("Simuler","Simulate")}</Link>
      </div></div>
    {q.isPending?<Loading/>:q.isError||!d?<Failure retry={q.refetch}/>:!d.count?<div className="empty">{t("Catalogue vide. Importer les produits et les ventes via l’API.","Empty catalogue. Import products and sales via the API.")}</div>:
    <><Band data={d}/>{d.valid.length<d.count&&<div className="notice">{t("Projections partielles. Vérifier les stocks et les prévisions F2H.","Incomplete projections. Check counts and F2H forecasts.")}</div>}
      <Inventory data={d} key={h+":"+q.dataUpdatedAt}/></>}
  </div>
}
