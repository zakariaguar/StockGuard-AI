import { useQuery } from "@tanstack/react-query"
import { request, type Health } from "@/services/api"

export function useHealth() {
  return useQuery({
    queryKey: ["local", "health"],
    queryFn: ({ signal }) => request<Health>("/health", { signal }),
    retry: false,
    refetchOnWindowFocus: false,
  })
}
