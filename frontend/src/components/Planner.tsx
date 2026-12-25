import {useState,type ReactNode} from "react"
import {useQuery,useMutation,useQueryClient} from "@tanstack/react-query"
import {History} from "lucide-react"
import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {request} from "@/services/api"
import {QueryState,Field,Problem,post,type Row} from "./Business"

export function DecisionForm({path,label,extra,children,render,disabled=false}:{
  path:string;label:string;extra?:Row;children?:ReactNode;render:(result:Row)=>ReactNode;disabled?:boolean
}){
  const {t}=useLocale(),{h,money}=useStore(),qc=useQueryClient()
  const [budget,amount]=useState(""),[goal,choose]=useState("D")
  const goals=[t("Augmenter mes bénéfices estimés","Increase estimated profit"),t("Éviter les ruptures","Avoid stockouts"),t("Prioriser les produits essentiels","Prioritise essential products"),t("Trouver le meilleur équilibre","Find the best balance")]
  const body={budget,horizon:h,strategy:goal,...extra}
  const q=useMutation({mutationFn:(values:Row)=>post("/"+path,values),onSuccess:()=>qc.invalidateQueries({queryKey:["history",path]})})
  const current=q.data&&JSON.stringify(q.variables)===JSON.stringify(body)
  return <>
    <form className="panel stack" onSubmit={e=>{e.preventDefault();if(!q.isPending&&!disabled)q.mutate(body)}}>
      <fieldset disabled={q.isPending} className="stack">
        <div className="commerce-fields">
          <Field label={t("Budget disponible","Available budget")+" · "+money}><input className="btn" required type="number" name="budget" inputMode="decimal" value={budget} min={0} max={999999999} step=".01" onChange={e=>amount(e.target.value)}/></Field>
          {path==="optimization"&&<Field label={t("Mon objectif","My goal")}><select value={goal} onChange={e=>choose(e.target.value)}>{goals.map((v,i)=><option key={i} value={"ABCD"[i]}>{v}</option>)}</select></Field>}
          {children}
        </div>
        <button type="submit" className="btn primary" disabled={disabled||q.isPending}>{q.isPending?t("Préparation en cours…","Working…"):label}</button>
      </fieldset>
      {q.isPending&&<progress aria-label={label}/>}
      <Problem error={q.error}/>
      {q.data&&!current&&<p>{t("Relancez pour actualiser les résultats.","Run again to update your results.")}</p>}
    </form>
    {current&&render(q.data!)}
  </>
}

export function Archive({path,render}:{path:"optimization"|"simulation";render:(r:Row)=>ReactNode}){
  const {t}=useLocale()
  const [show,set]=useState(false),[id,pick]=useState("")
  const q=useQuery({queryKey:["history",path],enabled:show,queryFn:()=>request<Row[]>("/"+path)})
  const archive=useQuery({queryKey:["archive",path,id],enabled:!!id,queryFn:()=>request<Row>("/"+path+"/"+encodeURIComponent(id))})
  return <section className="panel stack archive">
    <button className="link" aria-expanded={show} onClick={()=>{set(!show);pick("")}}><History size={16}/>{t("Mes sauvegardes","Saved plans")}</button>
    {show&&<><QueryState q={q}/>{q.data&&(!q.data.length?<small>{t("Aucune archive dans ce magasin","No archives for this store")}</small>:
      <select aria-label={t("Archive","Archive")} value={id} onChange={e=>pick(e.target.value)}><option value="">{t("Sélectionner une archive","Choose a saved run")}</option>
        {q.data.map(r=><option key={r.run_id??r.id} value={r.run_id??r.id}>{r.scenario_name??t("Liste d’achats","Shopping list")} · {String(r.created_at||r.max||"").replace("T"," ")}</option>)}</select>)}
      {id&&<QueryState q={archive}/>}
      {id&&archive.data&&<><div className="row"><small>{t("Archive · lecture seule","Archive · read only")}</small></div>{render(archive.data)}</>}
    </>}
  </section>
}
