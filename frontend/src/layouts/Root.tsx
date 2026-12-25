import { useEffect, useRef, useState } from "react"
import { NavLink, Outlet, useLocation, useNavigate, useOutletContext } from "react-router-dom"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { LayoutDashboard, Database, PackageMinus, Boxes, Truck, ChartSpline, Wallet, SlidersHorizontal,
  ScanSearch, Columns3, Bell, Settings2, PanelLeft, Search, Store, X, Globe, Sun, Moon, RefreshCw,LogOut } from "lucide-react"
import { useTheme } from "@/lib/theme"
import { useHealth } from "@/hooks/useHealth"
import { request,bindProfile,accountChanged } from "@/services/api"
import { Account } from "@/pages/Account"
import { Language,useLocale } from "@/lib/locale"
import { type Horizon, type Settings } from "@/lib/domain"
import { Drawer, Loading, Failure } from "@/components/Controls"

const paths:Record<number,string>={0:"/",1:"/data",2:"/stockouts",3:"/overstock",4:"/replenishment",5:"/forecasts",6:"/optimization",7:"/simulation",8:"/explainability",9:"/comparison",10:"/alerts",11:"/settings"}
const icons=[LayoutDashboard,Database,PackageMinus,Boxes,Truck,ChartSpline,Wallet,SlidersHorizontal,ScanSearch,Columns3,Bell,Settings2]
const groups=[[0],[1,2,3,4],[5,6,7],[8,9],[10,11]]
type Rules=Settings["defaults"]
type Profile={shop:Settings;original:Rules}
async function loadStore():Promise<Profile|null>{
  try{
    if(!(await request<{signed_in:boolean}>("/auth/session")).signed_in)return null
    const shop=await request<Settings>("/settings")
    if(!shop.authenticated||shop.demo)return null
    bindProfile(shop.profile)
    return {shop,original:shop.defaults}
  }catch(e){
    if((e as Error).message==="sign_in")return null
    throw e
  }
}
type Context={original:Rules;dense:boolean;setDense:(v:boolean)=>void;toggleLanguage:()=>void;shop:Settings;h:Horizon;setH:(h:Horizon)=>void;money:string}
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
  const {en,t,nav,groups:labels}=useLocale()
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
  const settings=useQuery({queryKey:["shop"],queryFn:loadStore,retry:false,refetchInterval:60000,refetchOnWindowFocus:"always"})
  const shop=settings.data?.shop
  const h=period??shop?.defaults.horizon??30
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
  const notification=useQuery({queryKey:["alerts"],enabled:!!shop,queryFn:()=>request<{rows:{
    id:number;alert_type:string;sku:string;name:string;is_resolved:boolean;created_at:string
  }[];has_more:boolean}>("/alerts?limit=50&details=true")})
  const needsSales=!!shop&&[2,3,4,5,6,7,8,9].some(i=>paths[i]===location.pathname)
  const progress=useQuery({queryKey:["onboarding"],enabled:needsSales,
    queryFn:()=>request<{ready:number}>("/onboarding")})
  const menu=t("Navigation","Navigation")
  const status=health.isPending?t("Vérification…","Checking…"):health.isSuccess?t("Connecté","Connected"):t("Hors ligne","Offline")
  const shopName=shop?.name
  const [logoutError,report]=useState(false)
  useEffect(()=>{
    if(settings.data===null&&location.pathname!=="/login")navigate("/login",{replace:true})
    if(shop&&location.pathname==="/login")navigate("/data",{replace:true})
  },[settings.data,shop,location.pathname,navigate])
  useEffect(()=>{
    const sync=(event:StorageEvent)=>{if(event.key==="sg-session-change")window.location.replace("/data")}
    const restore=(event:PageTransitionEvent)=>{if(event.persisted)window.location.reload()}
    window.addEventListener("storage",sync)
    window.addEventListener("pageshow",restore)
    return ()=>{window.removeEventListener("storage",sync);window.removeEventListener("pageshow",restore)}
  },[])
  async function logout(){
    try{
      await request("/auth/logout",{method:"POST",body:"{}"})
      qc.clear()
      accountChanged("/login")
    }catch{report(true)}
  }
  const controls=<><ThemeToggle/><button className="language" onClick={toggle} title={en?"Français":"English"}><Globe size={15}/>{en?"EN":"FR"}</button></>
  if(settings.isPending)return <Loading/>
  if(settings.isError&&!shop)return <Failure retry={settings.refetch}/>
  if(!shop)return <Account controls={controls}/>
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
      <div className="navfoot"><small>{shop.currency}</small></div>
    </aside>
    <main inert={mobile}><header>
      <button className="icon menu" aria-label={menu} onClick={()=>matchMedia("(max-width: 760px)").matches?setMobile(!mobile):setCompact(!compact)}><PanelLeft size={18}/></button>
      <Store size={17} className="dim"/><span className="store" title={shopName}>{shopName||"—"}</span>
      <button className="search" onClick={search} aria-label={t("Rechercher un produit","Search products")}><Search size={15}/><span>{t("Rechercher un produit","Search products")}</span><kbd>Ctrl K</kbd></button>
      <button className={"status "+(health.isSuccess?"green":"red")} onClick={()=>health.refetch()} aria-label={status} title={status+" · "+t("Vérifier","Check")}><i className="dot"/><span role="status">{status}</span></button>
      <button className="icon bell" title={nav[10]} aria-label={nav[10]} onClick={()=>setAlerts(true)}><Bell size={18}/>{notification.data?.rows.some(a=>!a.is_resolved)&&<i className="dot"/>}</button>
      {controls}
      <button className="icon logout" aria-label={t("Se déconnecter","Sign out")} title={t("Se déconnecter","Sign out")} onClick={logout}><LogOut size={17}/></button>
    </header>
    <article>{logoutError&&<div role="alert" className="notice">{t("Déconnexion impossible. Vérifiez votre connexion puis réessayez.","Could not sign out. Check your connection and try again.")}</div>}{settings.isPending?<Loading/>:!shop?<Failure retry={settings.refetch}/>:
      needsSales&&progress.isPending?<Loading/>:
      needsSales&&progress.isError?<Failure retry={progress.refetch}/>:
      needsSales&&!progress.data?.ready?<section className="page stack">
        <h1>{t("Préparons vos recommandations","Get ready for recommendations")}</h1>
        <p>{t("Ajoutez vos produits et au moins sept dates de vente par produit. Le comptage du stock doit correspondre à la dernière date de vente du magasin.","Add products and at least seven sales dates per product. Count stock as of your store’s latest sales date.")}</p>
        <div><NavLink className="btn primary" to="/data">{t("Importer mes données","Import my data")}</NavLink></div>
      </section>:<Outlet context={{shop,h,setH,dense,setDense,original:settings.data!.original,toggleLanguage:toggle,money:({MAD:"DH",EUR:"€",USD:"$",GBP:"£",CAD:"C$",XOF:"CFA",TND:"DT"} as Record<string,string>)[shop.currency]||shop.currency} satisfies Context}/>}</article>
    </main>
    {restored&&<div className="toast" role="status">{t("Connexion rétablie","Connection restored")}</div>}
    {alerts&&<Drawer title={nav[10]} close={()=>setAlerts(false)}>
      <div className="row"><small>{t("50 dernières alertes au maximum","Up to 50 recent alerts")}</small>
        <button aria-label={t("Actualiser","Refresh")} onClick={()=>notification.refetch()} className="icon"><RefreshCw size={16}/></button></div>
      <NavLink className="btn" to="/alerts" onClick={()=>setAlerts(false)}>{t("Ouvrir le journal","Open alert log")}</NavLink>
      {notification.isPending?<Loading/>:notification.isError?<Failure retry={notification.refetch}/>:!notification.data.rows.length?<p>{t("Aucune alerte enregistrée","No saved alerts")}</p>:
        notification.data.rows.map(a=><div className="row" key={a.id}><div><b>{({stockout:nav[2],overstock:nav[3],replenishment:nav[4]} as Record<string,string>)[a.alert_type]||t("Données","Data")}</b>
          <p>{a.name} · {a.created_at.slice(0,10)}</p></div>
          <span className={"tag "+(a.is_resolved?"green":"yellow")}>{a.is_resolved?t("Traitée","Resolved"):t("Ouverte","Open")}</span></div>)}
    </Drawer>}
  </div>
}
