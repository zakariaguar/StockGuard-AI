import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {DecisionForm} from "@/components/Planner"
import {Page,Panel,Grid,type Row} from "@/components/Business"

export default function Compare(){
  const {t,n,nav}=useLocale(),{money}=useStore()
  const names:Record<string,string>={P2:t("Approche classique","Standard approach"),P3:"StockGuard AI"}
  const fields:[string,string,number,string][]=[
    ["spent",t("Dépenses","Spend"),2,money],["empty",t("Produits en rupture","Products out of stock"),0,""],
    ["margin",t("Marge brute estimée","Estimated gross profit"),2,money],["qty",t("Unités commandées","Units ordered"),0,""]]
  function results(r:Row){
    const [a,b]=r.totals
    const gaps=r.gaps[a.origin][b.policy]
    return <div className="stack compare">
      <Panel title={t("Même budget, mêmes ventes prévues","Same budget, same projected sales")}>
        <div className="scroll"><table><thead><tr><th>{t("Indicateur","Measure")}</th><th>{names.P2}</th><th>{names.P3}</th><th>{t("Écart","Difference")}</th></tr></thead>
          <tbody>{fields.map(([k,label,d,u])=><tr key={k}><td>{label}</td><td>{n(a[k],d,u)}</td><td>{n(b[k],d,u)}</td><td>{n(gaps[k]?.delta,d,u,true)}</td></tr>)}</tbody>
        </table></div>
        <p>{t("L’approche classique suit les ventes récentes. Vos commandes en cours ne suffisent pas à reconstituer vos habitudes d’achat.","The standard approach follows recent sales. Open orders alone cannot establish your usual buying pattern.")}</p>
      </Panel>
      <Grid title={t("Achats par produit","Orders by product")} file="comparison" rows={r.rows}
        cols={[["sku",t("Référence produit","Product reference")],["policy",t("Méthode","Approach"),x=>names[x.policy]],["qty",t("Quantité","Quantity")],["spent",t("Dépenses","Spend")+" · "+money,x=>n(x.spent,2)]]}/>
    </div>
  }
  return <Page title={nav[9]} sub={t("Comparez deux façons de préparer vos achats.","Compare two ways to plan purchases.")}>
    <DecisionForm path="comparison" label={t("Comparer les achats","Compare orders")} extra={{policies:["P2","P3"]}} render={results}/>
  </Page>
}
