import {useState} from "react"
import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {Archive,DecisionForm} from "@/components/Planner"
import {type Row,Grid,Panel,Field,Numeric,Bars} from "@/components/Business"
import {Period} from "@/components/Controls"
import {factors,type Factor} from "@/lib/domain"

function Scenarios({result}:{result:Row}){
  const {n,t,dt}=useLocale(),{money}=useStore()
  const labels=[t("Situation normale","Normal"),t("Sans adaptation","Unchanged orders"),t("Achats adaptés","Adjusted orders")]
  const rows=["A","B","C"].map((k,i)=>({label:labels[i],...result[k].metrics}))
  const adapted=result.C.rows.filter((x:Row)=>x.qty)
  const fields:[string,string,number,string][]=[
    ["budget","Budget",2,money],["spent",t("Dépenses","Spend"),2,money],
    ["remaining",t("Solde","Balance"),2,money],["empty",t("Produits en rupture","Products out of stock"),0,""],
    ["margin",t("Marge brute estimée","Estimated gross profit"),2,money],["qty",t("Unités à acheter","Units to buy"),0,""]]
  return <div className="stack results">
    <Panel title={t("Conséquences pour votre magasin","Impact on your store")}>
      {!result.B.feasible&&<p className="notice">{t("Le panier initial ne respecte plus toutes vos contraintes.","Your original order no longer meets all constraints.")}</p>}
      <div className="scroll"><table className="comparison"><thead><tr><th>{t("Indicateur","Measure")}</th>{labels.map(s=><th key={s}>{s}</th>)}</tr></thead>
        <tbody>{fields.map(([k,label,d,unit])=><tr key={k}><td>{label}</td>{rows.map(r=><td key={r.label}>{n(r[k],d,unit)}</td>)}</tr>)}</tbody>
      </table></div>
      <Bars title={t("Dépenses","Spend")} rows={rows} unit={money} labels={[["budget","Budget"],["spent",t("Dépenses","Spend")]]}/>
    </Panel>
    {result.C.feasible&&<Grid title={labels[2]} rows={adapted} file="simulation" cols={[["sku",t("Référence produit","Product reference")],["qty",t("Quantité","Quantity")],["order",t("Commander le","Order date"),r=>dt(r.order)],["spent",t("Coût","Cost")+" · "+money,r=>n(r.spent,2)]]}/>}
  </div>
}

export default function Studio(){
  const {t,nav,shocks}=useLocale(),{shop,h,setH}=useStore()
  const [key,choose]=useState("E1"),[scenario,edit]=useState(shop.presets.E1)
  const [name,save]=useState("")
  const choices=t("Hausse des ventes|Baisse des ventes|Retard de livraison|Baisse du budget|Hausse des prix fournisseurs|Plusieurs problèmes","Higher sales|Lower sales|Late deliveries|Budget cut|Higher supplier prices|Several problems").split("|")
  const limits:Record<Factor,[number,number]>={demand:[-100,500],delay:[0,365],budget:[-100,500],cost:[-99,500]}
  return <div className="page business">
    <div className="row title wrap"><div><h1>{nav[7]}</h1><p>{t("Essayez un changement sans toucher à votre stock réel.","Explore changes without affecting your stock.")}</p></div><Period value={h} change={setH}/></div>
    <DecisionForm path="simulation" extra={{scenario,save_as:name.trim()||null}} label={t("Simuler la situation","Simulate scenario")} render={r=><Scenarios result={r}/>}>
      <Field label={t("Situation","Scenario")}><select name="scenario" value={key} onChange={e=>{choose(e.target.value);edit(shop.presets[e.target.value])}}>
        {choices.map((label,i)=><option key={i} value={"E"+(i+1)}>{label}</option>)}</select></Field>
      {factors.map((k,i)=>shop.presets[key][k]!==0&&<Numeric key={k} label={shocks[i]+(k==="delay"?t(" (jours)"," (days)"):" (%)")} value={scenario[k]} min={limits[k][0]} max={limits[k][1]} change={v=>edit({...scenario,[k]:v})}/>)}
      <Field label={t("Enregistrer sous (facultatif)","Save as (optional)")}><input className="btn" value={name} maxLength={150} onChange={e=>save(e.target.value)}/></Field>
    </DecisionForm>
    <Archive path="simulation" render={r=><Scenarios result={r}/>}/>
  </div>
}
