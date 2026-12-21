import {useState} from "react"
import {useSearchParams} from "react-router-dom"
import {useMutation} from "@tanstack/react-query"
import {useLocale} from "@/lib/locale"
import {useStore} from "@/layouts/Root"
import {type Row,Panel,Stats,Page,Facts,Product,Field,QueryState,useList,Problem,Bars,Export,post} from "@/components/Business"
import {usePlan,Planner,useStatus} from "@/components/Planner"
import {Loading} from "@/components/Controls"
import {Scores,useModel} from "./Forecasts"
import {Projection,Badge} from "./Stock"

const actions=["Budget +10 %","Priorité +1","Délai −1 jour","Inclusion forcée"]
function Evidence({r}:{r:Row}){
  const {n,t,dt,reason}=useLocale(),{money}=useStore(),status=useStatus(),model=useModel()
  const s=r.Stocks,f=r.Prévision,o=r.Commande,p=r.Optimisation,e=r.Expérience
  const gains=t("Unités supplémentaires","Extra units served")
  const importance=Object.entries(f?.importance||{}).map(([label,value])=>({label,value:Number(value)})).sort((a,b)=>b.value-a.value)
  return <div className="stack evidence">
    {r.error&&<div className="notice">{status(r.error)}</div>}
    {p&&<Panel title={s.name} tools={<Export data={r} name={"F8-"+r.sku}/>}>
      <div className="row wrap"><code>{r.sku} · {dt(r.origin,true)}</code><Badge value={s.risk}/><span className="chip">{status(p.status)}</span></div>
      <h2 className="orange">{status(p.simple.split(". ")[0])}</h2>
      <Stats items={[[t("Besoin F5","F5 need"),n(p.need)],[t("Admissible","Eligible"),n(p.eligible)],[t("Financé","Funded"),n(p.selected)],[t("Coût","Spend"),n(p.spend,2,money)]]}/>
      <p>{t("La sélection tient compte du budget et de tous les paniers de même fournisseur et date. Une exclusion peut avoir plusieurs causes.","Funding depends on the budget and all baskets sharing a supplier and date. Exclusion can have several causes.")}</p>
      <Facts items={[[gains,n(p.incremental_sales,2)],[t("Marge supplémentaire","Incremental margin"),n(p.margin,2,money)],
        [t("Panier / minimum","Basket / minimum"),n(p.basket,2)+" / "+n(p.minimum_spend,2,money)],[t("Capacité limitante","Capacity limiting"),p.capacity_limited?t("Oui","Yes"):t("Non","No")]]}/>
    </Panel>}
    {e&&<Panel title={t("Expérience · un seul changement","Experiment · one change")}>
      {e.after.metrics?<Stats items={[[t("Quantité avant → après","Units before → after"),n(e.before.selected)+" → "+n(e.after.selected)],["Service",n(e.before.metrics.service,2,"%")+" → "+n(e.after.metrics.service,2,"%")],[t("Marge du panier","Basket margin"),n(e.before.metrics.margin,2)+" → "+n(e.after.metrics.margin,2)]]}/>:<p>{status(e.after.status)}</p>}
    </Panel>}
    {s&&<div className="pair"><Panel title={t("Pourquoi ce risque ?","Why this risk?")}><Projection r={s} days={s.daily}/><p>{t("Rupture estimée","Projected stockout")} · {dt(s.empty,true)} · {n(s.lost,1)} {t("unités non servies","unmet units")}</p></Panel>
      <Panel title={t("Pourquoi cette quantité ?","Why this quantity?")}><p>{reason(s.reason)}</p>
        {o&&<Facts items={[[t("Point de commande","Reorder point"),n(o.point)],[t("Position","Position"),n(o.position)],[t("Sécurité","Safety stock"),n(o.safety)],[t("Minimum / plafond","Minimum / cap"),n(o.minimum)+" / "+n(o.maximum)],[t("Capacité","Capacity"),n(o.capacity)],[t("Livraison","Arrival"),dt(o.arrival,true)]]}/>}</Panel></div>}
    {f&&<Panel title={t("Fiabilité","Reliability")+" · "+model(f.model)}><p className="notice">WAPE · {n(s.wape==null?null:s.wape*100,2,"%")} · {t("Les ventes observées peuvent sous-estimer la demande.","Observed sales may underestimate demand.")}</p>
      {f.validation?<Scores scores={f.validation} periods={f.periods} model={f.model}/>:<small>{t("Reconstitution non vérifiable","Reconstruction cannot be verified")}</small>}
      {!!importance.length&&<><p>{t("Importance globale par réduction d’impureté · ni locale ni causale","Global impurity importance · neither local nor causal")}</p><Bars title="Random Forest" rows={importance.slice(0,7)} labels={[["value","Importance"]]}/></>}
    </Panel>}
  </div>
}
export default function Explain(){
  const {nav,t,en}=useLocale(),config=usePlan(),products=useList("products")
  const [params]=useSearchParams()
  const [choice,pick]=useState(params.get("sku")||""),[action,set]=useState("")
  const sku=choice||products.data?.[0]?.sku||""
  const args={...config.args,sku,action:action||null}
  const q=useMutation({mutationFn:(data:Row)=>post("/explainability",data)})
  const current=JSON.stringify(q.variables)===JSON.stringify(args)
  return <Page title={nav[8]} sub={t("Diagnostic par produit · paramètres standard F3 à F5","Product diagnostics · standard F3 to F5 settings")}>
    <div className="workbench"><Planner config={config} run={()=>q.mutate(args)} pending={q.isPending} disabled={!sku} label={t("Expliquer la décision","Explain decision")}>
      <QueryState q={products}/><Product rows={products.data||[]} value={sku} change={pick}/>
      <Field label={t("Expérience facultative","Optional experiment")}><select value={action} onChange={e=>set(e.target.value)}>
        <option value="">{t("Aucune","None")}</option>{actions.map((k,i)=><option value={k} key={i}>{en?["Budget +10%","Priority +1","Lead time −1 day","Force inclusion"][i]:k}</option>)}</select></Field>
    </Planner>
    {q.isPending?<Loading/>:q.error&&current?<Problem error={q.error}/>:q.data&&current?<Evidence r={q.data}/>:<Panel title={t("Reconstituer la décision","Reconstruct the decision")}>
      <p>{t("Le moteur vérifie la prévision courante puis recalcule les contraintes et le plan à partir des données actuelles. Le calcul peut prendre du temps.","The engine verifies the current forecast and recomputes constraints and the plan from current data. This may take time.")}</p>
      {[5,2,4,6].map((i,k)=><div className="row chip" key={i}><code>0{k+1}</code>{nav[i]}</div>)}</Panel>}</div>
  </Page>
}
