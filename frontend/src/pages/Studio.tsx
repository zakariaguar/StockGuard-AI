import { lazy, Suspense, useEffect, useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, CircleAlert, Play, RotateCcw, Settings2, Gauge, ChartNoAxesCombined } from "lucide-react"
import { Link } from "react-router-dom"
import { useStore } from "@/layouts/Root"
import { useTheme } from "@/lib/theme"
import { useLocale } from "@/lib/locale"
import { request } from "@/services/api"
import { cases, factors, type Factor, type Shock, type Simulation } from "@/lib/domain"
import { Strategies } from "@/components/Insights"
import { Period } from "@/components/Controls"
import { Export, useList, Field, QueryState } from "@/components/Business"
import { Archive } from "@/components/Planner"
import { Button } from "@/components/ui/button"

const Chart=lazy(()=>import("@/components/Chart"))
const bounds={demand:[-100,500],delay:[0,365],budget:[-100,500],cost:[-99,500]}

function Comparison({result:r,body}:{result:Simulation;body:string}){
  const {n,dt,t,plans,en,shocks,day}=useLocale()
  const {money}=useStore()
  const {colors}=useTheme()
  const [compare,setCompare]=useState(false)
  const [show,setShow]=useState(false)
  const rows=[
    ["service",t("Taux de service","Fill rate"),"%"],
    ["sales",t("Demande satisfaite","Demand served"),"u."],
    ["lost",t("Non satisfaite","Unmet demand"),"u."],
    ["empty",t("Réf. en rupture","Stockout SKUs"),""],
    ["qty",t("À commander","Order quantity"),"u."],
    ["budget","Budget",money],["spent",t("Dépenses","Spend"),money],
    ["remaining",t("Solde","Balance"),money],["margin",t("Marge estimée","Estimated margin"),money]
  ]
  const options=useMemo(()=>["spent","service"].map(key=>({
    grid:{top:6,left:20,right:66,bottom:4},
    xAxis:{type:"value",show:false,max:key==="service"?100:undefined},
    yAxis:{type:"category",inverse:true,data:cases.slice(),axisLabel:{fontWeight:600,color:colors.label}},
    tooltip:{trigger:"axis",confine:true,renderMode:"richText",valueFormatter:(v:number)=>n(v,2,key==="service"?"%":money)},
    series:[...(key==="spent"?[{type:"bar",name:"Budget",barWidth:20,barGap:"-100%",data:cases.map(c=>r[c].metrics.budget),
      itemStyle:{color:colors.budget,borderRadius:3}}]:[]),
      {type:"bar",name:key==="spent"?t("Dépenses","Spend"):t("Service","Fill rate"),
      data:cases.map((c,i)=>({value:r[c].metrics[key],itemStyle:{color:[colors.blue,colors.amber,colors.orange][i]}})),
      showBackground:key==="service",backgroundStyle:{color:colors.track},barWidth:12,
      label:{show:true,position:"right",color:colors.text,fontSize:11,formatter:({value}:{value:number})=>n(value,2,key==="service"?"%":"")}}]
  })),[r,en,money,colors])
  const delta=(k:string)=>r.gaps["C-B"][k].delta
  const over=r.B.metrics.remaining
  useEffect(()=>{
    if(matchMedia("(max-width:980px)").matches) document.querySelector(".results")?.scrollIntoView()
  },[r])
  const violations=r.B.violations.map(v=>v.startsWith("Dépassement de")?
    t("Dépassement du budget de ","Budget overrun of ")+n(over==null?null:-over,2,money):!en?v:v.includes("plafond contractuel")?v.split(" : ")[0]+" · Lot or contract limit":
    v.includes("capacité dépassée")?v.split(" : ")[0]+" · Storage capacity exceeded":
    v.startsWith("Fournisseur")?v.replace("Fournisseur","Supplier").replace(" le "," on ").replace(" sous "," below "):
    "Budget overrun "+n(over==null?null:-over,2,money))
  return <div className="stack results">
    {!r.B.feasible&&<div className="notice" role="status"><CircleAlert size={17}/><span><b>{t("Plan B irréalisable","Plan B infeasible")}</b> · {violations.join(" · ")}</span></div>}
    <section className="panel tablepanel">
      <div className="row wrap"><h2>{t("Impact du scénario","Scenario impact")}</h2>
        <small>{dt(r.origin,true)} · {r.horizon} {day} · {n(r.seconds,2)} s</small></div>
      <div className="scroll"><table className="comparison"><thead><tr><th>{t("Indicateur","Metric")}</th>
        {cases.map((k,i)=><th key={k}><span className={"letter "+"abc"[i]}>{k}</span> {plans[i]}</th>)}
        <th>{t("Choc","Shock")} B−A</th><th>{t("Adaptation","Adjustment")} C−B</th>
      </tr></thead><tbody>
        {rows.map(([k,label,u])=>{
          const precision=["qty","empty"].includes(k)?0:2
          return <tr key={k}><td>{label} <small>{u}</small></td>
            {cases.map(c=><td key={c} className={k==="remaining"&&Number(r[c].metrics[k])<0?"red":""}>{n(r[c].metrics[k],precision)}</td>)}
            {["B-A","C-B"].map(g=><td key={g} className="dim">{n(r.gaps[g][k].delta,precision,k==="service"?"pt":"",true)}</td>)}
          </tr>
        })}
      </tbody></table></div>
    </section>
    <div className="pair">{options.map((option,i)=><section className="panel" key={i}>
      <h2>{i?t("Demande satisfaite","Demand served"):t("Dépenses et budget","Spend and budget")}</h2>
      <small>{i?t("Service sur 100 %","Fill rate out of 100%"):t("Fond gris = budget disponible","Grey track = available budget")}</small>
      <Suspense fallback={<div className="chart skeleton"/>}><Chart options={option} label={i?t("Service","Fill rate"):"Budget"}/></Suspense>
    </section>)}</div>
    <section className="panel stack">
      <h2>{t("Conséquences de l’adaptation","Impact of adapting the order")}</h2>
      <p>{t("Avec C, le solde du budget atteint","With C, the budget balance is")} <b>{n(r.C.metrics.remaining,2,money)}</b>.
        {" "}{t("Écarts face à B","Changes from B")} · {t("service","fill rate")} <b>{n(delta("service"),2,"pt",true)}</b> ·
        {" "}{t("volume commandé","order volume")} <b>{n(delta("qty"),0,"u.",true)}</b> · {t("marge","margin")} <b>{n(delta("margin"),2,money,true)}</b>.</p>
      {[r.A.status,r.C.status].includes("Réalisable")&&<div className="notice">{t("Optimalité non démontrée pour au moins un plan","Optimality not established for all plans")}</div>}
      {!!Object.keys(r.excluded).length&&<p>{t("Références exclues","Excluded products")} · {Object.keys(r.excluded).join(", ")}</p>}
      <div className="grouped wrap">
        <Export name="F7" data={r}/><Export name="F7-ABC" data={cases.flatMap(k=>r[k].rows.map(x=>({...x,situation:k,applicable:r[k].feasible})))}/>
        {r.id&&<small>{t("Archive","Archive")} #{r.id}</small>}
      </div>
      {body&&<button className="link strategies" onClick={()=>setCompare(true)}>{t("Comparer les stratégies de référence","Compare baseline strategies")}</button>}
      {compare&&<Strategies body={body} close={()=>setCompare(false)}/>}
      <button className="link" aria-expanded={show} onClick={()=>setShow(!show)}>{show?t("Masquer le détail","Hide details"):t("Comparer les commandes par produit","Compare orders by product")}</button>
      {show&&<div className="scroll"><table><thead><tr><th>SKU</th>{cases.map(k=><th key={k}>{k} · u.</th>)}<th>{t("Non servi","Unmet")} C</th></tr></thead>
        <tbody>{r.C.rows.map(row=><tr key={row.sku}><td>{row.sku}</td>{cases.map(k=><td key={k}>{n(r[k].rows.find(x=>x.sku===row.sku)?.qty)}</td>)}<td>{n(row.lost,1)}</td></tr>)}</tbody>
      </table></div>}
    </section>
    {Object.entries(r.sensitivity).map(([key,points])=><section key={key} className="panel tablepanel">
      <div className="row"><h2>{t("Sensibilité","Sensitivity")} · {shocks[factors.indexOf(key as Factor)]}</h2></div>
      <div className="scroll"><table><thead><tr>{[t("Variation","Change"),"Budget",t("Service","Fill rate"),t("Non servi","Unmet"),t("Ruptures","Stockouts"),t("Marge","Margin")].map(k=><th key={k}>{k}</th>)}</tr></thead>
        <tbody>{points.map(p=><tr key={p.level}>{["level","budget","service","lost","empty","margin"].map(m=><td key={m}>
          {n(p[m],m==="level"||m==="empty"?0:2,m==="level"?(key==="delay"?day:"%"):m==="service"?"%":"")}</td>)}</tr>)}</tbody>
      </table></div>
    </section>)}
  </div>
}

export default function Studio(){
  const {shop,h,setH,money}=useStore()
  const {t,nav,presetNames,shocks,plans,day,demo,warning}=useLocale()
  const qc=useQueryClient()
  const [saveAs,name]=useState("")
  const [preset,pick]=useState(6)
  const [shock,setShock]=useState<Shock>(shop.presets.E6)
  const [amount,budget]=useState("3500")
  const [strategy,choose]=useState("D")
  const [weights,adjust]=useState(shop.defaults.weights)
  const [sensitivity,setSensitivity]=useState<Factor[]>([])
  const [scope,setScope]=useState("all"),[expanded,expand]=useState(false)
  const items=useList(scope==="supplier"?"suppliers":"products",expanded&&scope!=="all")
  const days=Array.from({length:h},(_,i)=>i+1)
  function patch(values:Partial<Shock>){edit(true);setShock({...shock,...values})}
  const [custom,edit]=useState(false)
  const payload=JSON.stringify({horizon:h,budget:amount,strategy,weights:strategy==="D"?weights:shop.defaults.weights,scenario:shock,factors:sensitivity,save_as:saveAs.trim()||null})
  const q=useMutation({networkMode:"always",mutationFn:(body:string)=>request<Simulation>("/simulation",{
    method:"POST",headers:{"Content-Type":"application/json"},body
  }),onSuccess:()=>qc.invalidateQueries({queryKey:["history","simulation"]})})
  const sum=weights.reduce((a,b)=>a+b,0)
  const invalid=strategy==="D"&&sum!==100
  const dirty=q.variables!==payload
  function selectPreset(i:number){
    pick(i);setScope("all");edit(false);setShock(shop.presets["E"+i])
  }
  function reset(){
    q.reset();name("");setScope("all");pick(0);edit(false);setShock(shop.presets.E0);budget("3500");choose("D")
    adjust(shop.defaults.weights);setSensitivity([]);setH(shop.defaults.horizon)
  }
  return <div className="page">
    <div className="row title wrap"><div><h1>{t("Simulateur de scénarios","Scenario studio")}</h1>
      <p>{t("Projections uniquement · Aucun stock ni achat modifié","Projections only · No stock or purchase changes")}</p></div>
      <Link className="btn" to="/"><ArrowLeft size={15}/>{nav[0]}</Link></div>
    <label className="mobilePresets field">{t("Scénario","Scenario")}
      <select value={preset} disabled={q.isPending} onChange={e=>selectPreset(Number(e.target.value))}>
        {presetNames.map((name,i)=><option key={i} value={i}>{name}{i===preset&&custom?" *":""}</option>)}
      </select>
    </label>
    <div className="grouped wrap presets">{presetNames.map((name,i)=><button className="tab" key={i} disabled={q.isPending} aria-pressed={i===preset}
      onClick={()=>selectPreset(i)}>{name}{i===preset&&custom?" *":""}</button>)}</div>
    <div className="studio">
      <form className="panel" onSubmit={e=>{e.preventDefault();if(!invalid&&!q.isPending)q.mutate(payload)}} onInvalid={e=>{const panel=(e.target as HTMLElement).closest("details");if(panel)panel.open=true}}>
        <fieldset disabled={q.isPending} className="stack">
          <div className="row"><h2 className="icon-label"><Settings2 size={17}/>{t("Configuration","Configuration")}</h2>
            <button type="button" className="icon" title={t("Réinitialiser","Reset")} onClick={reset}><RotateCcw size={15}/></button></div>
          <div className="row"><small>Horizon</small><Period value={h} change={v=>{setH(v);if(shock.first>v||(shock.last??0)>v)patch({first:1,last:null})}}/></div>
          <label className="field">Budget ({money})<input className="btn" type="number" step=".01" min={0} max={999999999} required value={amount} onChange={e=>budget(e.target.value)}/></label>
          <label className="field">{t("Stratégie","Strategy")}<select value={strategy} onChange={e=>choose(e.target.value)}>
            {[t("Marge","Margin"),t("Pertes minimales","Minimum losses"),t("Priorité","Priority"),t("Objectifs équilibrés","Balanced objectives")].map((v,i)=><option value={"ABCD"[i]} key={i}>{"ABCD"[i]} · {v}</option>)}</select></label>
          {strategy==="D"&&<details><summary>{t("Pondérations","Weights")} <span className="mono">{weights.join(" / ")} ▾</span></summary>
            <div className="fields weights">{weights.map((w,i)=><label key={i}>{[t("Marge","Margin"),"Service",t("Priorité","Priority")][i]} %
              <input type="number" min={0} max={100} required value={w} onChange={e=>adjust(weights.map((v,k)=>k===i?Number(e.target.value):v))}/></label>)}</div></details>}
          {invalid&&<p role="alert" className="yellow">{t("Les poids doivent totaliser 100 %.","Weights must add up to 100%.")}</p>}
          <hr/><h3 className="icon-label"><Gauge size={16} className="orange"/>{t("Perturbations","Disruptions")}</h3>
          <div className="fields">{factors.map((k,i)=><label key={k}>{shocks[i]} ({k==="delay"?day:"%"})
            <input type="number" required min={bounds[k][0]} max={bounds[k][1]} value={Number.isNaN(shock[k])?"":shock[k]}
              onChange={e=>{edit(true);setShock({...shock,[k]:e.target.valueAsNumber})}}/></label>)}</div>
          <details className="scope" onToggle={e=>expand(e.currentTarget.open)}><summary>{t("Périmètre et délais","Scope and lead times")} ▾</summary>
            <div className="stack">
              <Field label={t("Perturbations hors budget","Non-budget shocks")}><select value={scope} onChange={e=>{
                setScope(e.target.value);patch({skus:[],category:null,supplier:null})
              }}>{[t("Tout le magasin","Whole store"),t("Produits","Products"),t("Catégorie","Category"),t("Fournisseur","Supplier")].map((label,i)=>
                <option key={i} value={["all","skus","category","supplier"][i]}>{label}</option>)}</select></Field>
              {scope!=="all"&&<><QueryState q={items}/>
                <Field label={t("Sélection","Selection")}><select multiple={scope==="skus"} required
                  value={scope==="skus"?shock.skus:scope==="category"?shock.category??"":shock.supplier??""}
                  onChange={e=>patch(scope==="skus"?{skus:Array.from(e.target.selectedOptions,x=>x.value)}:scope==="category"?{category:e.target.value}:{supplier:+e.target.value})}>
                  {scope!=="skus"&&<option value="" disabled>—</option>}
                  {scope==="category"?[...new Set(items.data?.map(p=>p.category).filter(Boolean))].map(c=><option key={c}>{c}</option>):
                    items.data?.map(p=><option key={p.id} value={scope==="skus"?p.sku:p.id}>{p.sku||p.code} · {p.name}</option>)}
                </select></Field></>}
              <div className="fields">
                <label>{t("Demande dès J","Demand from day")}<select value={shock.first} onChange={e=>patch({first:+e.target.value,last:null})}>
                  {days.map(d=><option key={d}>{d}</option>)}</select></label>
                <label>{t("Jusqu’à J","Through day")}<select value={shock.last??h} onChange={e=>patch({last:+e.target.value})}>
                  {days.slice(shock.first-1).map(d=><option key={d}>{d}</option>)}</select></label>
              </div>
              <Field label={t("Retarder","Apply delay to")}><select value={shock.existing?shock.future?"both":"existing":"future"}
                onChange={e=>patch({existing:e.target.value!=="future",future:e.target.value!=="existing"})}>
                <option value="both">{t("Réceptions et futurs achats","Receipts and future purchases")}</option>
                <option value="existing">{t("Réceptions prévues","Scheduled receipts")}</option>
                <option value="future">{t("Futurs achats","Future purchases")}</option>
              </select></Field>
            </div>
          </details>
          <details><summary>{t("Analyse de sensibilité","Sensitivity analysis")} <span>{sensitivity.length||""} ▾</span></summary>
            <p className="small">{t("Un seul facteur à la fois, les autres à zéro. Calcul plus long.","One factor at a time, all others set to zero. Takes longer.")}</p>
            {factors.map((k,i)=><label key={k} className="grouped"><input type="checkbox" checked={sensitivity.includes(k)} onChange={e=>setSensitivity(e.target.checked?[...sensitivity,k]:sensitivity.filter(x=>x!==k))}/>{shocks[i]}</label>)}</details>
          <label className="field">{t("Archiver sous (facultatif)","Archive as (optional)")}<input className="btn" maxLength={150} value={saveAs} onChange={e=>name(e.target.value)} placeholder={t("Vide = sans enregistrement","Blank = do not save")}/></label>
          <Button type="submit" disabled={invalid||q.isPending} className="btn primary"><Play size={15}/>{q.isPending?t("Calcul en cours…","Computing…"):t("Lancer la simulation","Run simulation")}</Button>
          {shop.demo&&<small>{demo} · {warning}</small>}
        </fieldset>
      </form>
      {q.isPending?<div className="skeleton" role="status">{t("Calcul des trois plans et des facteurs sélectionnés…","Computing all three plans and selected factors…")}</div>:
        q.isError&&!dirty?<div role="alert" className="notice">{t("Simulation impossible. Vérifier la connexion, les paramètres et les prévisions disponibles pour cet horizon.","Simulation failed. Check the connection, settings and forecasts for this horizon.")}</div>:
        q.data&&!dirty?<Comparison result={q.data} body={payload}/>:<section className="panel ready stack">
          <h2 className="icon-label"><ChartNoAxesCombined className="orange" size={20}/>{t("Comparer trois plans","Compare three plans")}</h2>
          {cases.map((k,i)=><div className="grouped" key={k}><span className={"letter "+"abc"[i]}>{k}</span><div><b>{plans[i]}</b>
            <p>{[t("Commande optimisée dans les conditions de référence.","Order optimised under baseline conditions."),t("Même commande, malgré les perturbations.","Original order under the disruption."),t("Nouvelle optimisation avec les contraintes modifiées.","New order optimised under the revised constraints.")][i]}</p></div></div>)}
          <p>{q.data?t("Paramètres modifiés. Relancer pour mettre à jour les résultats.","Settings changed. Run again to update results."):t("Choisir un scénario puis lancer la simulation.","Choose a scenario and run the simulation.")}</p>
        </section>}
    </div>
    <Archive path="simulation" render={r=><Comparison result={r as Simulation} body=""/>}/>
  </div>
}
