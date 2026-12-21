import {useState} from "react"
import {Link,useSearchParams} from "react-router-dom"
import {useQuery,useMutation,useQueryClient} from "@tanstack/react-query"
import {useLocale} from "@/lib/locale"
import {useTheme} from "@/lib/theme"
import {risks} from "@/lib/domain"
import {useStore} from "@/layouts/Root"
import {Drawer} from "@/components/Controls"
import {type Row,Page,Panel,Grid,Stats,Plot,Field,Facts,Numeric,Bars,Problem,QueryState,post,Refresh} from "@/components/Business"

type StockData={summary:Row;rows:Row[];paths:Record<string,Row[]>;alerts_recorded:number}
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
function Detail({r,days,close,purchase}:{purchase:boolean;r:Row;days:Row[];close:()=>void}){
  const {t,n,dt,day,reason,nav}=useLocale(),{money}=useStore()
  return <Drawer title={r.name} close={close}>
    <div className="row"><code>{r.sku}</code><Badge value={r.risk}/></div>
    <p>{t("Projection sans nouvel achat","Projection without new orders")} · {dt(r.origin,true)}</p>
    {!!days.length&&<Projection r={r} days={days}/>}
    <Facts items={[[t("Disponible","Available"),n(r.available)],[t("Stock de sécurité","Safety stock"),n(r.safety)],
      [t("Fournisseur","Supplier"),r.supplier],[t("Délai","Lead time"),n(r.lead,0,day)],
      [t("Rupture estimée","Projected stockout"),dt(r.empty,true)],[t("Sous le seuil","Below safety"),dt(r.low,true)],
      [t("Non servi","Unmet"),n(r.lost,1)],[t("Coût","Cost"),n(r.cost,2,money)],
      [t("Qté recommandée","Recommended units"),n(r.order_qty)],[t("Minimum / plafond","Minimum / cap"),n(r.minimum)+" / "+n(r.maximum)],
      [t("Commande","Order"),dt(r.order_date,true)],[t("Réception","Receipt"),dt(r.arrival,true)],["WAPE",n(r.wape==null?null:r.wape*100,2,"%")]]}/>
    <p className="notice">{reason(r.reason)}</p>
    <div className="grouped wrap"><Link className="btn" to={"/forecasts?sku="+encodeURIComponent(r.sku)}>{nav[5]}</Link>
      {purchase?<Link className="btn" to="/optimization">{nav[6]}</Link>:<Link className="btn" to={"/replenishment?sku="+encodeURIComponent(r.sku)}>{nav[4]}</Link>}</div>
    {!!days.length&&<Grid title={t("Détail quotidien","Daily projection")} rows={days} cols={[["date","Date",d=>dt(d.date)],["demand",t("Demande","Demand"),d=>n(d.demand,1)],["incoming",t("Entrées","In")],["remaining",t("Solde","Left"),d=>n(d.remaining,1)],["lost",t("Perdu","Lost"),d=>n(d.lost,1)]]}/>}
  </Drawer>
}
export default function Stock({mode}:{mode:number}){
  const {h,shop,money}=useStore(),{n,t,dt,nav,day,levels}=useLocale()
  const [params]=useSearchParams(),qc=useQueryClient()
  const [draft,setDraft]=useState(shop.defaults),[rules,setRules]=useState(shop.defaults)
  const [supplier,vendor]=useState(""),[level,pick]=useState(""),[date,when]=useState("")
  const [selected,select]=useState(params.get("sku")||"")
  const path=paths[mode],body={...rules,horizon:h}
  const q=useQuery({queryKey:["stock",path,body],queryFn:({signal})=>post<StockData>("/"+path,body,signal)})
  const record=useMutation({mutationFn:()=>post<StockData>("/"+path,{...body,record_alerts:true}),
    onSuccess:()=>qc.invalidateQueries({predicate:q=>q.queryKey.includes("alerts")})})
  const m:Row=q.data?.summary||{},all=q.data?.rows||[],pathsBySku=q.data?.paths||{}
  const chosen=all.find(r=>r.sku===selected)
  const rows=all.filter(r=>(!supplier||supplier===r.supplier)&&(!date||date===r.order_date)&&(!level||
    (mode===2?level==="urgent"?r.urgent:!!r.order_qty:r[mode?"surplus_risk":"risk"]===level)))
    .sort((a,b)=>mode===0?risks.indexOf(a.risk)-risks.indexOf(b.risk)||Number(b.lost)-Number(a.lost):
      mode===1?Number(b.capital)-Number(a.capital):String(a.order_date||"z").localeCompare(b.order_date||"z"))
  const valid=rows.filter(r=>r.run)
  const orders=rows.filter(r=>r.order_qty)
  const days=pathsBySku[valid[0]?.sku]||[]
  const capital=t("Capital immobilisé","Tied-up capital"),order=t("Commande","Order"),arrival=t("Réception","Receipt")
  const metrics:[string,string][][]=[
    [[t("À risque","At risk"),n(m.risk)],[t("Sous le seuil actuel","Below safety now"),n(m.below)],[t("Demande non satisfaite","Unmet demand"),n(m.lost,1,"u.")],[t("Évalués","Assessed"),n(m.evaluated)+" / "+all.length]],
    [[nav[3],n(m.excess_count)],[t("Excédent","Excess"),n(m.units,0,"u.")],[capital,n(m.capital,2,money)],[t("Valeur du stock","Inventory value"),n(m.total,2,money)]],
    [[t("À commander","Orders proposed"),n(m.orders)],[t("Unités","Units"),n(m.quantity)],[t("Coût estimé","Estimated cost"),n(m.cost,2,money)],[t("À la date de référence","Due at reference date"),n(m.urgent)]]]
  type Col=[string,string,((r:Row)=>React.ReactNode)?]
  const common:Col[]=[["sku","SKU"],["name",t("Produit","Product")],["available",t("Dispo.","Stock"),r=>n(r.available)]]
  const extra:Col[][]=[
    [["demand",t("Demande","Demand"),r=>n(r.demand,1)],["empty",t("Rupture estimée","Projected outage"),r=>dt(r.empty)],["lost",t("Manque","Unmet"),r=>n(r.lost,1)],["lead",t("Délai","Lead"),r=>n(r.lead,0,day)],["risk",t("Risque","Risk"),r=><Badge value={r.risk}/>]],
    [["daily_mean",t("Moy./j","Daily avg"),r=>n(r.daily_mean,1)],["coverage",t("Couv.","Cover"),r=>r.zero_demand?t("Demande nulle","No demand"):n(r.coverage,1,day)],["target",t("Cible","Target")],["excess",t("Excédent","Excess")],["capital",money,r=>n(r.capital,2)],["surplus_risk",t("Niveau","Level"),r=><Badge value={r.surplus_risk}/>]],
    [["supplier",t("Fournisseur","Supplier")],["order_qty",t("Quantité","Quantity"),r=><b className={r.urgent?"orange":""}>{n(r.order_qty)}</b>],["order_date",order,r=>dt(r.order_date)],["arrival",arrival,r=>dt(r.arrival)],["lead",t("Délai","Lead")],["safety",t("Sécurité","Safety")],["cost",money,r=>n(r.cost,2)]]]
  const config=mode===0?["critical","warning"]:mode===1?["cover","high","severe"]:["review"]
  const names:Row={critical:t("Critique (j)","Critical (d)"),warning:t("Vigilance (j)","Warning (d)"),cover:t("Couverture · 0 = magasin","Cover · 0 = store"),high:t("Ratio élevé","High ratio"),severe:t("Ratio critique","Critical ratio"),review:t("Revue (j)","Review (d)")}
  return <Page title={nav[mode+2]} sub={t("Projection au","Projection as of")+" "+dt(all[0]?.origin,true)+" · "+t("Sans nouvel achat","Without new orders")} tools={<Refresh refresh={()=>q.refetch()}/>}>
    <div className="row wrap"><div className="grouped wrap">
      <select aria-label={t("Fournisseur","Supplier")} value={supplier} onChange={e=>vendor(e.target.value)}><option value="">{t("Tous les fournisseurs","All suppliers")}</option>
        {[...new Set(all.map(r=>r.supplier).filter(Boolean))].map(s=><option key={s}>{s}</option>)}</select>
      <select aria-label={t("Priorité","Priority")} value={level} onChange={e=>pick(e.target.value)}><option value="">{t("Tous les produits","All products")}</option>
        {mode===2?<><option value="urgent">{t("Urgent · aujourd’hui à la date d’analyse","Urgent · due at reference date")}</option><option value="buy">{t("À commander","To order")}</option></>:risks.map((r,i)=><option value={r} key={r}>{levels[i]}</option>)}</select>
      {mode===2&&<input className="btn" aria-label={order} type="date" value={date} onChange={e=>when(e.target.value)}/>}
    </div><button className="btn" disabled={!all.length||record.isPending} onClick={()=>{if(confirm(t("Enregistrer les alertes du magasin entier pour cet horizon ?","Record alerts for the entire store for this horizon?")))record.mutate()}}>
      {t("Enregistrer les alertes","Record alerts")}</button></div>
    <details className="panel"><summary>{t("Seuils de cette vue","View thresholds")}</summary><form className="grouped wrap" onSubmit={e=>{e.preventDefault();setRules(draft)}}>
      {config.map(k=><Numeric key={k} label={names[k]} value={draft[k as keyof typeof draft] as number} min={["high","severe","review"].includes(k)?1:0} step={["high","severe"].includes(k)?0.01:1} change={v=>setDraft({...draft,[k]:v})}/>)}<button className="btn">{t("Appliquer","Apply")}</button></form></details>
    <Problem error={record.error}/>{record.data&&<p role="status">{t("Alertes créées","Alerts created")} · {record.data.alerts_recorded}</p>}
    <QueryState q={q}/>
    {q.data&&!q.data.summary&&<p role="alert">{t("Redémarrez FastAPI pour charger les nouveaux indicateurs.","Restart FastAPI to load the new metrics.")}</p>}
    {q.data?.summary&&<><Stats items={metrics[mode]}/>
      {m.evaluated<all.length&&<div className="notice">{t("Données incomplètes. Les totaux projetés excluent les produits non évalués.","Partial data. Projected totals exclude unassessed products.")}</div>}
      {mode===0&&days.length>0&&<Panel title={t("Matrice des risques · solde en fin de journée","Risk matrix · closing stock")} tools={<small>{t("× épuisé · − sous le seuil · + couvert","× depleted · − below safety · + covered")}</small>}>
        <div className="scroll strip"><div style={{minWidth:Math.max(480,days.length*26)}}><div className="matrix"><code>SKU</code><span>{days.map(d=><small key={d.date}>{d.date.slice(-2)}</small>)}</span><small>{t("Manque","Unmet")}</small></div>
        {valid.map(r=><button key={r.sku} className="matrix" onClick={()=>select(r.sku)}><code>{r.sku}</code><span>{pathsBySku[r.sku].map(d=><i key={d.date} title={r.name+" · "+dt(d.date)+" · "+n(d.remaining,1)} className={+d.remaining===0?"red":+d.remaining<r.safety?"yellow":"green"}>{+d.remaining===0?"×":+d.remaining<r.safety?"−":"+"}</i>)}</span><b>{n(r.lost)}</b></button>)}</div></div></Panel>}
      {mode===1&&!!valid.length&&<div className="pair"><Panel title={capital+" · "+money}><Bars title={capital} rows={valid.slice(0,7).map(r=>({...r,label:r.sku}))} labels={[["capital",capital]]} unit={money}/></Panel>
        <Panel title={t("Principaux excédents","Largest excess positions")}>{valid.filter(r=>r.excess).slice(0,5).map(r=><button className="decision" key={r.sku} onClick={()=>select(r.sku)}><code className="blue">{r.sku}</code><span className="decisionText"><strong>{r.name}</strong></span><b>{n(r.excess,0,"u.")}</b></button>)}{!valid.some(r=>r.excess)&&<p>{t("Aucun excédent","No excess")}</p>}</Panel></div>}
      {mode===2&&<Panel title={t("Calendrier des achats","Purchasing calendar")} tools={<Link className="btn" to="/optimization">{t("Optimiser le budget","Optimise budget")}</Link>}>
        <div className="scroll strip">{orders.map(r=><button key={r.sku} className="timeline" onClick={()=>select(r.sku)}>
          <code>{r.sku}</code><small>{dt(r.order_date)}</small><span className="track">{[r.origin,...days.map(d=>d.date)].map(v=><i title={dt(v,true)} key={v} className={v===r.arrival?"green":v===r.order_date?"orange":v>r.order_date&&v<r.arrival?"blue":""}/>)}</span><small>{dt(r.arrival)}</small><b>{n(r.order_qty,0,"u.")}</b></button>)}
          {!orders.length&&<p>{t("Aucune proposition disponible","No suggestions available")}</p>}</div>
      </Panel>}
      <Grid title={t("Détail des références","Product breakdown")} rows={rows} file={path} cols={[...common,...extra[mode]]} open={r=>select(r.sku)}/>
      <small>{t("Les totaux couvrent le magasin entier. Les filtres s’appliquent aux graphiques et au tableau. La recherche et l’export portent sur le tableau.","Totals cover the store. Filters affect charts and rows. Search and export apply to the table.")}</small>
      {chosen&&<Detail purchase={mode===2} r={chosen} days={pathsBySku[chosen.sku]||[]} close={()=>select("")}/>}</>}
  </Page>
}
