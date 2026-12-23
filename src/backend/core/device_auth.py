# Device sessions for the mobile app.
#
# POST /api/activate checks the password once, then issues a long-lived per-device
# bearer token (DEVICE_SESSION_DAYS, sliding on POST /refresh). The app keeps it in
# SecureStore behind a local PIN, so the user does not type their password on every launch.
#
# Redis layout (only token HASHES are stored, so reading Redis gives no usable tokens):
#   sphnix:device:<sha256(token)>      JSON session, TTL = time to expiry
#   sphnix:user-devices:<userId>     ZSET of token hashes, score = created time
#
# Activating again on the same deviceId replaces that device's old session, and a
# user keeps at most MAX_DEVICES_PER_USER sessions (oldest revoked first).

import hashlib
import json
import secrets
import time
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.config import settings
from core.redis_client import redis_client

SESSION_PREFIX = "sphnix:device:"
USER_PREFIX = "sphnix:user-devices:"


class SessionStoreUnavailable(Exception):
    pass


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _ttl_seconds() -> int:
    return settings.DEVICE_SESSION_DAYS * 86400


async def _drop(digest: str, employee_id: int | str) -> None:
    await redis_client.delete(SESSION_PREFIX + digest)
    await redis_client.zrem(f"{USER_PREFIX}{employee_id}", digest)


async def start_session(profile: dict, device: dict) -> tuple[str, float]:
    """(token, expiresAt epoch). profile must hold employeeId."""
    employee_id = profile["employeeId"]
    user_key = f"{USER_PREFIX}{employee_id}"
    token = secrets.token_urlsafe(32)
    digest = _hash(token)
    now = time.time()
    expires_at = now + _ttl_seconds()
    data = {
        "profile": profile,
        "device": device,
        "createdAt": now,
        "refreshedAt": now,
        "expiresAt": expires_at,
    }
    try:
        # Same phone activating again: retire its previous session first.
        for old in await redis_client.zrange(user_key, 0, -1):
            raw = await redis_client.get(SESSION_PREFIX + old)
            if raw is None:
                await redis_client.zrem(user_key, old)  # expired
            elif json.loads(raw).get("device", {}).get("deviceId") == device.get("deviceId"):
                await _drop(old, employee_id)

        await redis_client.set(SESSION_PREFIX + digest, json.dumps(data), ex=_ttl_seconds())
        await redis_client.zadd(user_key, {digest: now})
        await redis_client.expire(user_key, _ttl_seconds())

        excess = await redis_client.zcard(user_key) - max(1, settings.MAX_DEVICES_PER_USER)
        if excess > 0:
            for old in await redis_client.zrange(user_key, 0, excess - 1):
                await _drop(old, employee_id)
    except Exception as exc:  # noqa: BLE001
        raise SessionStoreUnavailable(f"Redis: {exc}") from exc
    return token, expires_at


async def refresh_session(token: str, session: dict) -> float:
    """Slide the expiry forward; same token (a lost response must not lock the phone out)."""
    now = time.time()
    session = {**session, "refreshedAt": now, "expiresAt": now + _ttl_seconds()}
    await redis_client.set(SESSION_PREFIX + _hash(token), json.dumps(session), ex=_ttl_seconds())
    await redis_client.expire(f"{USER_PREFIX}{session['profile']['employeeId']}", _ttl_seconds())
    return session["expiresAt"]


async def end_session(token: str) -> None:
    digest = _hash(token)
    try:
        raw = await redis_client.get(SESSION_PREFIX + digest)
        if raw:
            await _drop(digest, json.loads(raw)["profile"]["employeeId"])
    except Exception as exc:  # noqa: BLE001 - sign-out must not fail
        print(f"[sphnix] session delete failed: {exc}")


async def end_all_sessions(employee_id: int | str) -> int:
    user_key = f"{USER_PREFIX}{employee_id}"
    digests = await redis_client.zrange(user_key, 0, -1)
    for digest in digests:
        await redis_client.delete(SESSION_PREFIX + digest)
    await redis_client.delete(user_key)
    return len(digests)


def bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


# Declares the bearer scheme in OpenAPI, so Swagger (/api/docs) shows an "Authorize" button
# and sends the token. The token itself is still read by bearer_token() below.
bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="DeviceToken",
    description="`session.token` from POST /api/activate.",
)
BearerCreds = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


async def current_device(request: Request, _creds: BearerCreds = None) -> dict:
    """Dependency: the device session (with request.state.device_token set), or 401 / 503."""
    token = bearer_token(request)
    if not token:
        raise HTTPException(401, "This device is not activated.")
    try:
        raw = await redis_client.get(SESSION_PREFIX + _hash(token))
    except Exception as exc:  # noqa: BLE001
        print(f"[sphnix] Redis unavailable for sessions: {exc}")
        raise HTTPException(503, "The service is unavailable. Try again in a minute.") from exc
    if not raw:
        raise HTTPException(401, "This device's session has ended. Sign in again.")
    session = json.loads(raw)
    if session.get("expiresAt", 0) <= time.time():
        raise HTTPException(401, "This device's session has ended. Sign in again.")
    request.state.device_token = token
    return session


def dev_auth_enabled() -> bool:
    """DEV_AUTH_USER only counts while the API docs are on (DOCS_ENABLED=0 in production)."""
    return bool(settings.DEV_AUTH_USER) and settings.DOCS_ENABLED


async def current_user_session(request: Request, _creds: BearerCreds = None) -> dict:
    """Dependency for the data routes (items). Like current_device, except that a request
    with NO Authorization header acts as DEV_AUTH_USER when dev auth is enabled — for trying
    the API in Swagger or curl without signing in. A wrong or expired token is still a 401,
    so the app's sign-out-on-revoke keeps working."""
    if bearer_token(request) or not dev_auth_enabled():
        return await current_device(request)

    from services import auth_service, user_service  # here: services import core

    user = await user_service.active_user_by_username(auth_service.normalize(settings.DEV_AUTH_USER))
    if user is None:
        raise HTTPException(401, f"DEV_AUTH_USER {settings.DEV_AUTH_USER!r} is not an active user.")
    return {"profile": user_service.profile(user), "device": {"deviceId": "dev-auth"}, "devAuth": True}
