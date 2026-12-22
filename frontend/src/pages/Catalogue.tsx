import {useEffect,useMemo,useRef,useState} from "react"
import {Link} from "react-router-dom"
import {useMutation,useQueryClient} from "@tanstack/react-query"
import {ArrowRight,Download,UploadCloud} from "lucide-react"
import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {useSearchParams} from "react-router-dom"
import {request,selectWorkspace} from "@/services/api"
import {Drawer,Loading} from "@/components/Controls"
import {type Row,Page,Panel,Grid,Stats,Field,Facts,Tabs,Problem,QueryState,useList,post,Refresh} from "@/components/Business"

const paths=["products","sales","inventory","suppliers","purchase-orders","imports"]
function useFields(){
  const {t,en,n,dt}=useLocale()
  const names=t("Produits|Ventes|Inventaire|Fournisseurs|Commandes|Historique","Products|Sales|Inventory|Suppliers|Purchase orders|History").split("|")
  const keys="sku name category supplier unit_price purchase_cost available lead_time_days safety_stock min_order_qty max_order_qty priority_level sale_date quantity_sold revenue avg_unit_price is_censored_stockout quantity_on_hand quantity_reserved storage_capacity last_counted_at code contact_email min_order_amount order_reference quantity_ordered unit_cost total_cost status order_date expected_delivery_date source filename import_type rows_total rows_valid rows_rejected created_at product updated_at overstock_threshold_days is_active file_format supplier_code is_demo_generated".split(" ")
  const labels=t("Réf.|Désignation|Catégorie|Fournisseur|Prix|Coût|Disponible|Délai (j)|Sécurité|Minimum|Maximum|Priorité|Vente|Quantité|CA|Prix moyen|Vente censurée|En stock|Réservé|Capacité|Comptage|Code|E-mail|Panier minimum|Commande|Quantité|Coût unitaire|Total|Statut|Commandé le|Réception|Source|Fichier|Nature|Lignes|Valides|Rejetées|Création|Produit|Mise à jour|Couverture cible|Actif|Format|Fournisseur|Simulé",
    "SKU|Name|Category|Supplier|Price|Cost|Available|Lead (d)|Safety|Minimum|Maximum|Priority|Sale date|Units|Revenue|Average price|Censored sale|On hand|Reserved|Capacity|Counted|Code|Email|Basket minimum|Order|Quantity|Unit cost|Total|Status|Order date|Arrival|Source|File|Type|Rows|Valid|Rejected|Created|Product|Updated|Target cover|Active|Format|Supplier|Simulated").split("|")
  const label=(k:string)=>labels[keys.indexOf(k)]||k
  const status:Row={pending:t("En attente","Pending"),in_transit:t("En transit","In transit"),received:t("Reçue","Received"),cancelled:t("Annulée","Cancelled"),success:t("Réussi","Success"),completed:t("Terminé","Completed"),partial:t("Partiel","Partial"),failed:t("Échec","Failed")}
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
  function issue(s:string){
    if(!en)return s.replace(/^(Unknown datetime|Date parsing|Unable to parse|could not convert|invalid literal).*$/i,"Valeur ou date illisible. Vérifiez le format.")
    return s.replace("Colonnes obligatoires manquantes","Missing required columns").replace(" et "," and ")
      .replace("sont obligatoires","are required").replace("est obligatoire","is required")
      .replace("valeur entière manquante","missing integer").replace("valeur entière attendue, reçu","expected integer, got")
      .replace("valeur numérique","numeric value").replace("manquante","missing").replace("attendue, reçu","expected, got")
      .replace("valeur hors plage","value outside range").replace("booléen invalide","invalid boolean")
      .replace("ne peut pas être inférieur à","cannot be lower than").replace("doit être postérieure ou égale à","must be on or after")
      .replace("date manquante","missing date").replace("Statut commande invalide","Invalid order status")
  }
  return {names,label,value,cols,issue}
}

