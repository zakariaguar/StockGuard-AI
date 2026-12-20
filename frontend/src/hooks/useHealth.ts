import { useQuery } from "@tanstack/react-query"
import { getHealth } from "@/services/api"

export function useHealth() {
  return useQuery({
    queryKey: ["local", "health"],
    queryFn: ({ signal }) => getHealth(signal),
    // Localhost remains reachable even when the OS reports no internet access.
    networkMode: "always",
    retry: false,
    refetchInterval: query => query.state.status === "error" ? 5000 : 30000,
    refetchOnWindowFocus: "always",
    refetchOnReconnect: "always",
  })
}
