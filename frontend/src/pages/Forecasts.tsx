import {useState} from "react"
import {useQuery,useMutation,useQueryClient} from "@tanstack/react-query"
import {Link,useSearchParams} from "react-router-dom"
import {Play} from "lucide-react"
import {useLocale} from "@/lib/locale"
import {useTheme} from "@/lib/theme"
import {useStore} from "@/layouts/Root"
import {request} from "@/services/api"
import {type Row,Panel,Page,Stats,Grid,Product,Field,Numeric,useList,QueryState,Problem,Export,Plot,post} from "@/components/Business"

export function useModel(){
  const {t}=useLocale()
  const names:Row={moving_average:t("Moyenne mobile","Moving average"),seasonal_naive:t("Naïve saisonnière","Seasonal naive"),random_forest:"Random Forest"}
  return (id:string)=>names[id]||id||"—"
}
export function Scores({scores,periods,model}:{scores:Row;periods?:string[];model:string}){
  const {t,n,dt}=useLocale()
  const name=useModel()
  return <Panel title={t("Sélection sur validation","Selection on validation")}>
    {periods&&<div className="grouped wrap">{[t("Apprentissage","Training"),"Validation","Test"].map((x,i)=><span key={x} className="chip">{x} · {dt(periods[2*i]?.slice(0,10),true)} → {dt(periods[2*i+1]?.slice(0,10),true)}</span>)}</div>}
    <div className="scroll"><table><thead><tr><th>{t("Modèle","Model")}</th><th>MAE</th><th>RMSE</th><th>WAPE</th></tr></thead>
      <tbody>{["random_forest","moving_average","seasonal_naive"].map(k=><tr key={k}><td>{name(k)} {model===k&&<span className="tag green">{t("Retenu","Selected")}</span>}</td>
        <td>{n(scores[k]?.mae,2)}</td><td>{n(scores[k]?.rmse,2)}</td><td>{n(scores[k]?.wape==null?null:scores[k].wape*100,2,"%")}</td></tr>)}</tbody></table></div>
    <small>{t("RMSE minimale, puis MAE et simplicité. Un tiret indique une mesure indisponible.","Lowest RMSE, then MAE and simplicity. A dash means the score is unavailable.")}</small>
  </Panel>
}

