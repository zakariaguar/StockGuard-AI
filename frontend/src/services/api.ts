const base = "http://127.0.0.1:8000/api/v1"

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
