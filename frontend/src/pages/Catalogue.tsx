import {useState} from "react"
import {Link} from "react-router-dom"
import {useQuery,useMutation,useQueryClient} from "@tanstack/react-query"
import {ArrowRight,Download,UploadCloud} from "lucide-react"
import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {useSearchParams} from "react-router-dom"
import {request} from "@/services/api"
import {Drawer,Loading} from "@/components/Controls"
import {type Row,Page,Panel,Grid,Stats,Field,Facts,Tabs,Problem,QueryState,useList,post,Refresh} from "@/components/Business"

const paths=["products","sales","inventory","suppliers","purchase-orders","imports"]
function useFields(){
  const {t,n,dt}=useLocale(),{money}=useStore()
  const names=t("Produits|Ventes|Inventaire|Fournisseurs|Commandes|Historique","Products|Sales|Inventory|Suppliers|Purchase orders|History").split("|")
  const keys="sku name category supplier unit_price purchase_cost available lead_time_days safety_stock min_order_qty max_order_qty priority_level sale_date quantity_sold revenue avg_unit_price is_censored_stockout quantity_on_hand quantity_reserved storage_capacity last_counted_at code contact_email min_order_amount order_reference quantity_ordered unit_cost total_cost status order_date expected_delivery_date source filename import_type rows_total rows_valid rows_rejected created_at product updated_at overstock_threshold_days is_active file_format supplier_code is_demo_generated".split(" ")
  const labels=t("Référence produit|Désignation|Catégorie|Fournisseur|Prix|Coût|Disponible|Délai (j)|Sécurité|Minimum|Maximum|Priorité|Vente|Quantité|CA|Prix moyen|Vente limitée par le stock|En stock|Réservé|Capacité|Comptage|Code|E-mail|Panier minimum|Commande|Quantité|Coût unitaire|Total|Statut|Commandé le|Réception|Source|Fichier|Nature|Lignes|Valides|Rejetées|Création|Produit|Mise à jour|Couverture cible|Actif|Format|Fournisseur|Simulé",
    "Product reference|Name|Category|Supplier|Price|Cost|Available|Lead (d)|Safety|Minimum|Maximum|Priority|Sale date|Units|Revenue|Average price|Stock-limited sale|On hand|Reserved|Capacity|Counted|Code|Email|Basket minimum|Order|Quantity|Unit cost|Total|Status|Order date|Arrival|Source|File|Type|Rows|Valid|Rejected|Created|Product|Updated|Target cover|Active|Format|Supplier|Simulated").split("|")
  const label=(k:string)=>(labels[keys.indexOf(k)]||t("Valeur","Value"))+(/(cost|price|amount|revenue)$/.test(k)?" · "+money:"")
  const status:Row={recommended:t("Recommandée","Recommended"),pending:t("En attente","Pending"),in_transit:t("En transit","In transit"),received:t("Reçue","Received"),cancelled:t("Annulée","Cancelled"),success:t("Réussi","Success"),completed:t("Terminé","Completed"),partial:t("Partiel","Partial"),failed:t("Échec","Failed")}
  function value(k:string,v:any){
    if(v==null)return "—"
    if(k==="import_type")return names[paths.indexOf(String(v).replace("_","-"))]||String(v)
    if(k==="status")return status[v]||String(v)
    if(typeof v==="boolean")return v?t("Oui","Yes"):t("Non","No")
    if(/(_date|_at)$/.test(k))return dt(String(v).slice(0,10),true)
    if(/(cost|price|amount|revenue)$/.test(k))return n(v,2)
    return typeof v==="number"?n(v):String(v)
  }
  const cols=(fields:string[])=>fields.map(k=>[k,label(k),(r:Row)=>value(k,r[k])] as [string,string,(r:Row)=>string])
  return {names,label,value,cols}
}

const steps=[3,0,1,2,4]
type Progress={last_import?:string;sales_end?:string;counts:Record<string,number>;ready:number}