export default function Forecasts(){
  const {n,dt,t,nav}=useLocale(),{colors:c}=useTheme()
  const {h,shop}=useStore()
  const [params]=useSearchParams()
  const products=useList("products"),qc=useQueryClient(),name=useModel()
  const [choice,pick]=useState(params.get("sku")||""),[run,choose]=useState("")
  const [all,scope]=useState(false),[validation,setV]=useState(30),[test,setT]=useState(30)
  const sku=choice||products.data?.[0]?.sku||""
  const series=useQuery({queryKey:["series",sku,h,run],enabled:!!sku,queryFn:({signal})=>request<Row>("/forecasts/series?"+new URLSearchParams({sku,horizon:String(h),...(run?{run_id:run}:{})}),{signal})})
  const train=useMutation({mutationFn:()=>post("/forecasts",{confirm:true,validation_days:validation,test_days:test,...(all?{}:{skus:[sku]})}),onSuccess:()=>{choose("");qc.invalidateQueries()}})
  const audit=useMutation({mutationFn:()=>post("/explainability",{sku,horizon:h})})
  const d=series.data
  const rows:Row[]=d?.rows||[],first=rows[0],past=t("Ventes observées","Observed sales"),future=t("Prévision","Forecast")
  const observed:Row[]=(d?.observed||[]).filter((r:Row)=>!first||r.sale_date.slice(0,10)<first.target_date)
  const dates=[...observed.map(r=>r.sale_date.slice(0,10)),...rows.map(r=>r.target_date)]
  const fresh=d&&train.data?.run_id===d.run_id?train.data?.results.find((r:Row)=>r.sku===sku):null
  const checked=audit.data?.sku===sku&&audit.data?.run===d?.run_id&&audit.data?.horizon===h?audit.data?.Prévision:null
  const scores=fresh?.validation_benchmarks||checked?.validation
  const periods=fresh?["train","val","test"].flatMap(k=>[fresh[k+"_start_date"],fresh[k+"_end_date"]]):checked?.periods
  const wape=first?.wape==null?null:Number(first.wape)*100
  return <Page title={t("Prévision de la demande","Demand forecasting")} sub={t("Ventes observées et projections récursives","Observed sales and recursive forecasts")}>
    <QueryState q={products}/>
    {products.data&&!products.data.length?<Link className="btn" to="/data">{nav[1]}</Link>:<div className="workbench">
      <form className="panel stack" onSubmit={e=>{e.preventDefault();if(confirm(t("Calculer et enregistrer les trois horizons dans ce magasin ?","Calculate and save all three horizons in this store?")))train.mutate()}}>
        <h2>{t("Série produit","Product series")}</h2>
        <Product rows={products.data||[]} value={sku} change={v=>{pick(v);choose("");audit.reset()}}/>
        <Field label={t("Historique","History")}><select value={run} onChange={e=>choose(e.target.value)}><option value="">{t("Dernier calcul","Latest run")}</option>
          {d?.runs.map((r:string)=><option key={r}>{r}</option>)}</select></Field>
        <hr/><h2>{t("Nouveau calcul","New forecast")}</h2>
        <Field label={t("Périmètre","Scope")}><select value={Number(all)} onChange={e=>scope(!!+e.target.value)}><option value="0">{sku}</option><option value="1">{t("Catalogue entier","Full catalogue")}</option></select></Field>
        <div className="fields"><Numeric label={t("Validation (j)","Validation (d)")} min={7} max={45} value={validation} change={setV}/><Numeric label={t("Test (j)","Test (d)")} min={7} max={45} value={test} change={setT}/></div>
        <small>{t("Entraînement et archivage à 7, 14 et 30 jours. Le calcul global peut prendre plusieurs minutes.","Training and storage at 7, 14 and 30 days. Full runs may take several minutes.")}</small>
        <button className="btn primary" disabled={!sku||train.isPending||audit.isPending}><Play size={15}/>{train.isPending?t("Calcul en cours…","Running…"):t("Lancer le calcul","Run forecast")}</button>
        <Problem error={train.error}/>
        {train.data&&<><small role="status">{train.data.run_id} · {n(train.data.count)} {t("lignes","rows")}</small><Export data={train.data} name="F2"/></>}
      </form>
      <div className="stack">{sku&&<QueryState q={series}/>}
      {d&&<><Panel title={sku+" · "+name(first?.model_name)} cls="tall" tools={<div className="grouped"><i className="swatch"/>{past}<i className="swatch projection"/>{future}</div>}>
        <div className="row wrap"><span className="hero-number">{n(d.totals[h],1,"u.")}</span><code>{d.run_id}</code></div>
        {dates.length?<Plot label={nav[5]} options={{grid:{left:47,right:15,top:12,bottom:30},xAxis:{type:"category",data:dates,boundaryGap:false,axisLabel:{formatter:(v:string)=>dt(v),hideOverlap:true}},yAxis:{type:"value"},
          tooltip:{trigger:"axis",renderMode:"richText",confine:true,valueFormatter:(v:number)=>n(v,2,"u.")},
          series:[{name:past,type:"line",showSymbol:false,data:observed.map(r=>r.quantity_sold),areaStyle:{color:c.salesFill}},
          {name:future,type:"line",showSymbol:false,data:[...observed.map(()=>null),...rows.map(r=>r.predicted_qty)],areaStyle:{color:c.demandFill},
          markLine:first?{symbol:"none",label:{show:false},lineStyle:{color:c.boundary},data:[{xAxis:first.target_date}]}:undefined}]}}/>:<p>{t("Historique indisponible","History unavailable")}</p>}
        {!first?<p>{t("Aucune prévision enregistrée.","No saved forecast.")}</p>:<>
          <Stats items={[["MAE · Test",n(first.mae,2)],["RMSE · Test",n(first.rmse,2)],["WAPE · Test",n(wape,2,"%")]]}/>
          {(wape==null||wape>=shop.defaults.wape)&&<div className="notice">{t("Fiabilité faible ou inconnue. Vérifiez la demande avant tout achat.","Low or unknown reliability. Review demand before purchasing.")}</div>}</>}
      </Panel>
      {scores?<Scores scores={scores} periods={periods} model={first?.model_name}/>:first&&<Panel title={t("Comparaison des modèles","Compare models")}><p>{t("Seul le test du gagnant est archivé. Reconstituer la validation standard du dernier calcul peut prendre du temps.","Only the winner’s test is archived. Rebuilding standard validation for the latest run may take time.")}</p>
        {d.run_id===d.runs[0]&&<button className="btn" disabled={train.isPending||audit.isPending} onClick={()=>audit.mutate()}>{audit.isPending?t("Vérification…","Checking…"):t("Vérifier le classement","Verify ranking")}</button>}
        <Problem error={audit.error}/>{audit.data&&!scores&&<small>{t("Classement non vérifiable pour cette série.","Cannot verify ranking for this series.")}</small>}</Panel>}
      <Grid rows={rows} title={future} file={"F2-"+sku} cols={[["target_date","Date",r=>dt(r.target_date,true)],["predicted_qty",t("Unités","Units"),r=>n(r.predicted_qty,2)],["model_name",t("Modèle","Model"),r=>name(r.model_name)]]}/></>}
      </div></div>}
  </Page>
}
