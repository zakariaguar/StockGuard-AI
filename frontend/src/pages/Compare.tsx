import {useState} from "react"
import {useMutation} from "@tanstack/react-query"
import {useLocale} from "@/lib/locale"
import {useStore} from "@/layouts/Root"
import {type Row,Page,Panel,Grid,Problem,Field,Numeric,Export,post,Bars,Tabs} from "@/components/Business"
import {usePlan,Planner,useStatus} from "@/components/Planner"
import {Loading} from "@/components/Controls"

const policies=["P1","P2","P3","H"]
function Comparison({r}:{r:Row}){
  const {t,n,dt}=useLocale(),{money}=useStore(),status=useStatus()
  const [metric,set]=useState(0),[idx,window]=useState(0)
  const dates=Object.keys(r.results),date=dates[idx]||dates[0]
  const totals:Row[]=r.totals.filter((x:Row)=>x.origin===date)
  if(!r.gaps?.[date])return <p role="alert">{t("Redémarrez FastAPI pour charger les écarts.","Restart FastAPI to load comparison data.")}</p>
  const gaps=r.gaps[date]
  const labels=t("Service|Marge estimée|Dépenses|Ruptures|Surstock|Unités commandées|Servi|Non servi|Capital","Fill rate|Estimated margin|Spend|Stockouts|Excess SKUs|Ordered units|Served|Unmet|Capital").split("|")
  const keys=["service","margin","spent","empty","surplus","qty","sales","lost","capital"]
  const key=keys[metric],unit=metric===0?"%":[1,2,8].includes(metric)?money:""
  const baseline=r.results[date][r.reference]
  return <div className="stack compare">
    <Panel title={t("Même budget et même demande","Common budget and demand")} tools={<Export data={r} name="F9"/>}>
      <div className="row wrap"><b>{n(totals[0].budget,2,money)} · {n(totals[0].demand,1,"u.")}</b>
        <select aria-label={t("Fenêtre","Window")} value={idx} onChange={e=>window(+e.target.value)}>{dates.map((d,i)=><option key={d} value={i}>{dt(d,true)}</option>)}</select></div>
      <p>{baseline.historical?t("Rejeu historique sur ventes observées. Conditions logistiques simulées.","Historical replay on observed sales. Simulated logistics."):t("Projection sur une demande de référence commune. Aucun gain commercial observé.","Projection using a shared demand reference. No observed business gains.")}</p>
      <Field label={t("Indicateur","Metric")}><select value={metric} onChange={e=>set(+e.target.value)}>{labels.map((l,i)=><option key={l} value={i}>{l}</option>)}</select></Field>
      <Bars title={labels[metric]} rows={totals.map(x=>({...x,label:x.policy}))} unit={unit} labels={[[key,labels[metric]]]}/>
      <div className="scroll"><table><thead><tr><th>{t("Politique","Policy")}</th><th>{labels[metric]}</th><th>Δ / {r.reference}</th><th>Δ %</th><th>{t("Statut","Status")}</th></tr></thead>
        <tbody>{totals.map(x=><tr key={x.policy}><td><b>{x.policy}</b></td><td>{n(x[key],2,unit)}</td><td>{n(gaps[x.policy][key].delta,2,metric===0?"pt":unit,true)}</td>
          <td>{n(gaps[x.policy][key].relative,2,"%",true)}</td><td>{status(x.status)}</td></tr>)}</tbody></table></div>
      <small>{t("Écart relatif indisponible si la référence est nulle. Référence","Relative change unavailable with a zero base. Reference")} · {r.reference}</small>
    </Panel>
    <Grid rows={totals} title={t("Résultats par politique","Results by policy")} file="F9-totals"
      cols={[["policy",t("Politique","Policy")],...keys.map((k,i):[string,string,(r:Row)=>string]=>[k,labels[i],x=>n(x[k],2)])]}/>
    <Grid rows={r.rows.filter((x:Row)=>x.origin===date)} title={t("Rejeu par produit","Product replay")} file="F9-detail"
      cols={[["sku","SKU"],["policy",t("Politique","Policy")],["qty",labels[5]],["lost",labels[7],x=>n(x.lost,1)],["service",labels[0],x=>n(x.service,2,"%")],["spent",labels[2],x=>n(x.spent,2)],["margin",labels[1],x=>n(x.margin,2)]]}/>
  </div>
}
export default function Compare(){
  const {t}=useLocale(),config=usePlan()
  const [mode,switchMode]=useState(0),[count,setCount]=useState(1),[end,until]=useState(""),[shock,setShock]=useState(0)
  const [active,choose]=useState(policies)
  const names=t("Manuelle · seuil fixe 28 j|Classique · moyenne 7 j + F5|Optimisée · F2 + F5 + HiGHS|Heuristique · F2 + F5","Manual · fixed 28-day rule|Classic · 7-day average + F5|Optimised · F2 + F5 + HiGHS|Heuristic · F2 + F5").split("|")
  const args={...config.args,policies:active,backtest:!!mode,...(mode?{count,end:end||null}:{shock})}
  const q=useMutation({mutationFn:(data:Row)=>post("/comparison",data)})
  return <Page title={t("Comparaison des stratégies","Strategy comparison")} sub={t("F9 · Évaluation à conditions communes","F9 · Like-for-like evaluation")}>
    <Tabs options={["Projection",t("Rejeu historique","Historical replay")]} active={mode} change={switchMode}/>
    <div className="workbench"><Planner config={config} pending={q.isPending} disabled={active.length<2} label={t("Comparer","Compare")} run={()=>q.mutate(args)}>
      {mode?<><Numeric label={t("Fenêtres","Windows")} min={1} max={3} value={count} change={setCount}/>
        <Field label={t("Fin facultative","Optional end date")}><input type="date" className="btn" value={end} onChange={e=>until(e.target.value)}/></Field>
        <small>{t("Réentraînement chronologique · peut prendre plusieurs minutes.","Chronological refitting · may take several minutes.")}</small></>:
        <Field label={t("Choc commun","Common shock")}><select value={shock} onChange={e=>setShock(+e.target.value)}><option value={0}>0 %</option><option value={30}>+30 %</option></select></Field>}
      {policies.map((p,i)=><label className="grouped" key={p}><input type="checkbox" checked={active.includes(p)} onChange={e=>choose(e.target.checked?[...active,p]:active.filter(x=>x!==p))}/>{p} · {names[i]}</label>)}
      <small>{t("Au moins deux politiques. Base de comparaison","Select at least two. Reference")} · {active[0]||"—"}</small>
    </Planner>
    {q.isPending?<Loading/>:q.error?<Problem error={q.error}/>:q.data&&JSON.stringify(q.variables)===JSON.stringify(args)?<Comparison key={q.submittedAt} r={q.data}/>:<Panel title={t("Règles de décision","Decision rules")}>
      {names.map((l,i)=><div key={l} className="stack"><h3 className="blue">{policies[i]} · {l}</h3><p>{[
        t("Moyenne des 28 derniers jours actifs ajustée aux fermetures. Achat de sept jours au seuil, allocation gloutonne.","Last 28 active days adjusted for closures. Seven days of supply at the threshold, greedy allocation."),
        t("Moyenne mobile récursive, recommandation F5 puis allocation gloutonne.","Recursive moving average, F5 recommendation and greedy allocation."),
        t("Prévision F2 et besoin F5, puis optimisation sous contraintes.","F2 forecast and F5 need followed by constrained optimisation."),
        t("Mêmes entrées que P3, avec allocation gloutonne.","Same inputs as P3 with greedy allocation.")][i]}</p><hr/></div>)}</Panel>}
    </div></Page>
}
