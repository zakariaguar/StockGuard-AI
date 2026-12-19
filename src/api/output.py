"""Encode scientific results without exposing machine-local model paths."""
from dataclasses import fields, is_dataclass
from datetime import date
from decimal import Decimal
import math

import numpy as np
import pandas as pd
from fastapi.responses import JSONResponse, Response


def clean(x):
    if isinstance(x, pd.DataFrame):
        return clean(x.to_dict("records"))
    if is_dataclass(x):
        return {f.name: clean(getattr(x, f.name)) for f in fields(x) if f.name != "model_artifact_path"}
    if isinstance(x, dict):
        return {str(k): clean(v) for k,v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [clean(v) for v in x]
    if x is pd.NA or x is pd.NaT:
        return None
    if isinstance(x, np.generic):
        return clean(x.item())
    if isinstance(x, date):
        return x.isoformat()
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def output(data, format="json", section="rows"):
    obj = clean(data)
    if format == "json":
        return JSONResponse(obj)
    rows = obj.get(section)
    if rows is None and all(k in obj for k in "ABC"):
        rows = [dict(row, situation=k, applicable=obj[k]["feasible"])
                for k in "ABC" for row in obj[k]["rows"]]
    frame = pd.DataFrame(rows)
    safe = frame.map(lambda x: "'"+x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x)
    return Response(safe.to_csv(index=False, sep=";").encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="stockguard.csv"'})
