import { useLayoutEffect, useRef } from "react"
import type { EChartsCoreOption } from "echarts/core"
import { chartTheme, createChart } from "@/lib/charts"
import { useTheme } from "@/lib/theme"

export default function Chart({options,label}:{options:EChartsCoreOption;label:string}){
  const ref=useRef<HTMLDivElement>(null)
  const {colors}=useTheme()
  const previous=useRef(colors)
  const instance=useRef<ReturnType<typeof createChart> | null>(null)

  useLayoutEffect(()=>{
    const el=ref.current!
    const chart=createChart(el,previous.current)
    instance.current=chart
    const observer=new ResizeObserver(()=>chart.resize())
    observer.observe(el)
    return ()=>{observer.disconnect();chart.dispose();instance.current=null}
  },[])

  useLayoutEffect(()=>{
    const chart=instance.current!
    const switching=previous.current!==colors
    if(switching){
      chart.setTheme(chartTheme(colors),{silent:true})
      previous.current=colors
    }
    chart.setOption({
      animation:!switching&&!matchMedia("(prefers-reduced-motion: reduce)").matches,
      animationDuration:180,animationDurationUpdate:140,
      tooltip:{trigger:"axis",confine:true,renderMode:"richText"},...options
    })
  },[options,colors])

  return <div className="chart" role="img" aria-label={label} ref={ref}/>
}
