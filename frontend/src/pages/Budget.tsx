import {useState} from "react"
import {Link} from "react-router-dom"
import {useLocale} from "@/lib/locale"
import {useStore} from "@/layouts/Root"
import {Archive,DecisionForm} from "@/components/Planner"
import {Page,Stats,Panel,Grid,Export,type Row} from "@/components/Business"

function Allocation({plan:r}:{plan:Row}){
  const {t,n,dt}=useLocale(),{money}=useStore()
  const rows:Row[]=r.rows.filter((x:Row)=>x.qty>0)
  const product=t("Produit","Product"),supplier=t("Fournisseur","Supplier"),qty=t("Quantité","Quantity"),cost=t("Coût","Cost")+" · "+money
  const order=t("Commander le","Order date"),arrival=t("Livraison","Delivery")
  const list=rows.map(x=>({[t("Référence produit","Product reference")]:x.sku,[product]:x.name,[supplier]:x.vendor,[qty]:x.qty,[cost]:x.cost,[order]:x.order,[arrival]:x.arrival}))
  return <div className="stack allocation">
    <Stats items={[[t("Disponible","Available"),n(r.initial,2,money)],[t("À dépenser","Recommended spend"),n(r.spent,2,money)],[t("Reste","Remaining"),n(r.remaining,2,money)],[t("Marge brute estimée","Estimated gross profit"),n(r.after.margin,2,money)]]}/>
    <Panel title={t("Après ces achats","After these orders")} tools={<Export name={t("Liste-achats","Shopping-list")} data={list}/>}>
      <p>{t("Produits en rupture estimée","Projected stockouts")} · {n(r.before.empty)} → {n(r.after.empty)}. {t("Marge estimée sur les ventes prévues, hors frais fixes.","Estimated gross profit on projected sales, before overheads.")}</p>
      {!!Object.keys(r.excluded||{}).length&&<p className="notice">{t("Certains produits n’ont pas assez de données pour ce plan.","Some products lack enough data for this plan.")}</p>}
      {!rows.length&&<p>{t("Aucun achat compatible avec le budget et les besoins actuels.","No purchase fits this budget and the current needs.")}</p>}
    </Panel>
    {!!rows.length&&<Grid title={t("Liste d’achats","Shopping list")} rows={rows} cols={[["name",product],["vendor",supplier],["qty",qty],["cost",cost,x=>n(x.cost,2)],["order",order,x=>dt(x.order)],["arrival",arrival,x=>dt(x.arrival)]]}/>}
    <Link to="/explainability" className="link">{t("Comprendre mes recommandations","Understand my recommendations")}</Link>
  </div>
}

export default function Budget(){
  const {t,nav}=useLocale()
  const [save,persist]=useState(false)
  return <Page title={nav[6]} sub={t("Préparez une liste d’achats adaptée à vos moyens.","Prepare a shopping list within your budget.")}>
    <DecisionForm path="optimization" label={t("Préparer ma liste d’achats","Prepare my shopping list")} extra={{persist:save}} render={r=><Allocation plan={r}/>}>
      <label className="grouped"><input type="checkbox" checked={save} onChange={e=>persist(e.target.checked)}/>{t("Enregistrer la liste","Save list")}</label>
    </DecisionForm>
    <Archive path="optimization" render={r=><Allocation plan={r}/>}/>
  </Page>
}
