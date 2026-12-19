import { RefreshCw } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useHealth } from "@/hooks/useHealth"

export function Diagnostic() {
  const health = useHealth()
  const connected = health.data?.status === "ok" && health.data.database === "connected"
  return <section className="space-y-3">
    <h1 className="font-semibold">StockGuard AI · Diagnostic local</h1>
    <p role="status">{health.isFetching ? "Vérification…" :
      connected && !health.error ? "FastAPI et MySQL connectés" : "Connexion indisponible"}</p>
    <Button disabled={health.isFetching} onClick={() => health.refetch()}>
      <RefreshCw size={16} /> Vérifier
    </Button>
  </section>
}
