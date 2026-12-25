import {useState} from "react"
import {Link,useSearchParams} from "react-router-dom"
import {useMutation,useQueryClient} from "@tanstack/react-query"
import {useLocale} from "@/lib/locale"
import {useTheme} from "@/lib/theme"
import {usePortfolio} from "@/components/Portfolio"
import {bySku,risks} from "@/lib/domain"
import {useStore} from "@/layouts/Root"
import {Drawer} from "@/components/Controls"
import {type Row,Page,Panel,Grid,Stats,Plot,Facts,Problem,QueryState,post,Refresh} from "@/components/Business"

const paths=["stockouts","overstock","replenishment"]
export function Badge({value}:{value:string}){
  const {levels}=useLocale()
  const i=risks.indexOf(value)
  return <span className={"tag "+["red","orange","yellow","green","dim"][i]}><i className="dot"/>{levels[i]||"—"}</span>
}
export function Projection({r,days}:{r:Row;days:Row[]}){
  const {t,n,dt}=useLocale(),{colors:c}=useTheme()
  const stock=t("Solde","Balance"),incoming=t("Réceptions","Receipts"),safety=t("Sécurité","Safety")
  return <><div className="grouped wrap small"><span className="blue">{stock}</span><span className="green">{incoming}</span><span className="orange">{safety}</span></div>
    <Plot label={stock} options={{grid:{top:10,left:43,right:12,bottom:28},tooltip:{trigger:"axis",renderMode:"richText",confine:true,valueFormatter:(v:number)=>n(v,1,"u.")},
      xAxis:{type:"category",data:days.map(d=>dt(d.date)),axisLabel:{hideOverlap:true}},yAxis:{type:"value",splitNumber:4},
      series:[{type:"bar",name:incoming,data:days.map(d=>d.incoming),itemStyle:{color:c.green}},
        {type:"line",name:stock,data:days.map(d=>d.remaining),showSymbol:false,itemStyle:{color:c.blue}},
        {type:"line",name:safety,data:days.map(()=>r.safety),showSymbol:false,itemStyle:{color:c.orange},lineStyle:{type:"dashed"}}]}}/>
  </>
}
export function Reliability({value,compact=false}:{value:string;compact?:boolean}){
  const {t}=useLocale()
  const labels:Record<string,string>={
    high:t("Fiabilité élevée","High reliability"), medium:t("Fiabilité moyenne","Moderate reliability"),
    low:t("Fiabilité faible","Low reliability"),unknown:t("Données insuffisantes","Insufficient data")
  }
  return <div className="stack">
    <span className={"tag "+(value==="high"?"green":value==="low"?"red":"yellow")}>{labels[value]||labels.unknown}</span>
    {!compact&&(!value||value==="unknown")&&<p>{t("L’historique ne permet pas encore de mesurer la fiabilité de cette prévision.","There is not enough history to assess forecast reliability yet.")}</p>}
    {!compact&&value==="low"&&<p className="notice">{t("Les ventes de ce produit sont difficiles à prévoir. Vérifiez les quantités recommandées avant de commander.","Sales are hard to predict for this product. Check quantities before ordering.")}</p>}
  </div>
}
export function Advice({r}:{r:Row}){
  const {t,n,dt,day}=useLocale()
  if(!r.run)return <Link className="link" to="/data">{t("Vérifier les dates et analyser mon magasin","Check dates and analyse my store")}</Link>
  return <div className="stack">
    <h2>{t("Pourquoi cette recommandation ?","Why this recommendation?")}</h2>
    <p>{r.order_qty?t("Commandez ","Order ")+n(r.order_qty,0,"u.")+" · "+dt(r.order_date,true)+". "+
      (r.empty?t("Rupture prévue le ","Stock may run out on ")+dt(r.empty,true):t("Pour maintenir votre réserve de ","To maintain your safety stock of ")+n(r.safety,0,"u."))+
      ". "+t("Délai de livraison","Delivery time")+" · "+n(r.lead,0,day)+".":
      r.excess?t("Avant de racheter, écoulez le surplus ou réduisez la prochaine livraison.","Sell through the excess or reduce the next delivery before buying more."):
      r.order_qty==null||r.risk!=="Normal"?t("Vérifiez les délais et les quantités minimales avec le fournisseur.","Check lead time and minimum quantities with your supplier."):
      t("Les quantités prévues couvrent les besoins de la période.","Expected stock covers this period’s needs.")}</p>
    {r.empty&&r.arrival&&r.empty<r.arrival&&<p className="notice">{t("Demandez une livraison anticipée pour éviter la rupture.","Ask for an earlier delivery to avoid running out.")}</p>}
    <Reliability value={r.confidence}/>
  </div>
}

