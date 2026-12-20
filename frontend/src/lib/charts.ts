import { init, use } from "echarts/core"
import { LineChart, BarChart } from "echarts/charts"
import { GridComponent, TooltipComponent, AriaComponent, MarkLineComponent, MarkAreaComponent } from "echarts/components"
import { SVGRenderer } from "echarts/renderers"

use([LineChart,BarChart,GridComponent,TooltipComponent,AriaComponent,MarkLineComponent,MarkAreaComponent,SVGRenderer])
export const palette=["#6388ff","#ff713d","#35c98b","#f5b942"]
export function createChart(el:HTMLDivElement) {
  return init(el,{
    color:palette, textStyle:{fontFamily:"Inter Variable, Segoe UI, sans-serif",fontSize:11,color:"#a4adbc"},
    categoryAxis:{axisLine:{show:false},axisTick:{show:false},axisLabel:{color:"#a4adbc"}},
    valueAxis:{splitLine:{lineStyle:{color:"#272c38",type:"dashed"}},axisLabel:{color:"#a4adbc"}},
    tooltip:{backgroundColor:"#222733",borderColor:"#485065",textStyle:{color:"#f4f5f7",fontSize:12}}
  },{renderer:"svg"})
}
