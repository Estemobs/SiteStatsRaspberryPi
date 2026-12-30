import hmac
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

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


def _fmt(value):
    """Valeur affichable : arrondie, ou « — » si absente / non numérique (anciennes lignes)."""
    try:
        return f"{float(value):.1f}"
    except (TypeError, ValueError):
        return "—"


def _measured_at(row):
    """SQLite enregistre l'heure en UTC, sans le préciser."""
    return datetime.fromisoformat(row["timestamp"]).replace(tzinfo=UTC)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    now = datetime.now(UTC)
    machines = [
        {
            "name": row["host"] or "Machine inconnue",
            "temp": _fmt(row["temperature"]),
            "proc": _fmt(row["cpu_usage"]),
            "ram": _fmt(row["ram_usage"]),
            "wifi": _fmt(row["ping_time"]),
            "measured_at": _measured_at(row).astimezone().strftime("%d/%m/%Y à %H:%M"),
            "stale": now - _measured_at(row) > timedelta(minutes=settings.stale_minutes),
        }
        for row in db.get_latest()
    ]
    return templates.TemplateResponse(request, "adminPI.html", {"machines": machines})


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
