import type { Dashboard } from "@/lib/domain"
import { useLocale } from "@/lib/locale"

export default function Health({data,select,active}:{data:Dashboard;select:(i:number)=>void;active:number}){
  const {t,n}=useLocale()
  const m=data.metrics
  const groups=[t("Risque normal","Normal risk"),t("Rupture possible","Stockout risk"),t("Surstock","Overstock"),t("Sous le seuil","Below safety")]
  const values=[m.normal,m.at_risk,m.excess_count,m.below_safety]
  const colors=["var(--chart-green)","var(--chart-orange)","var(--blue)","var(--chart-amber)"]
  const count=data.valid.length
  return <section className="panel minor health"><div className="row"><h2>{t("Santé du stock","Inventory health")}</h2>
    <span className="eyebrow">{t("Produits","Products")}</span></div>
    <div className="rings">
      <svg viewBox="0 0 178 178" aria-hidden>
        {values.map((value,i)=><g key={i} transform="rotate(135 89 89)" opacity={active<0||i===active?1:.4}>
          <circle cx="89" cy="89" r={81-i*11} fill="none" stroke="var(--ring-track)" strokeWidth="7" pathLength="100" strokeDasharray="75 100"/>
          {value!=null&&count>0&&<circle cx="89" cy="89" r={81-i*11} fill="none" stroke={colors[i]} strokeWidth="7" pathLength="100" strokeDasharray={75*value/count+" 100"}/>}
        </g>)}
        <text x="89" y="96" fill="currentColor" fontSize="28" fontWeight="630" textAnchor="middle">{n(count)}</text>
        <text x="89" y="115" fill="var(--secondary)" fontSize="12" textAnchor="middle">{t("évalués","assessed")}</text>
        {Array.from({length:33},(_,i)=><path key={i} transform={"rotate("+(i*8.4375-135)+" 89 89)"} d="M89 0v3" stroke="var(--ring-tick)"/>)}
      </svg>
      <div>{groups.map((name,i)=><button key={i} onClick={()=>select(i)} aria-pressed={i===active}>
        <i className="dot" style={{color:colors[i]}}/>{name}<b>{n(values[i])}</b></button>)}</div>
    </div>
    <p className="small">{t("Indicateurs non exclusifs · Cliquer pour filtrer","Overlapping indicators · Click to filter")}</p>
  </section>
}
