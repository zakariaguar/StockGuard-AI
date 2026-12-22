import {useQuery} from "@tanstack/react-query"
import {useLocale} from "@/lib/locale"
import {post,type Row} from "./Business"

type StockDay=Row & {daily_state:"empty"|"low"|"covered"}
export type Portfolio={
  summary:Row; rows:(Row & {sku:string})[]; paths:Record<string,StockDay[]>
  alerts_recorded:number; views:Record<string,string[]>
}

export function usePortfolio(path:string,body:Row){
  return useQuery({queryKey:["stock",path,body],staleTime:0,
    queryFn:({signal})=>post<Portfolio>("/"+path,body,signal)})
}

const marks={empty:["red","×"],low:["yellow","−"],covered:["green","+"]}
export function ProjectionCells({days,name,active}:{days:StockDay[];name:string;active?:number}){
  const {dt,n}=useLocale()
  return <span>{days.map((day,i)=>{
    const [color,mark]=marks[day.daily_state]
    return <i key={day.date} title={name+" · "+dt(day.date)+" · "+n(day.remaining,1)}
      data-active={i===active} className={color}>{mark}</i>
  })}</span>
}

export function DeliveryTrack({row,days}:{row:Row;days:StockDay[]}){
  const {dt}=useLocale()
  return <span className="track">{[row.origin,...days.map(day=>day.date)].map(date=>
    <i title={dt(date,true)} key={date} className={date===row.arrival?"green":date===row.order_date?"orange":
      date>row.order_date&&date<row.arrival?"blue":""}/>)}</span>
}
