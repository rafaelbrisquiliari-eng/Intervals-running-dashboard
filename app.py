import os
import base64
import asyncio
import secrets
from datetime import date, timedelta
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE_URL = "https://intervals.icu/api/v1"
API_KEY = os.getenv("INTERVALS_API_KEY", "").strip()
ATHLETE_ID = os.getenv("INTERVALS_ATHLETE_ID", "0").strip()
REFRESH_MINUTES = int(os.getenv("REFRESH_MINUTES", "15"))
DASHBOARD_USERNAME = os.getenv("DASHBOARD_USERNAME", "").strip()
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "").strip()
security = HTTPBasic()

app = FastAPI(title="Running Performance Center")
app.mount("/static", StaticFiles(directory="static"), name="static")

_cache: dict[str, Any] = {"updated_at": None, "activities": [], "wellness": []}
_cache_lock = asyncio.Lock()


def require_dashboard_login(credentials: HTTPBasicCredentials = Depends(security)):
    if not DASHBOARD_USERNAME or not DASHBOARD_PASSWORD:
        raise HTTPException(status_code=503, detail="Configure DASHBOARD_USERNAME e DASHBOARD_PASSWORD no ambiente.")
    valid_user = secrets.compare_digest(credentials.username, DASHBOARD_USERNAME)
    valid_password = secrets.compare_digest(credentials.password, DASHBOARD_PASSWORD)
    if not (valid_user and valid_password):
        raise HTTPException(
            status_code=401,
            detail="Credenciais inválidas.",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def auth_header() -> dict[str, str]:
    if not API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Configure INTERVALS_API_KEY no arquivo .env antes de conectar."
        )
    token = base64.b64encode(f"API_KEY:{API_KEY}".encode()).decode()
    return {"Authorization": f"Basic {token}", "Accept": "application/json"}


async def intervals_get(client: httpx.AsyncClient, path: str, params: dict | None = None):
    response = await client.get(f"{BASE_URL}{path}", headers=auth_header(), params=params)
    if response.status_code == 429:
        raise HTTPException(status_code=429, detail="Limite da API atingido. Tente novamente mais tarde.")
    if response.status_code in (401, 403):
        raise HTTPException(status_code=response.status_code, detail="API Key inválida ou sem permissão no Intervals.icu.")
    response.raise_for_status()
    return response.json()


async def refresh_cache():
    if not API_KEY:
        return
    newest = date.today()
    oldest = newest - timedelta(days=120)
    async with httpx.AsyncClient(timeout=30) as client:
        activities, wellness = await asyncio.gather(
            intervals_get(client, f"/athlete/{ATHLETE_ID}/activities",
                          {"oldest": oldest.isoformat(), "newest": newest.isoformat()}),
            intervals_get(client, f"/athlete/{ATHLETE_ID}/wellness",
                          {"oldest": oldest.isoformat(), "newest": newest.isoformat()}),
        )
    async with _cache_lock:
        _cache.update({
            "updated_at": date.today().isoformat(),
            "activities": activities if isinstance(activities, list) else [],
            "wellness": wellness if isinstance(wellness, list) else [],
        })


@app.on_event("startup")
async def startup():
    if API_KEY:
        asyncio.create_task(periodic_refresh())


async def periodic_refresh():
    while True:
        try:
            await refresh_cache()
        except Exception as exc:
            print(f"Intervals sync error: {exc}")
        await asyncio.sleep(max(5, REFRESH_MINUTES) * 60)


@app.get("/")
async def home(_user: str = Depends(require_dashboard_login)):
    return FileResponse("static/index.html")


@app.get("/api/status")
async def status(_user: str = Depends(require_dashboard_login)):
    return {
        "connected": bool(API_KEY),
        "updated_at": _cache["updated_at"],
        "refresh_minutes": REFRESH_MINUTES,
    }


@app.post("/api/refresh")
async def manual_refresh(_user: str = Depends(require_dashboard_login)):
    try:
        await refresh_cache()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar Intervals.icu: {exc}")
    return {"ok": True, "updated_at": _cache["updated_at"]}


@app.get("/api/dashboard")
async def dashboard(_user: str = Depends(require_dashboard_login)):
    if not API_KEY:
        raise HTTPException(status_code=503, detail="Configure a API Key no .env.")
    if not _cache["activities"]:
        await refresh_cache()

    activities = _cache["activities"]
    wellness = _cache["wellness"]

    runs = [a for a in activities if str(a.get("type", "")).lower() in ("run", "virtualrun", "trailrun")]
    runs.sort(key=lambda a: a.get("start_date_local", ""))

    # Summaries are computed from activity data; unavailable values remain null.
    total_km = sum((a.get("distance") or 0) for a in runs) / 1000
    last_7 = date.today() - timedelta(days=6)
    weekly_km = sum(
        (a.get("distance") or 0) for a in runs
        if (a.get("start_date_local") or "")[:10] >= last_7.isoformat()
    ) / 1000

    recent = []
    for a in reversed(runs[-20:]):
        recent.append({
            "date": a.get("start_date_local"),
            "name": a.get("name") or a.get("type") or "Corrida",
            "distance_km": round((a.get("distance") or 0) / 1000, 2),
            "moving_time_s": a.get("moving_time"),
            "avg_hr": a.get("平均_heartrate") or a.get("average_heartrate"),
            "avg_speed": a.get("average_speed"),
            "icu_training_load": a.get("icu_training_load"),
            "id": a.get("id"),
        })

    # Wellness fields differ by source/settings; pass through available CTL/ATL/form values.
    latest_wellness = wellness[-1] if wellness else {}
    wellness_series = []
    for w in wellness:
        wellness_series.append({
            "date": w.get("id") or w.get("date"),
            "ctl": w.get("ctl") or w.get("fitness"),
            "atl": w.get("atl") or w.get("fatigue"),
            "form": w.get("form") or w.get("tsb"),
            "resting_hr": w.get("restingHR") or w.get("resting_hr"),
            "hrv": w.get("hrv"),
        })

    return {
        "summary": {
            "runs_120d": len(runs),
            "total_km_120d": round(total_km, 1),
            "weekly_km": round(weekly_km, 1),
            "ctl": latest_wellness.get("ctl") or latest_wellness.get("fitness"),
            "atl": latest_wellness.get("atl") or latest_wellness.get("fatigue"),
            "form": latest_wellness.get("form") or latest_wellness.get("tsb"),
        },
        "activities": recent,
        "wellness": wellness_series,
        "updated_at": _cache["updated_at"],
    }
