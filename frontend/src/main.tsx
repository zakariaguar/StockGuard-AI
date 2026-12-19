import { createRoot } from "react-dom/client"
import { createBrowserRouter, RouterProvider } from "react-router-dom"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { Root } from "@/layouts/Root"
import { Diagnostic } from "@/pages/Diagnostic"
import "./index.css"

const client = new QueryClient()
const router = createBrowserRouter([{
  path: "/",
  element: <Root />,
  children: [{ index: true, element: <Diagnostic /> }],
}])

createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}><RouterProvider router={router} /></QueryClientProvider>
)