function Importer({browse}:{browse:(index:number)=>void}){
  const {shop}=useStore()
  const {t,n}=useLocale()
  const {names,cols,issue}=useFields()
  const target=shop.import_workspace?t("Mon magasin","My store"):shop.name
  const [confirming,ask]=useState(false)
  const [kind,pick]=useState(0),[file,setFile]=useState<File>()
  const qc=useQueryClient()
  const key=paths[kind].replace("-","_")
  const send=(digest?:string)=>{
    const body=new FormData()
    body.append("file",file!)
    return request<Row>("/imports/"+key+(digest?"?confirm_digest="+digest:""),{method:"POST",body},!!shop.import_workspace)
  }
  const preview=useMutation({mutationFn:()=>send()})
  const save=useMutation({
    mutationFn:()=>send(preview.data!.digest),
    onSuccess:async()=>{
      if(shop.demo&&shop.import_workspace){
        await qc.cancelQueries()
        selectWorkspace(true)
        qc.removeQueries({type:"inactive"})
      }
      await qc.invalidateQueries()
    }
  })
  const demo=useMutation({mutationFn:()=>post("/imports/demo?confirm=true",{}),onSuccess:()=>qc.invalidateQueries()})
  const result=preview.data,report=result?.report,saved=save.data
  const summary=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    const el=summary.current
    if(el && el.getBoundingClientRect().bottom+(saved?245:120)>window.innerHeight){
      el.scrollIntoView({block:"center"})
    }
  },[result,saved])
  const pending=preview.isPending||save.isPending||demo.isPending
  const reset=(f?:File)=>{setFile(f);preview.reset();save.reset();demo.reset()}
  const step=saved?6:result?.ready?5:result?4:file?3:2
  return <div className="workbench">
    <Panel title={t("Assistant d’import","Import wizard")}>
      <div className="steps">{t("Choisir les données|Modèle CSV|Charger un fichier|Aperçu|Validation|Confirmation|Bilan","Choose data|CSV template|Upload file|Preview|Validation|Confirm|Summary").split("|").map((s,i)=>
        <span key={i} className={i===step?"current":""}><i>0{i+1}</i>{s}</span>)}</div>
      <hr/><p>{t("Commencez par les fournisseurs et les produits. Utilisez leurs références pour les stocks, les ventes et les commandes.","Start with suppliers and products. Use their codes for stock, sales and purchase orders.")}</p>
    </Panel>
    <div className="stack"><Panel title={t("Importer dans","Import into")+" · "+target} tools={<a className="btn" href={"/api/v1/templates/"+key} download><Download size={15}/>{t("Modèle CSV","CSV template")}</a>}>
      {shop.demo&&<div className="notice">{shop.import_workspace?
        t("La démo UCI reste intacte. La validation et l’enregistrement utilisent Mon magasin. Après confirmation, son catalogue s’ouvrira dans cet onglet.","The UCI demo stays intact. Validation and saving use My store. This tab will switch to that store after confirmation."):
        t("Démo UCI protégée · aperçu seul. Lancez FastAPI sur stockguard_ai_test et préparez Mon magasin pour activer les imports.","Protected UCI demo · preview only. Run FastAPI on stockguard_ai_test and prepare My store to enable imports.")}</div>}
      <Field label={t("Type de données","Data type")}><select disabled={pending} value={kind} onChange={e=>{pick(+e.target.value);reset()}}>{names.slice(0,5).map((x,i)=><option key={x} value={i}>{x}</option>)}</select></Field>
      {key==="inventory"&&<p>{t("Indiquez la date réelle de comptage dans last_counted_at (AAAA-MM-JJ). Les projections exigent la même date que la dernière vente.","Enter the actual count date in last_counted_at (YYYY-MM-DD). Projections require it to match the last sale date.")}</p>}
      <label className="dropzone"><UploadCloud className="blue" size={30}/><b>{file?.name||t("Déposez un fichier ou cliquez pour parcourir","Drop a file or click to browse")}</b>
        <small>CSV · Excel (.xlsx) · 20 MB</small><input key={key} type="file" accept=".csv,.xlsx" disabled={pending} onChange={e=>{reset(e.target.files?.[0]);e.target.value=""}}/></label>
      <div className="row wrap"><small>{t("Les doublons conservent la première ligne valide.","The first valid row is kept for duplicates.")}</small>
        <button className="btn primary" disabled={!file||pending||!!saved} onClick={()=>{save.reset();preview.mutate()}}>{t("Prévisualiser et valider","Preview and validate")}<ArrowRight size={15}/></button></div>
      <Problem error={preview.error||save.error||demo.error}/>
      {pending&&<Loading/>}
    </Panel>
    {report&&<>
      <div ref={summary} aria-live="polite"><Stats items={[[t("Lignes","Rows"),n(report.rows_total)],[t("Valides","Valid"),n(report.rows_valid)],[t("Rejetées","Rejected"),n(report.rows_rejected)],[t("Dont doublons","Incl. duplicates"),n(report.duplicates_removed)]]}/></div>
      {Object.entries(result.missing??{}).map(([resource,values])=>
        <div className="notice" role="alert" key={resource}>
          <b>{resource==="suppliers"?t("Importez d’abord le fichier Fournisseurs.","Import the Suppliers file first."):t("Importez d’abord le fichier Produits.","Import the Products file first.")}</b>
          <p>{t("Références absentes de","Missing references in")} {target} · {(values as string[]).slice(0,15).join(", ")}{(values as string[]).length>15?" …":""}</p>
        </div>)}
      {result.ready&&!saved&&<button className="btn primary confirm-import" disabled={pending} onClick={()=>ask(true)}>
        {t("Confirmer l'importation","Confirm import")} · {n(report.rows_valid)} → {target}</button>}
      {confirming&&<Drawer title={t("Confirmer l'importation","Confirm import")} close={()=>ask(false)}>
        <p>{t("Destination","Destination")} · <b>{target}</b></p>
        <p>{file?.name} · {names[kind]}</p>
        <Stats items={[[t("À enregistrer","To save"),n(report.rows_valid)],[t("Ignorées","Ignored"),n(report.rows_rejected)]]}/>
        <p>{t("Les références existantes seront mises à jour. Cette action enregistre les lignes valides dans MySQL.","Existing records will be updated. This saves valid rows to MySQL.")}</p>
        <button className="btn primary commit-import" disabled={pending} onClick={()=>{ask(false);save.mutate()}}>{t("Enregistrer dans","Save to")} {target}</button>
        <button className="btn cancel-import" onClick={()=>ask(false)}>{t("Annuler","Cancel")}</button>
      </Drawer>}
      {saved&&<Panel cls="import-receipt" title={t("Importation réussie","Import successful")+" · "+target+" #"+saved.import_id}>
        <Stats items={[[t("Insérées","Inserted"),n(saved.inserted_count)],[t("Mises à jour","Updated"),n(saved.updated_count)],[t("Ignorées","Ignored"),n(saved.ignored_count??saved.rows_rejected)]]}/>
        <div className="row wrap"><small role="status">{t("Enregistrement MySQL confirmé.","Saved to MySQL.")}</small>
        <button className="btn primary view-import" onClick={()=>browse(kind+1)}>{t("Voir","View")} · {names[kind]}</button></div>
      </Panel>}
      {!!result.preview.length&&<Grid title={t("Aperçu · 10 premières lignes","Preview · first 10 rows")} rows={result.preview} cols={cols(Object.keys(result.preview[0]))}/>}
      {!!report.errors.length&&<Grid title={t("Erreurs","Errors")} file="errors" rows={report.errors} cols={[["row",t("Ligne","Row")],["error",t("Motif","Reason"),r=><span style={{whiteSpace:"normal"}}>{issue(r.error)}</span>]]}/>}
    </>}
    {shop.demo&&<details><summary>{t("Maintenance de la démo UCI","UCI demo maintenance")}</summary>
      <button className="btn" disabled={pending} onClick={()=>{if(confirm(t("Réimporter les cinq jeux UCI préparés dans la démo ? Les lignes existantes seront actualisées.","Reload all five prepared UCI files in the demo? Existing rows will be updated.")))demo.mutate()}}>{t("Recharger les données UCI","Reload UCI data")}</button>
      {demo.data&&<p role="status">{t("Démo actualisée","Demo updated")}</p>}</details>}
    </div></div>
}

