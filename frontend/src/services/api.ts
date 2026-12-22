const base = "/api/v1"

// The only alternate scope is a fixed test workspace authorised by the server.
// Keep the selection tab-local so another tab cannot redirect an ongoing upload.
function initialScope(){
  try{return sessionStorage.getItem("sg-import-workspace")==="local"}catch{return false}
}
let local=initialScope()
export function selectWorkspace(value:boolean){
  local=value
  try{
    if(value)sessionStorage.setItem("sg-import-workspace","local")
    else sessionStorage.removeItem("sg-import-workspace")
  }catch{/* keep the selection in memory */}
}

export async function request<T>(path:string,init:RequestInit={},personal=local):Promise<T>{
  const headers=new Headers(init.headers)
  if(personal)headers.set("X-StockGuard-Workspace","local")
  const response=await fetch(base+path,{...init,headers,credentials:"omit"})
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(body?.error?.code ?? "HTTP " + response.status)
  }
  return response.json()
}

export interface Health {
  status: "ok"
  database: "connected"
  local_only: true
}

export async function getHealth(signal: AbortSignal): Promise<Health> {
  const data = await request<Partial<Health> | null>("/health", {
    cache: "no-store",
    signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
  })
  if (data?.status !== "ok" || data.database !== "connected" || data.local_only !== true) {
    throw new Error("invalid_health_response")
  }
  return { status: data.status, database: data.database, local_only: data.local_only }
}
