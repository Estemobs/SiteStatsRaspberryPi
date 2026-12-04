import hmac
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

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


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    data = db.get_latest()
    temp, cpu, ram, wifi = data if data else (None, None, None, None)
    return templates.TemplateResponse(
        request,
        "adminPI.html",
        { "temp": _fmt(temp), "proc": _fmt(cpu), "ram": _fmt(ram), "wifi": _fmt(wifi)},
    )


class Measurement(BaseModel):
    """Une mesure ; None = capteur indisponible sur la machine émettrice."""
    temperature: Optional[float] = Field(..., ge=-50, le=150)
    cpu_usage: Optional[float] = Field(..., ge=0, le=100)
    ram_usage: Optional[float] = Field(..., ge=0, le=100)
    ping_time: Optional[float] = Field(..., ge=0)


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
