// Resolve the saved preference before first paint. The default is always dark.
      try {
        if (localStorage.getItem("sg-theme") === "light") document.documentElement.dataset.theme = "light"
        if (localStorage.getItem("sg-language") === "en") document.documentElement.lang = "en"
      } catch { /* Storage may be disabled. */ }
