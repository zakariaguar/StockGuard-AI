import {useState} from "react"
import {useSearchParams} from "react-router-dom"
import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {DecisionForm} from "@/components/Planner"
import {Page,Panel,Facts,Product,QueryState,useList,type Row} from "@/components/Business"
import {Advice} from "./Stock"

export default function Explain(){
  const {t,n,dt,nav}=useLocale(),{money}=useStore()
  const [params]=useSearchParams()
  const products=useList("products")
  const [selected,pick]=useState(params.get("sku")||"")
  const sku=selected||products.data?.[0]?.sku
  function result(r:Row){
    const p=r.Optimisation,x=r.advice
    return <Panel cls="evidence" title={x.name}>
      <Advice r={x}/>
      {p&&<>
        <Facts items={[[t("Stock disponible","Available stock"),n(x.available)],[t("Besoin avant budget","Need before budget"),n(p.need)],[t("Quantité retenue","Selected quantity"),n(p.selected)],[t("Coût","Cost"),n(p.spend,2,money)],[t("Ventes supplémentaires estimées","Estimated extra sales"),n(p.incremental_sales,1)],[t("Commande conseillée","Suggested order date"),dt(x.order_date,true)]]}/>
        {p.selected<p.need&&<p>{p.capacity_limited?t("La capacité de stockage limite les achats.","Storage space limits purchases."):t("Le panier tient compte du budget, des autres produits et des conditions du fournisseur.","The basket accounts for the budget, other products and supplier conditions.")}</p>}
      </>}
    </Panel>
  }
  return <Page title={nav[8]} sub={t("Comprenez les quantités proposées pour chaque produit.","See why we suggest each quantity.")}>
    <QueryState q={products}/>
    <DecisionForm path="explainability" extra={{sku}} label={t("Expliquer la recommandation","Explain the recommendation")} disabled={!sku} render={result}>
      <Product rows={products.data||[]} value={sku||""} change={pick}/>
    </DecisionForm>
  </Page>
}
