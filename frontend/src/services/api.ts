const base="/api/v1"
let profile=""
export function bindProfile(value:string){profile=value}

export function accountChanged(path:string){
  try{localStorage.setItem("sg-session-change",String(Date.now()))}catch{/* other tabs recheck on focus */}
  window.location.replace(path)
}

export async function request<T>(path:string,init:RequestInit={}):Promise<T>{
  const headers=new Headers(init.headers)
  headers.set("X-StockGuard-Request","1")
  if(profile)headers.set("X-StockGuard-Profile",profile)
  const response=await fetch(base+path,{...init,headers,credentials:"same-origin",cache:"no-store"})
  if(!response.ok){
    if(response.status===401&&profile&&!path.startsWith("/auth/"))window.location.replace("/login")
    const body=await response.json().catch(()=>null)
    throw new Error(body?.error?.code??"unavailable")
  }
  return response.json()
}

export interface Health {status:"ok";database:"connected";local_only:boolean}
export async function getHealth(signal:AbortSignal):Promise<Health>{
  const data=await request<Health>("/health",{signal:AbortSignal.any([signal,AbortSignal.timeout(5000)])})
  if(data?.status!=="ok"||data.database!=="connected"||typeof data.local_only!=="boolean")
    throw new Error("invalid_health_response")
  return data
}
