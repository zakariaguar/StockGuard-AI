import {bySku} from "@/lib/domain"
import {useState} from "react"
import {Link} from "react-router-dom"
import {useMutation,useQueryClient} from "@tanstack/react-query"
import {useLocale} from "@/lib/locale"
import {useStore} from "@/layouts/Root"
import {type Row,Panel,Page,Grid,Stats,Problem,Numeric,Export,Bars,post,Facts} from "@/components/Business"
import {usePlan,Planner,Archive,useStatus} from "@/components/Planner"
import {Drawer,Loading} from "@/components/Controls"

function Allocation({r,plan}:{r:Row;plan?:Row}){
  const {t,n,dt,nav,day}=useLocale(),{money}=useStore(),status=useStatus()
  const [item,open]=useState<Row>()
  const rows:Row[]=bySku(r.rows,r.ranking)
  const spend=t("Allocation","Allocation"),before=t("Sans achat","No order"),after=t("Avec achat","With order")
  const labels=[["sales",t("Demande servie","Demand served")],["lost",t("Non satisfaite","Unmet")]]
  return <div className="stack allocation">
    <Panel cls="funding" title={t("Plan d’achat","Purchase plan")+" · "+dt(r.origin,true)+" · "+r.horizon+" "+day} tools={<span className={"tag "+(r.status==="Optimal"?"green":"yellow")}>HiGHS · {status(r.status)} · {n(r.seconds,2)} s</span>}>
      <div className="row wrap"><div><small>{t("Budget utilisé","Budget used")}</small><div className="hero-number">{n(r.spent,2)} <small>/ {n(r.initial,2,money)}</small></div></div>
        <div><small>{t("Disponible","Remaining")}</small><h2 className="green">{n(r.remaining,2,money)}</h2></div><Export name="F6" data={r}/></div>
      <progress max={100} value={r.use??0} aria-label={t("Budget utilisé","Budget used")}/>
      <div className="row wrap"><b>{n(r.use,2,"%")}</b><span>{n(r.selected)} SKU · {n(r.units,0,"u.")}</span><span>{t("Besoin non financé","Unfunded need")} · {n(r.missing,0,"u.")}</span></div>
    </Panel>
    <div className="pair">
      <Panel title={spend+" · "+money}>{r.selected?<Bars title={spend} rows={rows.filter(x=>x.qty).slice(0,6).map(x=>({...x,label:x.sku}))} labels={[["cost",spend]]} unit={money}/>:<p>{t("Aucun achat retenu","No purchase selected")}</p>}</Panel>
      <Panel title={t("Effet sur la demande","Demand impact")}><div className="grouped small"><i className="swatch"/>{before}<i className="swatch projection"/>{after}</div>
        <Bars title={t("Unités","Units")} unit="u." rows={labels.map(([k,label])=>({label,b:r.before[k],a:r.after[k]}))} labels={[["b",before],["a",after]]}/></Panel>
    </div>
    <Stats items={[[t("Marge estimée","Estimated margin"),n(r.after.margin,2,money)],...labels.map(([k,l]):[string,string]=>[l,n(r.after[k],1,"u.")]) ]}/>
    <Grid file="plan-F6" title={t("Affectations et exclusions","Funding and exclusions")} rows={rows} open={open}
      cols={[["sku","SKU"],["need",t("Besoin","Need")],["qty",t("Retenu","Selected")],["missing",t("Reste","Gap")],["cost",money,x=>n(x.cost,2)],["margin",t("Marge","Margin"),x=>n(x.margin,2)],["order",t("Commande","Order"),x=>dt(x.order)],["reason",t("Décision","Decision"),x=>status(x.reason)]]}/>
    {!!Object.keys(r.excluded).length&&<Panel title={t("Hors calcul","Outside model")}><Facts items={Object.keys(r.excluded).map(k=>[k,status(r.excluded[k])])}/></Panel>}
    {item&&<Drawer title={item.sku} close={()=>open(undefined)}><p className="notice">{status(item.reason)}</p>
      <Facts items={[[t("Besoin","Need"),n(item.need)],[t("Retenu","Selected"),n(item.qty)],["Lot",n(item.pack)],[t("Plafond admissible","Eligible cap"),n(item.upper)],
        [t("Capacité","Capacity"),n(item.capacity)],[t("Minimum fournisseur","Supplier minimum"),n(item.threshold,2,money)],["WAPE",n(item.wape,2,"%")]]}/>
      {plan&&<Link className="btn primary" to={"/explainability?sku="+encodeURIComponent(item.sku)} state={{plan}}>{nav[8]}</Link>}</Drawer>}
  </div>
}

export default function Budget(){
  const {t}=useLocale(),config=usePlan(),qc=useQueryClient()
  const [persist,save]=useState(false),[timeout,limit]=useState(30)
  const q=useMutation({mutationFn:(body:Row)=>post("/optimization",body),onSuccess:r=>{if(r.run_id)qc.invalidateQueries({queryKey:["history","optimization"]})}})
  const args={...config.args,timeout,persist}
  const current=q.data&&JSON.stringify(q.variables)===JSON.stringify(args)
  return <Page title={t("Optimisation budgétaire","Budget optimisation")} sub={t("Allocation sous contraintes · PuLP et HiGHS","Constrained allocation · PuLP and HiGHS")}>
    <div className="workbench">
      <Planner config={config} label={t("Optimiser le budget","Optimise budget")} pending={q.isPending} run={()=>q.mutate(args)}>
        <Numeric label={t("Limite du solveur (s)","Solver time limit (s)")} min={1} max={120} value={timeout} change={limit}/>
        <label className="grouped"><input type="checkbox" checked={persist} onChange={e=>save(e.target.checked)}/>{t("Archiver ce calcul","Archive this run")}</label>
      </Planner>
      <div className="stack"><Problem error={q.error}/>{q.isPending?<Loading/>:current?<Allocation r={q.data!} plan={config.plan}/>:<Panel title={t("Quel panier financer ?","Which orders to fund?")}>
        <p>{t("Les besoins F5 passent par les contraintes de lot, capacité, minimum fournisseur et budget. Le solveur compare les ventes récupérables. Relancez après toute modification.","F5 needs are subject to pack size, capacity, supplier minimum and budget. The solver compares recoverable sales. Run after changing inputs.")}</p>
        {["A · "+t("Marge supplémentaire","Incremental margin"),"B · "+t("Demande récupérable","Recoverable demand"),"C · "+t("Priorités du catalogue","Catalogue priorities"),"D · "+t("Compromis pondéré","Weighted balance")].map((x,i)=><div className={"row chip "+(config.plan.strategy==="ABCD"[i]?"chosen":"")} key={i}>{x}</div>)}
      </Panel>}</div>
    </div>
    <Archive path="optimization" render={r=><Allocation r={r}/>}/>
  </Page>
}