export default function Stock({mode}:{mode:number}){
  const {h,money}=useStore(),{t,n,dt,nav}=useLocale()
  const [params]=useSearchParams(),qc=useQueryClient()
  const [sku,pick]=useState(params.get("sku")||""),[vendor,filter]=useState("")
  const [all,expand]=useState(false)
  const path=paths[mode],q=usePortfolio(path,{horizon:h})
  const notify=useMutation({mutationFn:()=>post("/"+path,{horizon:h,record_alerts:true}),
    onSuccess:()=>qc.invalidateQueries({predicate:q=>q.queryKey.includes("alerts")})})
  if(!q.data)return <Page title={nav[mode+2]}>{q.isPending?<QueryState q={q}/>:<><Problem error={q.error}/><Link className="btn" to="/data">{nav[1]}</Link></>}</Page>
  const {summary:m,views,paths:daily}=q.data
  const rows=bySku(q.data.rows,views[path]),item=rows.find(x=>x.sku===sku)
  const focus=rows.filter(r=>r.run&&(mode===0?r.risk!=="Normal":mode===1?r.excess:r.order_qty))
  const shown=(all?rows:focus).filter(r=>!vendor||r.supplier===vendor)
  const metrics:[string,string][][]=[
    [[t("À risque","At risk"),n(m.risk)],[t("Sous la réserve","Below safety stock"),n(m.below)],[t("Quantité manquante","Shortfall"),n(m.lost,1)]],
    [[nav[3],n(m.excess_count)],[t("Unités en trop","Extra units"),n(m.units)],[t("Valeur du surplus","Excess value"),n(m.capital,2,money)]],
    [[t("À commander","Orders"),n(m.orders)],[t("Commandes urgentes","Urgent orders"),n(m.urgent)],[t("Coût estimé","Estimated cost"),n(m.cost,2,money)]]]
  type Column=[string,string,((row:Row)=>React.ReactNode)?]
  const common:Column[]=[["name",t("Produit","Product")],["available",t("Disponible","Available")]]
  const extra:Column[][]=[
    [["empty",t("Rupture estimée","Expected stockout"),r=>dt(r.empty)],["lost",t("Manque","Shortfall"),r=>n(r.lost,1)],["risk",t("Urgence","Urgency"),r=><Badge value={r.risk}/>],["order_qty",t("À commander","Order"),r=>r.order_qty?n(r.order_qty):t("Vérifier","Review")]],
    [["excess",t("Surplus","Excess")],["capital",t("Valeur","Value")+" · "+money,r=>n(r.capital,2)],["surplus_risk",t("Niveau","Level"),r=><Badge value={r.surplus_risk}/>]],
    [["supplier",t("Fournisseur","Supplier")],["order_qty",t("Quantité","Quantity"),r=><b className={r.urgent?"orange":""}>{n(r.order_qty)}</b>],["order_date",t("Commande","Order date"),r=>dt(r.order_date)],["arrival",t("Réception","Arrival"),r=>dt(r.arrival)],["cost",t("Coût","Cost")+" · "+money,r=>n(r.cost,2)]]]
  const tips=[t("Anticipez les ruptures avant la prochaine livraison.","Act before stock runs out."),t("Le surplus immobilise de l’argent. Vérifiez les achats à reporter.","Excess stock ties up cash. Check which purchases can wait."),t("Traitez les commandes urgentes en premier. Aucune commande n’est envoyée.","Deal with urgent orders first. No orders are sent.")]
  return <Page title={nav[mode+2]} sub={tips[mode]} tools={<Refresh refresh={q.refetch}/>}>
    <Stats items={metrics[mode]}/>
    <div className="row wrap">
      <div className="grouped wrap"><button className="btn" aria-pressed={all} onClick={()=>expand(!all)}>{all?t("Voir les priorités","Show priorities"):t("Tous les produits","All products")}</button>
        <select aria-label={t("Fournisseur","Supplier")} value={vendor} onChange={e=>filter(e.target.value)}><option value="">{t("Tous les fournisseurs","All suppliers")}</option>
          {[...new Set(rows.map(r=>r.supplier).filter(Boolean))].map(s=><option key={s}>{s}</option>)}</select></div>
      {mode===2?<Link className="btn primary" to="/optimization">{t("Adapter au budget","Fit to budget")}</Link>:
        <button className="btn" disabled={notify.isPending} onClick={()=>notify.mutate()}>{t("Enregistrer les alertes","Save alerts")}</button>}
    </div>
    {notify.isSuccess&&<p role="status">{t("Nouvelles alertes","New alerts")} · {n(notify.data.alerts_recorded)}</p>}
    <Problem error={notify.error}/>
    {!m.evaluated&&<Link className="btn" to="/data">{t("Compléter les données et analyser le magasin","Complete your data and analyse your store")}</Link>}
    <Grid title={nav[mode+2]} file={path} rows={shown} open={r=>pick(r.sku)} cols={[...common,...extra[mode]]}/>
    {item&&<Drawer title={item.name} close={()=>pick("")}>
      <small>{item.sku} · {dt(item.origin,true)}</small>
      <Advice r={item}/>
      <Facts items={[[t("Fournisseur","Supplier"),item.supplier],[t("Stock","Stock"),n(item.available)],[t("Réserve","Safety stock"),n(item.safety)],[t("Quantité à commander","Order quantity"),n(item.order_qty)],[t("Livraison","Delivery"),dt(item.arrival,true)],[t("Coût","Cost"),n(item.cost,2,money)]]}/>
      {!!daily[item.sku].length&&<Panel title={t("Stock prévu sans achat","Stock without new orders")}><Projection r={item} days={daily[item.sku]}/></Panel>}
      <Link className="btn" to={"/forecasts?sku="+encodeURIComponent(item.sku)}>{nav[5]}</Link>
    </Drawer>}
  </Page>
}