function Importer({progress,browse}:{progress:Progress;browse:(index:number)=>void}){
  const {t,n,dt,en}=useLocale(),{shop,money}=useStore()
  const {names,cols,label}=useFields()
  const qc=useQueryClient()
  const storage="sg-step-"+shop.profile
  const [index,step]=useState(()=>{
    try{
      const last=Number(localStorage.getItem(storage))
      if(steps[last]!==undefined)return last
    }catch{}
    return 0
  })
  const [file,select]=useState<File>(),[confirming,ask]=useState(false)
  const kind=steps[index],key=paths[kind].replace("-","_")
  const descriptions=[
    t("Ajoutez les codes et les noms de vos fournisseurs si vos produits ou commandes y font référence.","Add supplier codes and names if your products or orders reference them."),
    t("Indiquez la référence, le nom, le prix de vente et le coût d’achat de chaque produit.","Include the reference, name, selling price and cost of each product."),
    t("Indiquez les quantités vendues par jour et par produit, sur au moins sept dates.","Include daily sales quantities per product for at least seven dates."),
    t("Indiquez les quantités disponibles avant réservations et la date du comptage, identique à la dernière date de vente.","Enter quantities before reservations and the count date, matching the latest sales date."),
    t("Ajoutez les commandes déjà passées avec les quantités et les dates de livraison prévues.","Add outstanding orders with quantities and expected arrival dates.")
  ]
  function send(f:File,digest?:string){
    const body=new FormData()
    body.append("file",f)
    return request<Row>("/imports/"+key+(digest?"?confirm_digest="+digest:""),{method:"POST",body})
  }
  const preview=useMutation({mutationFn:(f:File)=>send(f)})
  const save=useMutation({mutationFn:()=>send(file!,preview.data!.digest),
    onSuccess:async()=>{ask(false);await qc.invalidateQueries()}})
  const analyze=useMutation({mutationFn:()=>post("/forecasts",{confirm:true}),
    onSuccess:async()=>{await qc.invalidateQueries()}})
  const busy=save.isPending||preview.isPending||analyze.isPending
  const result=preview.data,report=result?.report,saved=save.data
  function choose(i:number){
    if(busy)return
    step(i);ask(false);select(undefined);preview.reset();save.reset();analyze.reset()
    try{localStorage.setItem(storage,String(i))}catch{}
  }
  function pick(next?:File){
    if(!next||busy)return
    ask(false);save.reset();analyze.reset();select(next);preview.mutate(next)
  }
  function issue(reason:string){
    if(/date|datetime|time data/i.test(reason))return t("Utilisez une date AAAA-MM-JJ et vérifiez l’ordre des dates.","Use YYYY-MM-DD and check the order of dates.")
    if(/statut/i.test(reason))return t("Utilisez en_attente, en_transit, recue ou annulee.","Use pending, in_transit, received or cancelled.")
    if(/obligatoire/i.test(reason))return t("Complétez la référence et les champs obligatoires.","Fill in the reference and required fields.")
    return t("Vérifiez les prix et les quantités. Saisissez des nombres positifs ou nuls, sans devise.","Check prices and quantities. Enter non-negative numbers without currency symbols.")
  }
  const next=steps[index+1]
  const finished=analyze.data
  return <div className="stack">
    {progress.last_import?<div className="panel row wrap">
      <div><small>{t("Dernière importation","Last import")}</small><h2>{dt(progress.last_import.slice(0,10),true)} · {progress.last_import.slice(11,16)}</h2></div>
      <div className="grouped wrap">
        <button className="btn" disabled={busy} onClick={()=>{choose(0);document.querySelector(".workbench")?.scrollIntoView({block:"start"})}}>{t("Actualiser mes données","Update my data")}</button>
        <Link className="btn primary" to="/">{t("Accéder à mon tableau de bord","Open my dashboard")}<ArrowRight size={16}/></Link>
      </div></div>:<h2>{t("Bienvenue dans StockGuard AI. Importez les données de votre magasin pour obtenir vos premières recommandations.","Welcome to StockGuard AI. Import your store data to get your first recommendations.")}</h2>}
    <div className="workbench">
      <Panel title={t("Mes fichiers","My files")}>
        <div className="wizard">{steps.map((k,i)=>{
          const count=progress.counts[paths[k].replace("-","_")]
          return <button key={k} disabled={busy} aria-current={i===index?"step":undefined} onClick={()=>choose(i)}>
            <b>{count?"✓":i+1}</b><span>{names[k]}<small>{count?n(count)+" "+(count===1?t("ligne","row"):t("lignes","rows")):i===0||i===4?t("Facultatif","Optional"):t("Requis","Required")}</small></span>
          </button>})}</div>
      </Panel>
      <div className="stack">
        {progress.ready>0&&(!file||saved)&&<div className="analysis"><Panel title={t("Analyse du magasin","Store analysis")}>
          <p>{n(progress.ready)} / {n(progress.counts.products)} {t("produits prêts pour l’analyse","products ready for analysis")}</p>
            {analyze.isPending?<div role="status" className="stack"><p>{t("Estimation des ventes et préparation des conseils… Gardez cette page ouverte.","Estimating sales and preparing your recommendations… Keep this page open.")}</p><progress/></div>:
            finished?.count?<Link className="btn primary" to="/">{t("Analyse terminée · Voir mon tableau de bord","Analysis complete · View dashboard")}<ArrowRight size={16}/></Link>:
            <button className="btn primary analyze" disabled={busy||!!confirming} onClick={()=>analyze.mutate()}>{t("Analyser mon magasin","Analyse my store")}<ArrowRight size={16}/></button>}
            <Problem error={analyze.error}/>
        </Panel></div>}
        <Panel title={names[kind]} tools={<a className="btn" href={"/api/v1/templates/"+key+"?language="+(en?"en":"fr")} download><Download size={15}/>{t("Modèle CSV","CSV template")}</a>}>
          <p>{descriptions[index]}</p>
          {kind===2&&progress.sales_end&&<b>{t("Date de comptage attendue","Expected count date")} · {dt(progress.sales_end,true)}</b>}
          <label className="drop" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();pick(e.dataTransfer.files[0])}}>
            <UploadCloud size={28} className="orange"/>
            <b>{file?.name||t("Déposez votre fichier ou cliquez pour le choisir","Drop a file here or click to browse")}</b>
            <small>CSV / Excel (.xlsx) · {t("20 Mo maximum","20 MB max")} · {money}</small>
            <input key={index} type="file" accept=".csv,.xlsx" disabled={busy} onChange={e=>{pick(e.target.files?.[0]);e.target.value=""}}/>
          </label>
          {preview.isPending&&<Loading/>}
          <Problem error={preview.error||save.error}/>
          {saved?<div className="stack import-receipt" role="status">
            <b className="green">{t("Importation réussie","Import complete")}</b>
            <Stats items={[[t("Ajoutées","Added"),n(saved.inserted_count)],[t("Actualisées","Updated"),n(saved.updated_count)],[t("Ignorées","Ignored"),n(saved.ignored_count)]]}/>
            <div className="grouped wrap"><button className="btn" onClick={()=>browse(kind+1)}>{t("Voir les données","View data")}</button>
              {next!==undefined&&<button className="btn primary next" disabled={busy} onClick={()=>choose(index+1)}>{t("Continuer","Continue")} · {names[next]}<ArrowRight size={15}/></button>}</div>
          </div>:result?<div className="stack">
            <Stats items={[[t("Valides","Valid"),n(report.rows_valid)],[t("Écartées","Skipped"),n(report.rows_rejected)],[t("Dont doublons","Including duplicates"),n(report.duplicates_removed)]]}/>
            {report.missing_columns.length>0&&<div className="notice">{t("Ajoutez les colonnes du modèle","Add the template columns")} · {report.missing_columns.map(label).join(", ")}</div>}
            {Object.entries(result.missing as Record<string,string[]>).map(([resource,values])=><p key={resource} className="notice">{t("Importez d’abord","First import")} {resource==="suppliers"?names[3]:names[0]} · {values.slice(0,6).join(", ")}</p>)}
            {result.ready&&!confirming&&<button type="button" className="btn primary confirm-import" onClick={()=>ask(true)}>{t("Confirmer l’importation","Confirm import")}</button>}
            {confirming&&<div className="stack">
              <p className="notice">{t("Les lignes valides seront ajoutées à votre magasin. Les valeurs existantes ayant la même référence ou la même clé seront remplacées, y compris les champs laissés vides. Vérifiez les montants en","Valid rows will be added. Matching records will be updated, including blank fields. Check all amounts in")} {money}.</p>
              <div className="grouped wrap"><button disabled={busy} className="btn" onClick={()=>ask(false)}>{t("Annuler","Cancel")}</button><button disabled={busy} className="btn primary commit-import" onClick={()=>save.mutate()}>{t("Enregistrer","Save")} · {n(report.rows_valid)}</button></div>
            </div>}
            {!!result.preview.length&&<Grid title={t("Aperçu","Preview")} rows={result.preview} cols={cols(Object.keys(result.preview[0]).filter(k=>!k.endsWith("_id")&&!["source","is_demo_generated"].includes(k)))}/>}
            {!!report.errors.length&&!report.missing_columns.length&&<Grid title={t("Lignes à corriger","Rows to fix")} rows={report.errors.map((e:Row)=>({row:e.row,error:issue(e.error)}))} cols={[["row",t("Ligne","Row")],["error",t("Conseil","Tip"),r=><span style={{whiteSpace:"normal"}}>{r.error}</span>]]}/>}
            {!report.rows_total&&<p>{t("Fichier vide. Ajoutez au moins une ligne.","Empty file. Add at least one row.")}</p>}
          </div>:<div className="row wrap"><p>{t("Vérification automatique avant tout enregistrement.","Your file is checked before saving.")}</p>
            {index===0&&<button className="btn" onClick={()=>choose(1)}>{t("Passer cette étape","Skip this step")}</button>}</div>}
        </Panel>
        {!progress.ready&&<small>{t("L’analyse nécessite des produits, sept dates de vente et un stock à jour.","Analysis requires products, seven sales dates and a current stock count.")}</small>}
      </div>
    </div>
  </div>
}

