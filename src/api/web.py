"""Single-origin entrypoint for the built merchant application."""
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.main import app
from src.utils.config import PROJECT_ROOT

dist = Path(PROJECT_ROOT) / "frontend" / "dist"
app.mount("/assets", StaticFiles(directory=dist / "assets"))


def asset(name):
    def serve():
        return FileResponse(dist / name)
    return serve


for name in ("favicon.svg", "mark.svg", "preferences.js"):
    app.add_api_route("/"+name, asset(name), methods=["GET"], include_in_schema=False)

for route in ("", "login", "data", "stockouts", "overstock", "replenishment", "forecasts", "optimization",
              "simulation", "explainability", "comparison", "alerts", "settings"):
    app.add_api_route("/"+route, asset("index.html"), methods=["GET"], include_in_schema=False)
