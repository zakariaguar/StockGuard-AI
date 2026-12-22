import { useEffect, useRef, useState } from "react"
import { NavLink, Outlet, useLocation, useNavigate, useOutletContext } from "react-router-dom"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { LayoutDashboard, Database, PackageMinus, Boxes, Truck, ChartSpline, Wallet, SlidersHorizontal,
  ScanSearch, Columns3, Bell, Settings2, PanelLeft, Search, Store, X, Globe, Sun, Moon, RefreshCw } from "lucide-react"
import { useTheme } from "@/lib/theme"
import { useHealth } from "@/hooks/useHealth"
import { request,selectWorkspace } from "@/services/api"
import { Language,useLocale } from "@/lib/locale"
import { type Horizon, type Settings } from "@/lib/domain"
import { Drawer, Loading, Failure } from "@/components/Controls"

const paths:Record<number,string>={0:"/",1:"/data",2:"/stockouts",3:"/overstock",4:"/replenishment",5:"/forecasts",6:"/optimization",7:"/simulation",8:"/explainability",9:"/comparison",10:"/alerts",11:"/settings"}
const icons=[LayoutDashboard,Database,PackageMinus,Boxes,Truck,ChartSpline,Wallet,SlidersHorizontal,ScanSearch,Columns3,Bell,Settings2]
const groups=[[0],[1,2,3,4],[5,6,7],[8,9],[10,11]]
type Rules=Settings["defaults"]
type Profile={shop:Settings;original:Rules}
async function loadStore():Promise<Profile>{
  const shop=await request<Settings>("/settings").catch(error=>{
    if(!["workspace_unavailable","invalid_workspace"].includes(error.message))throw error
    selectWorkspace(false)
    window.location.replace("/data")
    throw error
  })
  const original=shop.defaults
  try{
    const raw=shop.profile&&localStorage.getItem("sg-rules-"+shop.profile)
    if(raw)shop.defaults=await request<Rules>("/settings/validate",{method:"POST",headers:{"Content-Type":"application/json"},body:raw})
  }catch{ /* Inaccessible or stale preferences cannot override server defaults. */ }
  return {shop,original}
}
type Context={original:Rules;apply:(r:Rules)=>boolean;dense:boolean;setDense:(v:boolean)=>void;toggleLanguage:()=>void;shop:Settings;h:Horizon;setH:(h:Horizon)=>void;money:string}
export const useStore=()=>useOutletContext<Context>()

export function Root(){
  const [en,setEn]=useState(document.documentElement.lang==="en")
  useEffect(()=>{
    document.documentElement.lang=en?"en":"fr"
    try { localStorage.setItem("sg-language",document.documentElement.lang) }
    catch { /* Keep the language in memory for this session. */ }
  },[en])
  return <Language.Provider value={en}><Shell toggle={()=>setEn(!en)}/></Language.Provider>
}

function ThemeToggle(){
  const {theme,toggleTheme}=useTheme()
  const {t}=useLocale()
  const dark=theme==="dark"
  const label=dark?t("Passer au mode clair","Switch to light mode"):t("Passer au mode sombre","Switch to dark mode")
  const Icon=dark?Sun:Moon
  return <button type="button" className="icon theme-toggle" title={label} aria-label={label} onClick={toggleTheme}>
    <Icon size={18} aria-hidden="true"/>
  </button>
}

