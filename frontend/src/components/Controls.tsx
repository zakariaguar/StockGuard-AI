import { useEffect, useRef, type ReactNode } from "react"
import { RefreshCw, X } from "lucide-react"
import { useLocale } from "@/lib/locale"
import { horizons, type Horizon } from "@/lib/domain"
import { Button } from "./ui/button"

export function Period({value,change}:{value:Horizon;change:(v:Horizon)=>void}) {
  const {day,t}=useLocale()
  return <div className="segments" role="group" aria-label={t("Horizon","Horizon")}>
    {horizons.map(h=><button type="button" key={h} aria-pressed={value===h} onClick={()=>change(h)}>{h} {day}</button>)}
  </div>
}
export function Drawer({title,close,children}:{title:string;close:()=>void;children:ReactNode}) {
  const ref=useRef<HTMLDialogElement>(null)
  const {t}=useLocale()
  useEffect(()=>{const el=ref.current!; el.showModal(); return ()=>el.close()},[])
  return <dialog className="drawer" ref={ref} aria-label={title} onCancel={close}
    onClick={e=>{if(e.target===e.currentTarget && e.clientX<e.currentTarget.getBoundingClientRect().left)close()}}>
    <div className="stack"><div className="row"><h2>{title}</h2>
      <button onClick={close} className="icon" aria-label={t("Fermer","Close")}><X size={19}/></button></div>
      {children}</div>
  </dialog>
}
export function Loading() {
  const {t}=useLocale()
  return <div role="status" className="skeleton">{t("Chargement des données…","Loading data…")}</div>
}
export function Failure({retry}:{retry:()=>void}) {
  const {t,danger}=useLocale()
  return <div role="alert" className="notice wrap">{danger}<Button className="btn" onClick={retry}>
    <RefreshCw size={14}/>{t("Réessayer","Retry")}</Button></div>
}
