import {useStore} from "@/layouts/Root"
import {useLocale} from "@/lib/locale"
import {useTheme} from "@/lib/theme"
import {Page,Panel,Facts} from "@/components/Business"
import {Period} from "@/components/Controls"

export default function Settings(){
  const {t,en,nav}=useLocale(),{theme,toggleTheme}=useTheme()
  const {shop,money,h,setH,toggleLanguage,dense,setDense}=useStore()
  return <Page title={nav[11]} period={false}>
    <Panel title={shop.name}>
      <Facts items={[[t("Devise","Currency"),shop.currency+" · "+money]]}/>
      <p>{t("Importez vos montants dans cette devise. Aucune conversion automatique.","Import amounts in this currency. There is no automatic conversion.")}</p>
    </Panel>
    <Panel title={t("Affichage","Display")}>
      <div className="row wrap">{t("Langue","Language")}<button className="btn" onClick={toggleLanguage}>{en?"Français":"English"}</button></div>
      <div className="row wrap">{t("Thème","Theme")}<button className="btn" onClick={toggleTheme}>{theme==="dark"?t("Passer au mode clair","Switch to light mode"):t("Passer au mode sombre","Switch to dark mode")}</button></div>
      <label className="grouped"><input type="checkbox" checked={dense} onChange={e=>setDense(e.target.checked)}/>{t("Tableaux compacts","Compact tables")}</label>
      <div className="row wrap">{t("Période affichée","Displayed period")}<Period value={h} change={setH}/></div>
    </Panel>
  </Page>
}
