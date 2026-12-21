import { lazy, Suspense, useMemo, useState } from "react"
import { Table2, ChartNoAxesCombined } from "lucide-react"
import type { Dashboard } from "@/lib/domain"
import { useTheme } from "@/lib/theme"
import { useLocale } from "@/lib/locale"
import { useStore } from "@/layouts/Root"

const Chart=lazy(()=>import("./Chart"))
export default function Demand({data}:{data:Dashboard}){
  const {t,n,dt,warning,en}=useLocale()
  const {colors}=useTheme()
  const {shop}=useStore()
  const [tab,setTab]=useState(false)
  const title=t("Ventes et demande","Sales & demand")
  const past=t("Ventes","Sales"), future=t("Prévision","Forecast")
  const days=useMemo(()=>Object.keys({...data.hist,...data.future}).sort(),[data])
  const options=useMemo(()=>{
    const line=(name:string,values:Record<string,number>,color:string,fill:string)=>({
      name,type:"line",showSymbol:false,connectNulls:false,lineStyle:{color,width:2.25},itemStyle:{color},
      data:days.map(day=>values[day]??null),
      areaStyle:{color:{type:"linear",x:0,y:0,x2:0,y2:1,colorStops:[{offset:0,color:fill},{offset:1,color:color+"06"}]}}
    })
    const first=Object.keys(data.future).sort()[0]
    return {grid:{left:42,top:16,bottom:32,right:12},
      tooltip:{trigger:"axis",confine:true,renderMode:"richText",valueFormatter:(v:number|null)=>n(v,1,"u.")},
      xAxis:{type:"category",boundaryGap:false,data:days,axisLabel:{formatter:(v:string)=>dt(v),hideOverlap:true}},
      yAxis:{type:"value",splitNumber:4,axisLabel:{formatter:(v:number)=>n(v)}},
      series:[line(past,data.hist,colors.blue,colors.salesFill),{...line(future,data.future,colors.orange,colors.demandFill),
        markArea:first?{silent:true,itemStyle:{color:colors.forecast},data:[[{xAxis:first},{xAxis:days.at(-1)}]]}:undefined,
        markLine:first?{silent:true,symbol:"none",lineStyle:{color:colors.boundary,type:"dashed"},label:{show:false},data:[{xAxis:first}]}:undefined}]}
  },[data,en,days,colors])
  return <section className="panel major demand">
    <div className="row wrap"><h2>{title}</h2><div className="grouped small"><i className="swatch"/>{past}<i className="swatch projection"/>{future}
      <button className="icon" aria-label={tab?t("Graphique","Chart"):t("Valeurs","Data table")} onClick={()=>setTab(!tab)}>{tab?<ChartNoAxesCombined size={17}/>:<Table2 size={16}/>}</button>
    </div></div>
    <div className="grouped small wrap"><b className="total">{n(data.metrics.demand)}</b>{t("unités prévues","units forecast")}<span className="divider"/>{t("Service sans achat","Fill rate without orders")} <b>{n(data.metrics.service,1,"%")}</b></div>
    {!days.length?<div className="empty">{t("Aucune vente disponible","No sales available")}</div>:tab?
      <div className="chart scroll"><table><thead><tr><th>Date</th><th>{past}</th><th>{future}</th></tr></thead>
        <tbody>{days.map(d=><tr key={d}><td>{dt(d,true)}</td><td>{n(data.hist[d])}</td><td>{n(data.future[d],2)}</td></tr>)}</tbody></table></div>:
      <Suspense fallback={<div className="chart skeleton"/>}><Chart label={title} options={options}/></Suspense>}
    <footer><span>{t("Unités / jour","Units / day")} · {data.valid.length}/{data.count} {t("produits évalués","items assessed")}</span>
      {shop.demo&&<span className="yellow">{warning}</span>}</footer>
  </section>
}
