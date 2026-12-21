import type { Palette } from "./theme"
import { init, use } from "echarts/core"
import { LineChart, BarChart } from "echarts/charts"
import { GridComponent, TooltipComponent, AriaComponent, MarkLineComponent, MarkAreaComponent } from "echarts/components"
import { SVGRenderer } from "echarts/renderers"

use([LineChart,BarChart,GridComponent,TooltipComponent,AriaComponent,MarkLineComponent,MarkAreaComponent,SVGRenderer])

export function chartTheme(c: Palette) {
  return {
    color:[c.blue,c.orange,c.green,c.amber],
    textStyle:{fontFamily:"Inter Variable, Segoe UI, sans-serif",fontSize:11,color:c.secondary},
    categoryAxis:{axisLine:{show:false},axisTick:{show:false},axisLabel:{color:c.secondary}},
    valueAxis:{splitLine:{lineStyle:{color:c.grid,type:"dashed"}},axisLabel:{color:c.secondary}},
    tooltip:{backgroundColor:c.tooltip,borderColor:c.frame,textStyle:{color:c.text,fontSize:12}}
  }
}

export function createChart(el: HTMLDivElement, colors: Palette) {
  return init(el, chartTheme(colors), {renderer:"svg"})
}
