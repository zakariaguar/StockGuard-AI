import {useState} from "react"
import {useSearchParams,Link} from "react-router-dom"
import {useQuery,useMutation,useQueryClient} from "@tanstack/react-query"
import {useLocale} from "@/lib/locale"
import {useStore} from "@/layouts/Root"
import {request} from "@/services/api"
import {type Row,Panel,Page,Field,Grid,useList,QueryState,Problem,post} from "@/components/Business"
import {DemandChart} from "@/components/Demand"
import {Reliability} from "./Stock"

export default function Forecasts(){
  const {t,n,nav}=useLocale(),{h}=useStore(),qc=useQueryClient()
  const [params]=useSearchParams()
  const [sku,pick]=useState(params.get("sku")||"")
  const products=useList("products")
  const data=useQuery({queryKey:["forecast-view",h,sku],queryFn:({signal})=>request<Row>(sku?
    "/forecasts/series?"+new URLSearchParams({sku,horizon:String(h)}):"/dashboard?horizon="+h,{signal})})
  const train=useMutation({mutationFn:()=>post("/forecasts",{confirm:true,...(sku?{skus:[sku]}:{})}),onSuccess:()=>qc.invalidateQueries()})
  const d=data.data,past=t("Ventes passées","Past sales"),future=t("Ventes estimées","Estimated sales")
  const total=sku?d?.totals[h]:d?.metrics.demand
  return <Page title={nav[5]} sub={t("Préparez les prochaines semaines à partir de vos ventes.","Plan the next few weeks using your sales history.")}>
    <div className="row wrap">
      <Field label={t("Produit","Product")}><select className="product" disabled={train.isPending} value={sku} onChange={e=>{pick(e.target.value);train.reset()}}>
        <option value="">{t("Tous les produits","All products")}</option>
        {products.data?.map(p=><option key={p.sku} value={p.sku}>{p.name} · {p.sku}</option>)}</select></Field>
      <button className="btn primary" disabled={!products.data?.length||train.isPending} onClick={()=>train.mutate()}>{train.isPending?t("Estimation en cours…","Forecasting…"):t("Actualiser les prévisions","Update forecasts")}</button>
    </div>
    {train.isPending&&<progress/>}<Problem error={train.error}/><QueryState q={products}/><QueryState q={data}/>
    {d&&<>
      {total==null?<Link className="btn" to="/data">{t("Données insuffisantes · Vérifier mes fichiers et lancer l’analyse","Insufficient data · Check files and run analysis")}</Link>:
        <Panel title={future+" · "+n(total,1,"u.")} tools={<div className="grouped small"><i className="swatch"/>{past}<i className="swatch projection"/>{future}</div>}>
          <DemandChart chart={d.chart} past={past} future={future} label={nav[5]} digits={2}/>
          {sku?<Reliability value={d.confidence}/>:<small>{n(d.valid.length)} / {n(d.count)} {t("produits inclus dans l’estimation","products included")}</small>}
        </Panel>}
      {!sku&&d.rows.length>0&&<Grid title={t("Par produit","By product")} rows={d.rows} open={r=>pick(r.sku)}
        cols={[["name",t("Produit","Product")],["demand",future,r=>n(r.demand,1)],["available",t("Disponible","Available")],["confidence",t("Fiabilité","Reliability"),r=><Reliability value={r.confidence} compact/>]]}/>}
    </>}
  </Page>
}
