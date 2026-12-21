import {useState} from "react"
import {Link} from "react-router-dom"
import {useMutation,useQueryClient} from "@tanstack/react-query"
import {BellPlus,CheckCheck} from "lucide-react"
import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {risks} from "@/lib/domain"
import {Drawer} from "@/components/Controls"
import {Page,Grid,Facts,Stats,Problem,QueryState,Refresh,Tabs,useList,post,type Row} from "@/components/Business"

function snapshot(a:Row){
  try{return JSON.parse(a.explanation) as Row}catch{return {}}
}

export default function Alerts(){
  const {nav,t,n,dt,levels,reason}=useLocale(),{shop,h,money}=useStore()
  const q=useList("alerts"),products=useList("products"),qc=useQueryClient()
  const [level,filter]=useState(""),[kind,choose]=useState(""),[day,date]=useState("")
  const [tab,switchTab]=useState(0),[id,select]=useState<number>()
  const types:Record<string,string>={stockout:nav[2],overstock:nav[3],replenishment:nav[4],data_gap:t("Données incomplètes","Data gap")}
  const links:Record<string,string>={stockout:"stockouts",overstock:"overstock",replenishment:"replenishment",data_gap:"forecasts"}
  const index=new Map(products.data?.map(p=>[p.id,p]))
  const list=(q.data||[]).map((a):Row=>{
    const details=snapshot(a),p=index.get(a.product_id)
    return {...a,details,sku:p?.sku||details?.sku||"#"+a.product_id,name:p?.name||details?.name}
  })
  const open=list.filter(a=>!a.is_resolved)
  const rows=(tab?list.filter(a=>a.is_resolved):open).filter(a=>(!kind||kind===a.alert_type)&&(!level||level===a.severity)&&(!day||a.created_at.startsWith(day)))
  const selected=list.find(a=>a.id===id)
  const update=()=>qc.invalidateQueries({predicate:q=>q.queryKey.includes("alerts")})
  const generate=useMutation({mutationFn:()=>post("/stockouts",{...shop.defaults,horizon:h,record_alerts:true}),onSuccess:()=>{switchTab(0);return update()}})
  const resolve=useMutation({mutationFn:(id:number)=>post("/alerts/"+id+"/resolve",{}),onSuccess:()=>{select(undefined);return update()}})
  const resolved=t("Résolues","Resolved"),created=t("Création","Created")
  const severity=(a:Row)=><span className={"tag "+(({Critique:"red",Élevé:"orange",Faible:"yellow"} as Record<string,string>)[a.severity]||"dim")}>{levels[risks.indexOf(a.severity)]||a.severity}</span>
  const stamp=(s:string)=>s?dt(s.slice(0,10),true)+" · "+s.slice(11,16):"—"
  return <Page title={nav[10]} sub={t("Journal du magasin · estimations à la date de calcul","Store log · estimates at calculation time")} tools={<Refresh refresh={()=>{update()}}/>}>
    <div className="row wrap">
      <Tabs active={tab} options={[t("Ouvertes","Open"),resolved]} change={switchTab}/>
      <button className="btn primary generate" disabled={generate.isPending} onClick={()=>{
        if(confirm(t("Enregistrer les nouvelles alertes de tous les produits pour cet horizon ?","Record new alerts for all products at this horizon?")))generate.mutate()
      }}><BellPlus size={15}/>{t("Analyser et enregistrer","Analyse and record")}</button>
    </div>
    <Problem error={generate.error}/>
    {generate.isSuccess&&<small role="status">{t("Nouvelles alertes","New alerts")} · {n(generate.data.alerts_recorded)}</small>}
    {resolve.isSuccess&&<small className="green" role="status">{t("Alerte résolue","Alert resolved")}</small>}
    <QueryState q={q}/><QueryState q={products}/>
    {q.data&&<>
      <Stats items={[[t("Ouvertes","Open"),n(open.length)],...[0,1,2].map((v):[string,React.ReactNode]=>[levels[v],<span className={["red","orange","yellow"][v]}>{n(open.filter(a=>a.severity===risks[v]).length)}</span>]),[resolved,n(list.length-open.length)]]}/>
      <div className="grouped wrap">
        <select aria-label={t("Niveau","Severity")} value={level} onChange={e=>filter(e.target.value)}><option value="">{t("Tous les niveaux","All levels")}</option>{risks.map((r,i)=><option key={r} value={r}>{levels[i]}</option>)}</select>
        <select aria-label="Type" value={kind} onChange={e=>choose(e.target.value)}><option value="">{t("Tous les types","All types")}</option>{Object.entries(types).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
        <input className="btn" aria-label={created} type="date" value={day} onChange={e=>date(e.target.value)}/>
      </div>
      <Grid key={[tab,kind,level,day].join()} title={tab?resolved:t("À traiter","To review")} rows={rows} open={r=>{resolve.reset();select(r.id)}} cols={[
        ["sku","SKU"],["name",t("Produit","Product")],["alert_type","Type",r=>types[r.alert_type]],["severity",t("Niveau","Severity"),severity],
        ["created_at",created,r=>stamp(r.created_at)],[tab?"resolved_at":"estimated_stockout_date",tab?t("Résolution","Resolved"):t("Rupture estimée","Projected outage"),r=>tab?stamp(r.resolved_at):dt(r.estimated_stockout_date,true)]
      ]}/>
    </>}
    {selected&&<Drawer title={selected.sku+" · "+types[selected.alert_type]} close={()=>select(undefined)}>
      <div className="row">{selected.name}{severity(selected)}</div>
      <Facts items={[[created,stamp(selected.created_at)],[t("Résolution","Resolved"),stamp(selected.resolved_at)],
        [t("Rupture estimée","Projected outage"),dt(selected.estimated_stockout_date,true)],[t("Manque","Shortage"),n(selected.shortage_qty,1,"u.")],
        [t("Excédent","Excess"),n(selected.excess_qty)],[t("Capital immobilisé","Tied-up capital"),n(selected.immobilized_capital,2,money)]]}/>
      {selected.details?.reason&&<p>{reason(selected.details.reason)}</p>}
      <Link className="btn" to={"/"+links[selected.alert_type]+"?sku="+encodeURIComponent(selected.sku)}>{t("Voir le calcul actuel","View current analysis")}</Link>
      <Problem error={resolve.error}/>
      {!selected.is_resolved&&<button className="btn primary resolve" disabled={resolve.isPending} onClick={()=>{
        if(confirm(t("Confirmer la résolution de cette alerte ?","Confirm resolution of this alert?")))resolve.mutate(selected.id)
      }}><CheckCheck size={16}/>{t("Marquer comme résolue","Mark as resolved")}</button>}
    </Drawer>}
  </Page>
}
