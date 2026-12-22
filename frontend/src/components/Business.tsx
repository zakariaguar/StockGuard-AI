import { lazy, Suspense, useState, useMemo, type ReactNode } from "react"
import { useQuery } from "@tanstack/react-query"
import { Download, Search, ArrowUpDown, ChevronLeft, ChevronRight, RefreshCw } from "lucide-react"
import { useStore } from "@/layouts/Root"
import { useLocale } from "@/lib/locale"
import { request } from "@/services/api"
import { Failure, Loading, Period } from "./Controls"
import type { EChartsCoreOption } from "echarts/core"
import { useTheme } from "@/lib/theme"

export type Row=Record<string,any>
type Column=[string,string,((row:Row)=>ReactNode)?]
const Chart=lazy(()=>import("./Chart"))
export function post<T=Row>(url:string,body:unknown,signal?:AbortSignal){
  return request<T>(url,{method:"POST",signal,headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})
}
type Collection={rows:Row[];summary?:Row}
export function useCollection<T=Collection>(path:string,enabled=true,select?:(data:Collection)=>T){
  return useQuery({queryKey:["collection",path],enabled,select,queryFn:async({signal})=>{
    const rows:Row[]=[]
    let summary:Row|undefined
    for(;;){
      const part=await request<Collection & {has_more:boolean}>("/"+path+"?details=true&limit=5000&offset="+rows.length,{signal})
      summary??=part.summary
      rows.push(...part.rows)
      if(!part.has_more||!part.rows.length)return {rows,summary}
    }
  }})
}
export function useList(path:string,enabled=true){
  return useCollection(path,enabled,data=>data.rows)
}
export function Page({title,sub,tools,children,period=true}:{title:string;sub?:string;tools?:ReactNode;children:ReactNode;period?:boolean}){
  const {h,setH,shop}=useStore()
  const {demo,warning}=useLocale()
  return <div className="page business"><div className="row wrap title"><div><h1>{title}</h1>{sub&&<p>{sub}</p>}</div>
    <div className="grouped wrap">{tools}{period&&<Period value={h} change={setH}/>}</div></div>
    {children}
    {shop.demo&&<small className="provenance">{demo} · {warning}</small>}</div>
}
export function Panel({title,tools,children,cls=""}:{title?:string;tools?:ReactNode;children:ReactNode;cls?:string}){
  return <section className={"panel stack "+cls}>{(title||tools)&&<div className="row wrap"><h2>{title}</h2>{tools}</div>}{children}</section>
}
export function Stats({items}:{items:[string,ReactNode][]}){
  return <div className="stats">{items.map(([key,value])=><div key={key}><small>{key}</small><strong>{value}</strong></div>)}</div>
}
export function Facts({items}:{items:[string,ReactNode][]}){
  return <dl className="facts">{items.map(([k,v])=><div className="row" key={k}><dt>{k}</dt><dd>{v??"—"}</dd></div>)}</dl>
}
export function QueryState({q}:{q:{isPending:boolean;isError:boolean;refetch:()=>unknown}}){
  return q.isPending?<Loading/>:q.isError?<Failure retry={()=>q.refetch()}/>:null
}
export function Problem({error}:{error:Error|null}){
  const {t}=useLocale()
  if(!error)return null
  const msg:Record<string,string>={
    missing_dependencies:t("Références manquantes. Relancez la validation pour vérifier les fichiers requis.","Missing references. Validate again to check required files."),
    data_conflict:t("Conflit de données. Vérifiez les identifiants et les quantités du fichier.","Data conflict. Check file identifiers and quantities."),
    demo_preview_only:t("La démo est protégée. Ouvrez Mon magasin.","The demo is protected. Open My store."),
    workspace_unavailable:t("Magasin indisponible. Vérifiez la configuration de test.","Store unavailable. Check the test configuration."),
    invalid_file:t("Fichier illisible. Vérifiez le format CSV ou XLSX.","Unreadable file. Check CSV or XLSX format."),
    upload_too_large:t("Le fichier dépasse 20 Mo.","File exceeds 20 MB."),
    preview_mismatch_or_invalid:t("Fichier modifié. Recommencez la validation.","File changed. Validate again."),
    validation:t("Paramètres invalides. Vérifiez les limites et les pondérations.","Invalid settings. Check ranges and weights."),
    database_error:t("Base de données indisponible.","Database unavailable."),
    invalid_inputs_or_missing_data:t("Vérifiez les paramètres et les données du magasin (références, dates, stocks et prévisions F2H).","Check settings and store data (references, dates, counts and F2H forecasts).")
  }
  return <div role="alert" className="notice">{msg[error.message]||t("Opération impossible. Vérifiez les données et la connexion, puis réessayez.","Operation failed. Check the data and connection and retry.")}</div>
}
export function Tabs({options,active,change}:{options:string[];active:number;change:(i:number)=>void}){
  return <div className="grouped wrap">{options.map((x,i)=><button type="button" className="tab" aria-pressed={i===active} key={i} onClick={()=>change(i)}>{x}</button>)}</div>
}
export function Field({label,children}:{label:string;children:ReactNode}){
  return <label className="field">{label}{children}</label>
}
export function Numeric({label,value,change,min=0,max,step=1}:{label:string;value:number;change:(n:number)=>void;min?:number;max?:number;step?:number}){
  return <Field label={label}><input className="btn" type="number" min={min} max={max} step={step} required value={Number.isFinite(value)?value:""} onChange={e=>change(e.target.valueAsNumber)}/></Field>
}
export function validWeights(values:number[]){
  return values.reduce((total,value)=>total+value,0)===100
}
export function Weights({values,change,cls="triple"}:{values:number[];change:(v:number[])=>void;cls?:string}){
  const {t}=useLocale()
  const labels=[t("Marge","Margin"),"Service",t("Priorité","Priority")]
  return <div className={cls}>{values.map((w,i)=>
    <Numeric key={i} label={labels[i]+" %"} value={w} max={100}
      change={v=>change(values.map((x,k)=>i===k?v:x))}/>)}</div>
}
export function Product({rows,value,change}:{rows:Row[];value:string;change:(sku:string)=>void}){
  const {t}=useLocale()
  return <Field label={t("Produit","Product")}><select className="product" value={value} onChange={e=>change(e.target.value)}>
    {rows.map(p=><option value={p.sku} key={p.sku}>{p.sku} · {p.name}</option>)}</select></Field>
}
export function download(name:string,data:unknown){
  const csv=Array.isArray(data)
  const field=(v:unknown)=>{
    const s=v==null?"":typeof v==="object"?JSON.stringify(v):String(v)
    const guard=typeof v==="string"&&/^\s*[=+@-]/.test(s)?"'":""
    return '"'+guard+s.replaceAll('"','""')+'"'
  }
  const keys=csv?[...new Set(data.flatMap(r=>Object.keys(r)))]:[]
  const content=csv?"\uFEFF"+[keys.map(field).join(";"),...data.map(r=>keys.map(k=>field(r[k])).join(";"))].join("\r\n"):JSON.stringify(data,null,2)
  const a=document.createElement("a")
  a.href=URL.createObjectURL(new Blob([content],{type:csv?"text/csv;charset=utf-8":"application/json"}))
  a.download=name+(csv?".csv":".json");a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
export function Export({data,name}:{data:unknown;name:string}){
  return <button type="button" className="btn export" disabled={Array.isArray(data)&&!data.length} onClick={()=>download(name,data)}><Download size={14}/>{Array.isArray(data)?"CSV":"JSON"}</button>
}
export function Grid({rows,cols,title,open,tools,file,initial=""}:{rows:Row[];cols:Column[];title:string;open?:(r:Row)=>void;tools?:ReactNode;file?:string;initial?:string}){
  const {t,n,en}=useLocale()
  const [search,set]=useState(initial),[page,go]=useState(0),[sort,by]=useState(""),[dir,order]=useState(1)
  const data=useMemo(()=>{
    const s=search.trim().toLowerCase()
    const list=s?rows.filter(r=>Object.values(r).some(v=>typeof v!=="object"&&String(v).toLowerCase().includes(s))):rows
    if(!sort)return list
    const collator=new Intl.Collator(en?"en":"fr",{numeric:true})
    return list.slice().sort((a,b)=>{
      const x=a[sort],y=b[sort]
      if(x==null||y==null)return Number(x==null)-Number(y==null)
      return dir*(Number.isFinite(+x)&&Number.isFinite(+y)?Number(x)-Number(y):collator.compare(x,y))
    })
  },[rows,search,sort,dir,en])
  const last=Math.max(0,Math.ceil(data.length/10)-1),current=Math.min(page,last)
  return <section className="panel tablepanel ledger"><div className="row wrap"><h2>{title} <small>/ {n(data.length)}</small></h2>
    <div className="grouped wrap">{tools}<label className="filter"><Search size={14}/><input type="search" aria-label={t("Rechercher","Search")} placeholder={t("Rechercher","Search")} value={search} onChange={e=>{go(0);set(e.target.value)}}/></label>
    {file&&<Export name={file} data={data}/>}</div></div>
    <div className="scroll"><table><thead><tr>{cols.map(([k,l])=><th key={k} aria-sort={sort!==k?"none":dir===1?"ascending":"descending"}><button onClick={()=>{order(sort===k?-dir:1);by(k);go(0)}}>{l}<ArrowUpDown size={11}/></button></th>)}</tr></thead>
      <tbody>{data.slice(current*10,current*10+10).map((r,i)=><tr key={i} className={open?"actionable":""} onClick={()=>open?.(r)}>{cols.map(([k,,render],j)=>{
        const value=render?render(r):r[k]??"—"
        return <td key={k}>{open&&!j?<button className="mono blue">{value}</button>:value}</td>
      })}</tr>)}</tbody></table></div>
    {!data.length&&<p className="empty">{t("Aucun résultat","No results")}</p>}
    <footer><small>{t("10 lignes par page","10 rows per page")}</small><div className="grouped"><button className="icon" aria-label={t("Précédent","Previous")} disabled={!current} onClick={()=>go(current-1)}><ChevronLeft size={16}/></button>
      {current+1} / {last+1}<button className="icon" aria-label={t("Suivant","Next")} disabled={current>=last} onClick={()=>go(current+1)}><ChevronRight size={16}/></button></div></footer>
  </section>
}
export function Plot({label,options}:{label:string;options:EChartsCoreOption}){
  return <Suspense fallback={<Loading/>}><Chart label={label} options={options}/></Suspense>
}
export function Bars({title,rows,labels,unit=""}:{title:string;rows:Row[];labels:[string,string][];unit?:string}){
  const {colors:c}=useTheme()
  const {n}=useLocale()
  const palette=[c.blue,c.orange,c.green,c.amber]
  return <Plot label={title} options={{grid:{left:86,right:24,bottom:8,top:28},xAxis:{type:"value",position:"top",splitNumber:4,axisLabel:{hideOverlap:true}},
    yAxis:{type:"category",inverse:true,data:rows.map(r=>r.label),axisLabel:{width:76,overflow:"truncate"}},
    tooltip:{trigger:"axis",confine:true,renderMode:"richText",valueFormatter:(v:number)=>n(v,2,unit)},
    series:labels.map(([k,name],i)=>({name,type:"bar",barMaxWidth:16,itemStyle:{color:palette[i],borderRadius:3},data:rows.map(r=>r[k]??null)}))}}/>
}
export function Refresh({refresh}:{refresh:()=>void}){
  const {t}=useLocale()
  return <button type="button" className="icon" aria-label={t("Actualiser","Refresh")} onClick={refresh}><RefreshCw size={15}/></button>
}
