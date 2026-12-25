import { createRoot } from "react-dom/client"
import { createBrowserRouter, RouterProvider, Navigate } from "react-router-dom"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { lazy, Suspense } from "react"
import { Root } from "@/layouts/Root"
import { Loading } from "@/components/Controls"
import { ThemeProvider } from "@/lib/theme"
import "./index.css"

const Dashboard=lazy(()=>import("./pages/Dashboard"))
const Studio=lazy(()=>import("./pages/Studio"))
const client=new QueryClient({defaultOptions:{queries:{
  staleTime:60000, retry:1, refetchOnWindowFocus:false, networkMode:"always"
}}})
function PageError(){
  const en=document.documentElement.lang==="en"
  return <main className="page stack" role="alert">
    <h1>StockGuard AI</h1>
    <p>{en?"This page could not load. Check your connection and try again.":"Cette page n’a pas pu se charger. Vérifiez votre connexion et réessayez."}</p>
    <div><button className="btn primary" onClick={()=>window.location.reload()}>{en?"Try again":"Réessayer"}</button></div>
  </main>
}
const router=createBrowserRouter([{path:"/",element:<Root/>,errorElement:<PageError/>,children:[
  {path:"login",element:<Loading/>},
  {index:true,element:<Suspense fallback={<Loading/>}><Dashboard/></Suspense>},
  {path:"simulation",element:<Suspense fallback={<Loading/>}><Studio/></Suspense>},
  {path:"data",lazy:async()=>({Component:(await import("./pages/Catalogue")).default})},
  {path:"forecasts",lazy:async()=>({Component:(await import("./pages/Forecasts")).default})},
  {path:"stockouts",lazy:async()=>({Component:(await import("./pages/Stockouts")).default})},
  {path:"overstock",lazy:async()=>({Component:(await import("./pages/Overstock")).default})},
  {path:"replenishment",lazy:async()=>({Component:(await import("./pages/Replenishment")).default})},
  {path:"optimization",lazy:async()=>({Component:(await import("./pages/Budget")).default})},
  {path:"explainability",lazy:async()=>({Component:(await import("./pages/Explain")).default})},
  {path:"comparison",lazy:async()=>({Component:(await import("./pages/Compare")).default})},
  {path:"alerts",lazy:async()=>({Component:(await import("./pages/Alerts")).default})},
  {path:"settings",lazy:async()=>({Component:(await import("./pages/Settings")).default})},
  {path:"*",element:<Navigate to="/" replace/>}
]}])
createRoot(document.getElementById("root")!).render(
  <ThemeProvider>
    <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>
  </ThemeProvider>
)
