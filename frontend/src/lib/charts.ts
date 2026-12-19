// Load chart code only when a future data view requires it.
export async function loadCharts() {
  const [core, charts, components, renderers] = await Promise.all([
    import("echarts/core"), import("echarts/charts"),
    import("echarts/components"), import("echarts/renderers"),
  ])
  core.use([charts.LineChart, charts.BarChart, components.GridComponent,
    components.TooltipComponent, components.AriaComponent, renderers.SVGRenderer])
  return core
}