function Browse({index}:{index:number}){
  const {names,label,cols,value}=useFields()
  const {shop,money}=useStore()
  const {t}=useLocale()
  const [selected,open]=useState<Row>(),[filter,pick]=useState("")
  const list=useList(paths[index])
  const rows=list.data||[]
  const fields=["sku name category supplier available purchase_cost unit_price lead_time_days","sku product sale_date quantity_sold revenue avg_unit_price is_censored_stockout","sku product quantity_on_hand quantity_reserved available storage_capacity last_counted_at","code name contact_email lead_time_days min_order_amount","order_reference sku supplier order_date expected_delivery_date quantity_ordered total_cost status","filename import_type status rows_total rows_valid rows_rejected created_at"][index].split(" ")
  const k=["category","sale_date","last_counted_at","lead_time_days","status","import_type"][index]
  const options=[...new Set(rows.map(r=>r[k]).filter(v=>v!=null))].sort()
  if(list.isError||list.isPending)return <QueryState q={list}/>
  return <><div className="row wrap"><p>{shop.name} · {money}</p><Refresh refresh={()=>list.refetch()}/></div>
    <Grid rows={filter?rows.filter(r=>String(r[k])===filter):rows} cols={cols(fields)} file={paths[index]} title={names[index]} open={open}
      tools={<select aria-label={label(k)} value={filter} onChange={e=>pick(e.target.value)}><option value="">{label(k)} · {t("Tout","All")}</option>{options.map(v=><option key={v} value={v}>{value(k,v)}</option>)}</select>}/>
    {selected&&<Drawer title={selected.name||selected.product||selected.filename||selected.order_reference} close={()=>open(undefined)}>
      <small>{shop.name}</small>
      <Facts items={Object.keys(selected).filter(key=>!key.endsWith("_id")&&!["id","report_json","is_demo_generated","source","uploaded_by"].includes(key)).map(key=>[label(key),value(key,selected[key])])}/>
      {selected.sku&&<Link className="btn primary" to={"/forecasts?sku="+encodeURIComponent(selected.sku)}>{t("Voir les prévisions","View forecasts")}</Link>}
    </Drawer>}</>
}
export default function Catalogue(){
  const {t,nav}=useLocale()
  const [params,setParams]=useSearchParams()
  const tabs=["import",...paths]
  const tab=Math.max(0,tabs.indexOf(params.get("tab")||"import"))
  const change=(i:number)=>setParams({tab:tabs[i]})
  const {names}=useFields()
  const progress=useQuery({queryKey:["onboarding"],queryFn:()=>request<Progress>("/onboarding")})
  return <Page title={tab?nav[1]:t("Importation des données","Import your data")} period={false}>
    <Tabs options={[t("Importation","Import"),...names]} active={tab} change={change}/>
    {tab?<Browse key={tab} index={tab-1}/>:progress.data?<Importer progress={progress.data} browse={change}/>:<QueryState q={progress}/>}
  </Page>
}
