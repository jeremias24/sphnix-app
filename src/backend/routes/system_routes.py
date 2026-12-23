# GET /api/ping   — 204, the app's online check.
# GET /api/health — database and Redis reachability. No auth, no data.

import asyncio
import time

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from tortoise.connection import get_connection

from core.config import settings
from core.redis_client import redis_client
from core.timefmt import now_iso
from schemas.system import HealthOut

router = APIRouter()

CHECK_TIMEOUT_S = 3.0


async def _timed(name: str, probe) -> dict:
    started = time.perf_counter()
    try:
        detail = await asyncio.wait_for(probe(), CHECK_TIMEOUT_S)
        ok = True
    except TimeoutError:
        ok, detail = False, f"No answer within {CHECK_TIMEOUT_S:.0f} s"
    except Exception as e:  # noqa: BLE001 - a probe failure is the result
        ok, detail = False, f"{type(e).__name__}"
        print(f"[sphnix] health {name}: {e}")
    return {"name": name, "ok": ok, "latencyMs": round((time.perf_counter() - started) * 1000), "detail": detail}


async def _probe_db() -> str:
    rows = await get_connection("default").execute_query_dict(
        "SELECT VERSION() AS v, (SELECT COUNT(*) FROM aerich) AS migrations"
    )
    return f"MySQL {rows[0]['v']} ({settings.DB_NAME}, {rows[0]['migrations']} migration(s))"


async def _probe_redis() -> str:
    await redis_client.ping()
    return "Redis OK"


@router.get("/ping", status_code=204, response_class=Response)
async def ping():
    """The app's reachability check (NetInfo). No DB, no Redis: just 'the API answers'."""
    return Response(status_code=204)


@router.get("/health", response_model=HealthOut, responses={503: {"model": HealthOut}})
async def health():
    checks = await asyncio.gather(_timed("database", _probe_db), _timed("redis", _probe_redis))
    ok = all(c["ok"] for c in checks)
    return JSONResponse(
        {"ok": ok, "version": settings.PROJECT_VERSION, "checks": list(checks), "checkedAt": now_iso()},
        status_code=200 if ok else 503,
    )