function Browse({index}:{index:number}){
  const {names,label,cols,value}=useFields()
  const {shop,money}=useStore()
  const {t,demo}=useLocale()
  const [selected,open]=useState<Row>(),[filter,pick]=useState("")
  const list=useList(paths[index]),products=useList("products",[0,1,2,4].includes(index))
  const suppliers=useList("suppliers",index===0||index===4),inventory=useList("inventory",index===0)
  const rows=useMemo(()=>{
    const names=new Map(products.data?.map(p=>[p.id,p]))
    const vendors=new Map(suppliers.data?.map(s=>[s.id,s.name]))
    const counts=new Map(inventory.data?.map(i=>[i.product_id,i.available]))
    return list.data?.map((r):Row=>{
      const p=names.get(r.product_id)
      return {...r,...(p?{sku:p.sku,product:p.name}:{}),...(index===0?{available:counts.get(r.id)}:{}),
        ...(r.supplier_id?{supplier:vendors.get(r.supplier_id)}:{})}
    })||[]
  },[products.data,suppliers.data,inventory.data,list.data,index])
  const fields=["sku name category supplier available purchase_cost unit_price lead_time_days","sku product sale_date quantity_sold revenue avg_unit_price is_censored_stockout","sku product quantity_on_hand quantity_reserved available storage_capacity last_counted_at","code name contact_email lead_time_days min_order_amount","order_reference sku supplier order_date expected_delivery_date quantity_ordered total_cost status","filename import_type status rows_total rows_valid rows_rejected created_at"][index].split(" ")
  const k=["category","sale_date","last_counted_at","lead_time_days","status","import_type"][index]
  const options=[...new Set(rows.map(r=>r[k]).filter(v=>v!=null))].sort()
  const wait=[list,products,suppliers,inventory].find(x=>x.isEnabled&&(x.isError||x.isPending))
  if(wait)return <QueryState q={wait}/>
  return <><div className="row wrap"><p>{shop.demo?demo:shop.name} · {money}</p><Refresh refresh={()=>list.refetch()}/></div>
    <Grid rows={filter?rows.filter(r=>String(r[k])===filter):rows} cols={cols(fields)} file={paths[index]} title={names[index]} open={open}
      tools={<select aria-label={label(k)} value={filter} onChange={e=>pick(e.target.value)}><option value="">{label(k)} · {t("Tout","All")}</option>{options.map(v=><option key={v} value={v}>{value(k,v)}</option>)}</select>}/>
    {selected&&<Drawer title={selected.name||selected.product||selected.filename||selected.order_reference} close={()=>open(undefined)}>
      <small>{shop.demo?demo:shop.name}</small>
      <Facts items={Object.keys(selected).filter(key=>!key.endsWith("_id")&&!["id","report_json"].includes(key)).map(key=>[label(key),value(key,selected[key])])}/>
      {selected.sku&&<Link className="btn primary" to={"/forecasts?sku="+encodeURIComponent(selected.sku)}>{t("Voir les prévisions","View forecasts")}</Link>}
    </Drawer>}</>
}
export default function Catalogue(){
  const {t,nav}=useLocale()
  const [params,setParams]=useSearchParams()
  const {shop}=useStore()
  const tabs=["import",...paths]
  const tab=Math.max(0,tabs.indexOf(params.get("tab")||"products"))
  const change=(i:number)=>setParams({tab:tabs[i]})
  const {names}=useFields()
  return <Page title={nav[1]} sub={t("Sources, qualité des données et historique","Sources, data quality and history")} period={false} tools={shop.import_workspace&&
    <button className="btn switch-workspace" onClick={()=>{selectWorkspace(shop.demo);window.location.assign("/data")}}>
      {shop.demo?t("Ouvrir Mon magasin","Open My store"):t("Voir la démo UCI","View UCI demo")}</button>}>
    <Tabs options={[t("Importation","Import"),...names]} active={tab} change={change}/>
    {tab?<Browse key={tab} index={tab-1}/>:<Importer browse={change}/>}</Page>
}
