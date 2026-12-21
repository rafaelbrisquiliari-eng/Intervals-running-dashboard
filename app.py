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
REFRESH_MINUTES = max(5, int(os.getenv("REFRESH_MINUTES", "15")))
DASHBOARD_USERNAME = os.getenv("DASHBOARD_USERNAME", "").strip()
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "").strip()
security = HTTPBasic()

app = FastAPI(title="Running Performance Center")
app.mount("/static", StaticFiles(directory="static"), name="static")
_cache: dict[str, Any] = {"updated_at": None, "activities": [], "wellness": []}
_cache_lock = asyncio.Lock()


def require_dashboard_login(credentials: HTTPBasicCredentials = Depends(security)):
    if not DASHBOARD_USERNAME or not DASHBOARD_PASSWORD:
        raise HTTPException(status_code=503, detail="Configure DASHBOARD_USERNAME e DASHBOARD_PASSWORD no Render.")
    ok_user = secrets.compare_digest(credentials.username, DASHBOARD_USERNAME)
    ok_pass = secrets.compare_digest(credentials.password, DASHBOARD_PASSWORD)
    if not (ok_user and ok_pass):
        raise HTTPException(status_code=401, detail="Credenciais inválidas.",
                            headers={"WWW-Authenticate": "Basic"})
    return credentials.username


def auth_header():
    if not API_KEY:
        raise HTTPException(status_code=503, detail="INTERVALS_API_KEY não configurada no Render.")
    token = base64.b64encode(f"API_KEY:{API_KEY}".encode()).decode()
    return {"Authorization": f"Basic {token}", "Accept": "application/json"}


async def intervals_get(client, path, params=None):
    response = await client.get(BASE_URL + path, headers=auth_header(), params=params)
    if response.status_code in (401, 403):
        raise HTTPException(status_code=response.status_code, detail="API Key inválida ou sem permissão no Intervals.icu.")
    if response.status_code == 429:
        raise HTTPException(status_code=429, detail="Limite da API do Intervals.icu atingido.")
    response.raise_for_status()
    return response.json()


async def refresh_cache():
    if not API_KEY:
        return
    newest = date.today()
    oldest = newest - timedelta(days=180)
    async with httpx.AsyncClient(timeout=45) as client:
        activities, wellness = await asyncio.gather(
            intervals_get(client, f"/athlete/{ATHLETE_ID}/activities",
                          {"oldest": oldest.isoformat(), "newest": newest.isoformat()}),
            intervals_get(client, f"/athlete/{ATHLETE_ID}/wellness",
                          {"oldest": oldest.isoformat(), "newest": newest.isoformat()}),
        )
    activities = activities if isinstance(activities, list) else []
    wellness = wellness if isinstance(wellness, list) else []
    activities.sort(key=lambda a: a.get("start_date_local") or a.get("start_date") or "")
    wellness.sort(key=lambda w: str(w.get("id") or w.get("date") or ""))
    async with _cache_lock:
        _cache.update({"updated_at": date.today().isoformat(),
                       "activities": activities, "wellness": wellness})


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
        await asyncio.sleep(REFRESH_MINUTES * 60)


@app.get("/")
async def home(_user: str = Depends(require_dashboard_login)):
    return FileResponse("static/index.html")


@app.get("/api/status")
async def status(_user: str = Depends(require_dashboard_login)):
    return {"connected": bool(API_KEY), "updated_at": _cache["updated_at"],
            "refresh_minutes": REFRESH_MINUTES, "activity_count": len(_cache["activities"])}


def first_number(obj, *keys):
    for key in keys:
        value = obj.get(key)
        if value is not None and value != "":
            try:
                return float(value)
            except (TypeError, ValueError):
                pass
    return None


def is_run(a):
    kind = str(a.get("type") or a.get("sport") or "").lower().replace(" ", "")
    return kind in {"run", "running", "virtualrun", "trailrun", "treadmill"} or "run" in kind


@app.get("/api/dashboard")
async def dashboard(_user: str = Depends(require_dashboard_login)):
    if not API_KEY:
        raise HTTPException(status_code=503, detail="INTERVALS_API_KEY não configurada no Render.")
    if _cache["updated_at"] is None:
        await refresh_cache()

    runs = [a for a in _cache["activities"] if is_run(a)]
    recent = []
    for a in reversed(runs):
        distance = first_number(a, "distance", "distance_m") or 0
        speed = first_number(a, "average_speed", "avg_speed")
        hr = first_number(a, "average_heartrate", "average_hr", "avg_hr")
        load = first_number(a, "icu_training_load", "training_load", "load")
        start = a.get("start_date_local") or a.get("start_date") or a.get("date")
        recent.append({
            "id": str(a.get("id", "")), "date": start, "name": a.get("name") or "Corrida",
            "type": a.get("type"), "distance_km": round(distance / 1000, 2),
            "moving_time_s": first_number(a, "moving_time", "elapsed_time"),
            "avg_speed": speed, "pace_min_km": (1000 / speed / 60) if speed and speed > 0 else None,
            "avg_hr": hr, "max_hr": first_number(a, " max_heartrate", "max_heartrate", "max_hr"),
            "icu_training_load": load, "elevation_gain": first_number(a, "total_elevation_gain", "elevation_gain")
        })

    today = date.today()
    week_start = today - timedelta(days=6)
    weekly_km = sum(x["distance_km"] for x in recent
                    if x["date"] and str(x["date"])[:10] >= week_start.isoformat())
    wellness_series = []
    for w in _cache["wellness"]:
        ctl = first_number(w, "ctl", "fitness")
        atl = first_number(w, "atl", "fatigue")
        tsb = first_number(w, "tsb", "form")
        if tsb is None and ctl is not None and atl is not None:
            tsb = ctl - atl
        wellness_series.append({
            "date": w.get("id") or w.get("date"),
            "ctl": ctl, "atl": atl, "tsb": tsb,
            "resting_hr": first_number(w, "restingHR", "resting_hr", " resting_hr"),
            "hrv": first_number(w, "hrv", "hrv_rmssd")
        })

    latest = wellness_series[-1] if wellness_series else {}
    return {
        "summary": {"runs_180d": len(runs), "total_km_180d": round(sum(x["distance_km"] for x in recent), 1),
                    "weekly_km": round(weekly_km, 1), "ctl": latest.get("ctl"),
                    "atl": latest.get("atl"), "tsb": latest.get("tsb")},
        "activities": recent,
        "wellness": wellness_series,
        "updated_at": _cache["updated_at"]
    }


@app.post("/api/refresh")
async def manual_refresh(_user: str = Depends(require_dashboard_login)):
    try:
        await refresh_cache()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar Intervals.icu: {exc}")
    return {"ok": True, "updated_at": _cache["updated_at"],
            "activity_count": len(_cache["activities"])}
