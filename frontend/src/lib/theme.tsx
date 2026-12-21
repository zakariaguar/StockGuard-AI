import { createContext, useContext, useState, type ReactNode } from "react"

type Theme = "light" | "dark"

// ECharts needs resolved colour values, including inside SVG gradients.
// Read the same custom properties as the DOM once per switch.
function readPalette() {
  const css = getComputedStyle(document.documentElement)
  const token = (name: string) => css.getPropertyValue("--" + name).trim()
  return {
    text: token("text"), secondary: token("secondary"), blue: token("blue"),
    orange: token("chart-orange"), amber: token("chart-amber"), green: token("chart-green"),
    grid: token("chart-grid"), label: token("chart-label"), track: token("chart-track"),
    budget: token("chart-budget"), tooltip: token("chart-tooltip"), frame: token("chart-frame"),
    forecast: token("chart-forecast"), boundary: token("chart-boundary"),
    salesFill: token("area-sales"), demandFill: token("area-demand"),
  }
}

export type Palette = ReturnType<typeof readPalette>
type ThemeState = { theme: Theme; colors: Palette }
const ThemeContext = createContext<(ThemeState & { toggleTheme: () => void }) | null>(null)

export function ThemeProvider({ children }: { children: ReactNode }) {
  const root = document.documentElement
  const [state, setState] = useState<ThemeState>(() => ({
    theme: root.dataset.theme === "light" ? "light" : "dark",
    colors: readPalette(),
  }))

  function toggleTheme() {
    const theme = state.theme === "light" ? "dark" : "light"
    root.dataset.theme = theme
    setState({ theme, colors: readPalette() })
    try {
      localStorage.setItem("sg-theme", theme)
    } catch {
      // The current tab still works when persistent storage is blocked.
    }
  }

  return <ThemeContext.Provider value={{ ...state, toggleTheme }}>{children}</ThemeContext.Provider>
}

export function useTheme() {
  const context = useContext(ThemeContext)
  if (!context) throw new Error("ThemeProvider is missing")
  return context
}
