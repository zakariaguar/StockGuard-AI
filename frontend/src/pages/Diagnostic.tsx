import { RefreshCw } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useHealth } from "@/hooks/useHealth"

export function Diagnostic() {
  const health = useHealth()
  const message = health.isPending ? "Vérification…"
    : health.isSuccess ? "FastAPI et MySQL connectés"
    : health.error.message === "database_error" ? "MySQL indisponible"
    : health.error.message === "invalid_health_response" ? "Réponse de diagnostic invalide"
    : "Connexion indisponible"

  return <section className="space-y-3">
    <h1 className="font-semibold">StockGuard AI · Diagnostic local</h1>
    <p role="status">{message}</p>
    <Button disabled={health.isFetching} onClick={() => health.refetch()}>
      <RefreshCw size={16} /> Vérifier
    </Button>
  </section>
}
