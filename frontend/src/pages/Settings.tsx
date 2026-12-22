import {useState} from "react"
import {useMutation} from "@tanstack/react-query"
import {Save,Store} from "lucide-react"
import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {useTheme} from "@/lib/theme"
import {Period} from "@/components/Controls"
import {Page,Panel,Field,Facts,Numeric,Problem,post} from "@/components/Business"

export default function Settings(){
  const {t,nav,en,day,n,demo}=useLocale(),{theme,toggleTheme}=useTheme()
  const {shop,h,apply,toggleLanguage,dense,setDense,original}=useStore()
  const [draft,set]=useState({...shop.defaults,horizon:h})
  const [stored,saved]=useState(false)
  const save=useMutation({mutationFn:()=>post<typeof draft>("/settings/validate",draft),onSuccess:r=>saved(apply(r))})
  const edit=(next:typeof draft)=>{save.reset();set(next)}
  const field=(k:Exclude<keyof typeof draft,"weights"|"horizon">,label:string,min:number,max:number,step=1)=>
    <Numeric label={label} value={draft[k]} change={v=>edit({...draft,[k]:v})} min={min} max={max} step={step}/>
  return <Page period={false} title={nav[11]} sub={t("Magasin actif et préférences du navigateur","Active store and browser preferences")}>
    <div className="workbench preferences">
      <div className="stack">
        <Panel title={t("Magasin","Store")} tools={<Store className="orange" size={18}/>}>
          <b>{shop.demo?demo:shop.name}</b>
          <Facts items={[[t("Devise","Currency"),shop.currency],[t("Fuseau","Time zone"),shop.timezone],[t("Couverture","Cover"),n(shop.default_overstock_days,0,day)]]}/>
          <p>{shop.demo?t("Ventes UCI observées. Stocks, coûts et délais simulés. Les imports personnels vont dans un magasin séparé.","Observed UCI sales. Simulated stock, costs and lead times. Personal imports use a separate store."):t("Données du magasin actif uniquement.","Active store data only.")}</p>
        </Panel>
        <Panel title={t("Affichage","Appearance")}>
          <Field label={t("Langue","Language")}><select value={en?"en":"fr"} onChange={toggleLanguage}><option value="fr">Français</option><option value="en">English</option></select></Field>
          <Field label={t("Thème","Theme")}><select value={theme} onChange={()=>toggleTheme()}><option value="dark">{t("Sombre","Dark")}</option><option value="light">{t("Clair","Light")}</option></select></Field>
          <label className="grouped"><input type="checkbox" checked={dense} onChange={e=>setDense(e.target.checked)}/>{t("Tableaux compacts","Compact tables")}</label>
        </Panel>
      </div>
      <form className="stack" onSubmit={e=>{e.preventDefault();save.mutate()}}>
        <fieldset className="stack" disabled={save.isPending}>
          <Panel title={t("Horizon par défaut","Default horizon")} tools={<Period value={draft.horizon} change={horizon=>edit({...draft,horizon})}/>}>
            <div className="pair">
              {field("review",t("Intervalle de revue (jours)","Review interval (days)"),1,30)}
              {field("wape",t("Avertissement WAPE (%)","WAPE warning (%)"),1,1000)}
            </div>
          </Panel>
          <div className="pair">
            <Panel title={nav[2]}>
              {field("critical",t("Critique (jours)","Critical (days)"),0,30)}
              {field("warning",t("Vigilance (jours)","Warning (days)"),0,90)}
            </Panel>
            <Panel title={nav[3]}>
              {field("cover",t("Couverture (0 = magasin)","Cover (0 = store)"),0,3650)}
              <div className="pair">{field("high",t("Ratio élevé","High ratio"),1,20,.01)}{field("severe",t("Ratio critique","Critical ratio"),1,20,.01)}</div>
            </Panel>
          </div>
          <Panel title={t("Objectifs équilibrés · D","Balanced objectives · D")}>
            <div className="triple">{[t("Marge","Margin"),"Service",t("Priorité","Priority")].map((s,i)=>
              <Numeric key={i} label={s+" %"} value={draft.weights[i]} max={100} change={v=>edit({...draft,weights:draft.weights.map((x,j)=>i===j?v:x)})}/>)}</div>
            <small>{t("Total requis de 100 %. Les seuils concernent le tableau de bord et F2 à F5. F6 à F9 conservent leurs règles de stock standard.","Total must be 100%. Thresholds apply to the dashboard and F2–F5. F6–F9 use standard stock rules.")}</small>
          </Panel>
          <div className="row wrap"><button className="btn" type="button" onClick={()=>edit(original)}>{t("Valeurs par défaut","Load defaults")}</button>
            <button className="btn primary" type="submit"><Save size={16}/>{save.isPending?t("Validation…","Validating…"):t("Valider et appliquer","Validate and apply")}</button></div>
        </fieldset>
        <Problem error={save.error}/>
        {save.isSuccess&&<small role="status" className="green">{stored?t("Enregistré dans ce navigateur pour ce magasin.","Saved in this browser for this store."):t("Stockage local indisponible. Actif jusqu’au rechargement.","Storage unavailable. Active until reload.")}</small>}
      </form>
    </div>
  </Page>
}
