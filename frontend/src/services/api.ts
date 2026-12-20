const base = "/api/v1"

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(base + path, { ...init, credentials: "omit" })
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