function Shell({toggle}:{toggle:()=>void}){
  const {en,t,unit,nav,groups:labels,demo}=useLocale()
  const [compact,setCompact]=useState(false)
  const [mobile,setMobile]=useState(false)
  const [alerts,setAlerts]=useState(false)
  const [period,setH]=useState<Horizon>()
  const [dense,change]=useState(()=>{try{return localStorage.getItem("sg-density")==="compact"}catch{return false}})
  function setDense(v:boolean){
    change(v)
    try{localStorage.setItem("sg-density",v?"compact":"standard")}catch{/* memory only */}
  }
  const health=useHealth()
  const qc=useQueryClient()
  const offline=useRef(false)
  const [restored,notify]=useState(false)
  useEffect(()=>{
    if(health.isError){offline.current=true;notify(false)}
    if(health.isSuccess&&offline.current){
      offline.current=false
      notify(true)
      const timer=setTimeout(()=>notify(false),3500)
      return ()=>clearTimeout(timer)
    }
  },[health.isError,health.isSuccess])
  const settings=useQuery({queryKey:["shop"],queryFn:loadStore})
  const shop=settings.data?.shop
  const h=period??shop?.defaults.horizon??30
  function apply(defaults:Rules){
    qc.setQueryData<Profile>(["shop"],p=>p&&({...p,shop:{...p.shop,defaults}}))
    setH(defaults.horizon)
    if(!shop?.profile)return false
    try{
      localStorage.setItem("sg-rules-"+shop.profile,JSON.stringify(defaults))
      return true
    }catch{return false}
  }
  const navigate=useNavigate()
  const location=useLocation()
  const search=()=>{
    const input=document.getElementById("product-search")
    if(input)input.focus()
    else navigate("/#inventory")
  }
  useEffect(()=>{
    const key=(e:KeyboardEvent)=>{
      if(e.key==="Escape")setMobile(false)
      if(!mobile&&(e.ctrlKey||e.metaKey)&&e.key==="k"&&!document.querySelector("dialog[open]")){
        e.preventDefault();search()
      }
    }
    window.addEventListener("keydown",key)
    return ()=>window.removeEventListener("keydown",key)
  },[location.pathname,mobile])
  useEffect(()=>{if(health.isSuccess)qc.invalidateQueries({predicate:q=>q.state.status==="error"})},[health.isSuccess,qc])
  useEffect(()=>{setMobile(false);window.scrollTo(0,0)},[location.pathname])
  useEffect(()=>{
    if(!mobile)return
    const media=matchMedia("(max-width: 760px)")
    const hide=()=>setMobile(false)
    media.addEventListener("change",hide)
    document.querySelector<HTMLButtonElement>(".mobileOnly")?.focus()
    return ()=>media.removeEventListener("change",hide)
  },[mobile])
  const notification=useQuery({queryKey:["alerts"],enabled:alerts||!!shop,queryFn:()=>request<{rows:{
    id:number;alert_type:string;product_id:number;is_resolved:boolean;created_at:string
  }[];has_more:boolean}>("/alerts?limit=50")})
  const menu=t("Navigation","Navigation")
  const status=health.isPending?t("Vérification…","Checking…"):health.isSuccess?t("Connecté","Connected"):t("Hors ligne","Offline")
  const shopName=shop?.demo && shop.name==="Magasin de démonstration StockGuard"?t("Magasin démo UCI","UCI demo store"):shop?.import_workspace?t("Mon magasin","My store"):shop?.name
  return <div className={"shell"+(dense?" dense":"")+(compact?" compact":"")+(mobile?" mobile":"")}>
    {mobile&&<button className="backdrop" aria-label={t("Fermer","Close")} onClick={()=>setMobile(false)}/>}
    <aside>
      <div className="brand"><img src="/mark.svg" alt="StockGuard AI"/><span aria-hidden>StockGuard <strong className="orange">AI</strong></span>
        <button className="icon mobileOnly" aria-label={t("Fermer","Close")} onClick={()=>setMobile(false)}><X size={18}/></button></div>
      <nav aria-label={menu}>{groups.map((ids,g)=><div key={g}>
        <div className="navgroup eyebrow">{labels[g]}</div>
        {ids.map(id=>{
          const Icon=icons[id]
          const content=<><Icon size={17} strokeWidth={1.75}/><span>{nav[id]}</span></>
          return <NavLink key={id} onClick={()=>setMobile(false)} to={paths[id]!} end title={nav[id]} aria-label={nav[id]} className="item">{content}</NavLink>
        })}
      </div>)}</nav>
      <div className="navfoot">
        {shop?.demo&&<><hr/><small>{demo}</small></>}</div>
    </aside>
    <main inert={mobile}><header>
      <button className="icon menu" aria-label={menu} onClick={()=>matchMedia("(max-width: 760px)").matches?setMobile(!mobile):setCompact(!compact)}><PanelLeft size={18}/></button>
      <Store size={17} className="dim"/><span className="store" title={shopName}>{shopName||"—"}</span>
      <button className="search" onClick={search} aria-label={t("Rechercher un produit","Search products")}><Search size={15}/><span>{t("Rechercher un produit","Search products")}</span><kbd>Ctrl K</kbd></button>
      <button className={"status "+(health.isSuccess?"green":"red")} onClick={()=>health.refetch()} aria-label={status} title={status+" · "+t("Vérifier","Check")}><i className="dot"/><span role="status">{status}</span></button>
      <button className="icon bell" title={nav[10]} aria-label={nav[10]} onClick={()=>setAlerts(true)}><Bell size={18}/>{notification.data?.rows.some(a=>!a.is_resolved)&&<i className="dot"/>}</button>
      <ThemeToggle/>
      <button className="language" onClick={toggle} title={en?"Français":"English"}><Globe size={15}/>{en?"EN":"FR"}</button>
    </header>
    <article>{settings.isPending?<Loading/>:!shop?<Failure retry={settings.refetch}/>:<Outlet context={{shop,h,setH,dense,setDense,apply,original:settings.data!.original,toggleLanguage:toggle,money:shop.demo?unit:shop.currency} satisfies Context}/>}</article>
    </main>
    {restored&&<div className="toast" role="status">{t("Connexion rétablie","Connection restored")}</div>}
    {alerts&&<Drawer title={nav[10]} close={()=>setAlerts(false)}>
      <div className="row"><small>{t("50 dernières alertes au maximum","Up to 50 recent alerts")}</small>
        <button aria-label={t("Actualiser","Refresh")} onClick={()=>notification.refetch()} className="icon"><RefreshCw size={16}/></button></div>
      <NavLink className="btn" to="/alerts" onClick={()=>setAlerts(false)}>{t("Ouvrir le journal","Open alert log")}</NavLink>
      {notification.isPending?<Loading/>:notification.isError?<Failure retry={notification.refetch}/>:!notification.data.rows.length?<p>{t("Aucune alerte enregistrée","No saved alerts")}</p>:
        notification.data.rows.map(a=><div className="row" key={a.id}><div><b>{({stockout:nav[2],overstock:nav[3],replenishment:nav[4]} as Record<string,string>)[a.alert_type]||t("Données","Data")}</b>
          <p>#{a.product_id} · {a.created_at.slice(0,10)}</p></div>
          <span className={"tag "+(a.is_resolved?"green":"yellow")}>{a.is_resolved?t("Traitée","Resolved"):t("Ouverte","Open")}</span></div>)}
    </Drawer>}
  </div>
}
