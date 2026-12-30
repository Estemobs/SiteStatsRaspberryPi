import hmac
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field

import db
from config import settings

BASE_DIR = os.path.dirname(__file__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(lifespan=lifespan)
templates = Jinja2Templates(directory=BASE_DIR)

app.mount("/assets", StaticFiles(directory=os.path.join(BASE_DIR, "assets")), name="assets")
app.mount("/img", StaticFiles(directory=os.path.join(BASE_DIR, "img")), name="img")
app.mount("/vues", StaticFiles(directory=os.path.join(BASE_DIR, "vues")), name="vues")


# Périodes proposées : libellé, durée et tranche de moyenne en secondes (environ 300 points par courbe)
RANGES = {
    "24h": ("24 h", 24 * 3600, 5 * 60),
    "7d": ("7 jours", 7 * 24 * 3600, 30 * 60),
    "30d": ("30 jours", 30 * 24 * 3600, 2 * 3600),
}

# Titre et unité de chaque graphique
PANELS = {
    "temperature": ("Température", "°C"),
    "cpu_usage": ("Processeur", "%"),
    "ram_usage": ("Mémoire", "%"),
    "ping_time": ("Latence", "ms"),
}


def _fmt(value):
    """Valeur affichable : arrondie, ou « — » si absente / non numérique (anciennes lignes)."""
    try:
        return f"{float(value):.1f}".replace(".", ",")
    except (TypeError, ValueError):
        return "—"


def _measured_at(row):
    """SQLite enregistre l'heure en UTC, sans le préciser."""
    return datetime.fromisoformat(row["timestamp"]).replace(tzinfo=UTC)


@app.get("/", response_class=HTMLResponse)
def index(request: Request, period: Literal["24h", "7d", "30d"] = "24h"):
    now = datetime.now(UTC)
    _, seconds, bucket = RANGES[period]
    history = db.get_history(seconds, bucket)
    machines = [
        {
            "name": row["host"] or "Machine inconnue",
            "panels": [
                {"key": key, "title": title, "unit": unit, "value": _fmt(row[key])}
                for key, (title, unit) in PANELS.items()
            ],
            "measured_at": _measured_at(row).astimezone(),
            "stale": now - _measured_at(row) > timedelta(minutes=settings.stale_minutes),
            "history": history.get(row["host"], []),
        }
        for row in db.get_latest()
    ]
    end = int(now.timestamp())
    return templates.TemplateResponse(request, "adminPI.html", {
        "machines": machines, "ranges": RANGES, "period": period, "start": end - seconds, "end": end,
    })


class Measurement(BaseModel):
    """Une mesure ; None = capteur indisponible sur la machine émettrice."""
    model_config = ConfigDict(str_strip_whitespace=True)

    # Les collecteurs d'avant la version 1.1 n'envoient pas de nom
    host: str = Field("Machine distante", min_length=1, max_length=64)
    temperature: float | None = Field(..., ge=-50, le=150)
    cpu_usage: float | None = Field(..., ge=0, le=100)
    ram_usage: float | None = Field(..., ge=0, le=100)
    ping_time: float | None = Field(..., ge=0)


@app.post("/api/measurements")
def create_measurement(payload: Measurement, authorization: str = Header(default="")):
    if not settings.api_token:
        raise HTTPException(status_code=503, detail="API_TOKEN n'est pas configuré côté serveur")
    expected = f"Bearer {settings.api_token}"
    if not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Jeton invalide")

    db.insert_measurement(**payload.model_dump())
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    print(f"Listening on {settings.host}:{settings.port}")
    uvicorn.run(app, host=settings.host, port=settings.port)
