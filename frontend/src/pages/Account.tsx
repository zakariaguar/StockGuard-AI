import {useState,type FormEvent,type ReactNode} from "react"
import {ArrowRight,Eye,EyeOff,Store} from "lucide-react"
import {useLocale} from "@/lib/locale"
import {request,accountChanged} from "@/services/api"

export function Account({controls}:{controls:ReactNode}){
  const {t}=useLocale()
  const [join,setJoin]=useState(false),[created,done]=useState(false)
  const [email,change]=useState(""),[visible,show]=useState(false)
  const [busy,wait]=useState(false),[error,report]=useState("")
  const password=t("Mot de passe","Password")
  const errors:Record<string,string>={
    invalid_login:t("Adresse e-mail ou mot de passe incorrect.","Incorrect email or password."),
    account_unavailable:t("Cette adresse est déjà utilisée. Essayez de vous connecter.","This address is already in use. Try signing in."),
    wait_before_retry:t("Trop de tentatives. Réessayez dans 15 minutes.","Too many attempts. Try again in 15 minutes."),
    password_check:t("Les deux mots de passe doivent correspondre et comporter au moins 12 caractères.","Use matching passwords of at least 12 characters."),
    validation:t("Vérifiez votre adresse e-mail et les champs obligatoires.","Check your email address and the required fields."),
    invalid_name:t("Complétez votre nom et celui du magasin.","Enter your name and your store name.")
  }
  function mode(next:boolean){
    setJoin(next);report("");show(false);done(false)
  }
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    if(busy)return
    const data=Object.fromEntries(new FormData(event.currentTarget))
    if(join&&data.password!==data.confirmation){report("password_check");return}
    wait(true);report("")
    try{
      await request(join?"/auth/register":"/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)})
      if(join){mode(false);done(true)}
      else accountChanged("/data")
    }catch(e){report((e as Error).message)}finally{wait(false)}
  }
  return <div className="account">
    <div className="row wrap"><div className="grouped"><img width={32} src="/mark.svg" alt=""/><b>StockGuard <span className="orange">AI</span></b></div>
      <div className="grouped">{controls}</div></div>
    <div className="access">
      <div className="pitch">
        <Store size={34} className="orange"/>
        <h1>{t("Le bon stock,","The right stock,")}<br/><span className="orange">{t("au bon moment.","at the right time.")}</span></h1>
        <p>{t("Repérez les produits qui vont manquer et préparez vos commandes selon votre budget.","See what’s running low and plan orders that fit your budget.")}</p>
      </div>
      <form className="panel stack" onSubmit={submit}>
        <h2>{join?t("Créer mon magasin","Create my store"):t("Connexion","Sign in")}</h2>
        {created&&<p role="status" className="green">{t("Votre magasin est créé. Connectez-vous pour commencer.","Your store is ready. Sign in to get started.")}</p>}
        {join&&<label>{t("Nom complet","Full name")}<input required className="btn" name="full_name" autoComplete="name" maxLength={150}/></label>}
        <label>{t("Adresse e-mail","Email address")}<input className="btn" type="email" required name="email" autoComplete="username" maxLength={254} value={email} onChange={e=>change(e.target.value)}/></label>
        {join&&<div className="account-store">
          <label>{t("Nom du magasin","Store name")}<input required className="btn" name="store_name" maxLength={150} autoComplete="organization"/></label>
          <label>{t("Devise","Currency")}<select name="currency">{Object.entries({MAD:"DH",EUR:"€",USD:"$",GBP:"£",CAD:"C$",XOF:"CFA",TND:"DT"}).map(([code,symbol])=><option key={code} value={code}>{code} · {symbol}</option>)}</select></label>
        </div>}
        <div key={String(join)} className="pass"><label>{password}<input className="btn" name="password" autoComplete={join?"new-password":"current-password"} minLength={join?12:1} required maxLength={256} type={visible?"text":"password"}/></label>
          <button type="button" className="icon" aria-label={visible?t("Masquer le mot de passe","Hide password"):t("Afficher le mot de passe","Show password")} onClick={()=>show(!visible)}>{visible?<EyeOff size={18}/>:<Eye size={18}/>}</button></div>
        {join&&<label>{t("Confirmer le mot de passe","Confirm password")}<input required name="confirmation" minLength={12} maxLength={256} autoComplete="new-password" className="btn" type={visible?"text":"password"}/><small>{t("12 caractères minimum","At least 12 characters")}</small></label>}
        {error&&<div role="alert" className="notice">{errors[error]||t("Impossible de continuer. Vérifiez votre connexion puis réessayez.","Unable to continue. Check your connection and try again.")}</div>}
        <button className="btn primary" disabled={busy} type="submit">{busy?t("Veuillez patienter…","Please wait…"):join?t("Créer mon compte","Create account"):t("Se connecter","Sign in")}<ArrowRight size={16}/></button>
        <button type="button" className="link" disabled={busy} onClick={()=>mode(!join)}>{join?t("Déjà inscrit ? Se connecter","Already registered? Sign in"):t("Nouveau ici ? Créer un compte","New here? Create an account")}</button>
      </form>
    </div>
  </div>
}
