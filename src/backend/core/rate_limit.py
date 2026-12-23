# Throttles for the sign-in and email endpoints (the API is reachable from phones):
#   sphnix:fail:user:<sha256(id)>   wrong passwords/codes per account  (LOGIN_MAX_FAILURES)
#   sphnix:fail:ip:<client ip>      wrong passwords/codes per address  (LOGIN_IP_MAX_FAILURES; 0 = off)
#   sphnix:sent:<kind>:<sha256(id)> one email per address per CODE_RESEND_SECONDS
#   sphnix:sent:ip:<client ip>      emails asked for per address       (EMAIL_SENDS_PER_IP; 0 = off)
#
# An attempt is counted BEFORE the password/code is checked (INCR + EXPIRE NX in one MULTI), so
# requests sent in parallel cannot all slip under the limit, and no counter is ever left
# without an expiry. Attempts that turn out not to be a wrong password are given back.

import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import NamedTuple

from fastapi import HTTPException

from core.config import settings
from core.redis_client import redis_client

PREFIX = "sphnix:"
UNAVAILABLE = "The service is unavailable. Try again in a minute."
TOO_MANY_FAILURES = "Too many failed sign-ins. Try again in {minutes} minute(s)."
TOO_MANY_EMAILS = "Too many emails were requested from this network. Try again in {minutes} minute(s)."

# DECR each key that still exists; delete it at 0 (never leaves a counter without a TTL).
_GIVE_BACK = redis_client.register_script(
    """
    for _, key in ipairs(KEYS) do
      if redis.call('EXISTS', key) == 1 and redis.call('DECR', key) <= 0 then
        redis.call('DEL', key)
      end
    end
    """
)


class Counter(NamedTuple):
    key: str
    limit: int


def digest(value: str) -> str:
    return hashlib.sha256(value.strip().lower().encode()).hexdigest()


def _per_ip(kind: str, ip: str | None, limit: int) -> list[Counter]:
    return [Counter(f"{PREFIX}{kind}:ip:{ip}", limit)] if ip and limit > 0 else []


async def _redis(coro):
    """Redis errors become 503: without counters, sign-in must not run unthrottled."""
    try:
        return await coro
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"[sphnix] Redis unavailable for throttling: {exc}")
        raise HTTPException(503, UNAVAILABLE) from exc


async def _count(counters: list[Counter], window: int, message: str) -> None:
    """Add one to every counter; if any is now over its limit, undo all and answer 429."""
    if not counters:
        return
    async with redis_client.pipeline(transaction=True) as pipe:
        for c in counters:
            pipe.incr(c.key)
            pipe.expire(c.key, window, nx=True)
        counts = (await pipe.execute())[::2]
    over = next((c for c, n in zip(counters, counts, strict=True) if n > c.limit), None)
    if over:
        await _GIVE_BACK(keys=[c.key for c in counters])
        ttl = max(60, await redis_client.ttl(over.key))
        raise HTTPException(
            429, message.format(minutes=-(-ttl // 60)), headers={"Retry-After": str(ttl)}
        )


async def _give_back(keys: list[str], delete: list[str] = ()) -> None:
    try:
        if delete:
            await redis_client.delete(*delete)
        if keys:
            await _GIVE_BACK(keys=keys)
    except Exception as exc:  # noqa: BLE001 - the attempt simply stays counted
        print(f"[sphnix] throttle give-back failed: {exc}")


class Attempt:
    """One counted sign-in attempt. Call failed() for a wrong password/code (it stays
    counted) or succeeded() once the credentials are proven (the account's earlier
    failures are cleared). Anything else, e.g. the database down, is given back."""

    def __init__(self) -> None:
        self.outcome: str | None = None

    def failed(self) -> None:
        self.outcome = "failed"

    def succeeded(self) -> None:
        self.outcome = "succeeded"


@asynccontextmanager
async def attempt(identity: str, ip: str | None) -> AsyncIterator[Attempt]:
    """`async with rate_limit.attempt(username, ip) as a:` around the password/code check."""
    user = Counter(f"{PREFIX}fail:user:{digest(identity)}", settings.LOGIN_MAX_FAILURES)
    counters = [user, *_per_ip("fail", ip, settings.LOGIN_IP_MAX_FAILURES)]
    await _redis(_count(counters, settings.LOGIN_LOCK_MINUTES * 60, TOO_MANY_FAILURES))
    tracked = Attempt()
    try:
        yield tracked
    finally:
        if tracked.outcome == "succeeded":
            await _give_back([c.key for c in counters[1:]], delete=[user.key])
        elif tracked.outcome != "failed":
            await _give_back([c.key for c in counters])


@asynccontextmanager
async def email_send(kind: str, address: str, ip: str | None) -> AsyncIterator[None]:
    """`async with rate_limit.email_send("code", email, ip):` around a call that emails
    someone. One email per address per CODE_RESEND_SECONDS (nobody can flood an inbox)
    and EMAIL_SENDS_PER_IP per address per LOGIN_LOCK_MINUTES (nobody can mail everyone).
    If the block raises, nothing was sent and both are given back."""
    cooldown = f"{PREFIX}sent:{kind}:{digest(address)}"
    if not await _redis(redis_client.set(cooldown, "1", nx=True, ex=settings.CODE_RESEND_SECONDS)):
        wait = max(1, await _redis(redis_client.ttl(cooldown)))
        raise HTTPException(
            429, f"An email was just sent. Wait {wait} seconds before asking again.",
            headers={"Retry-After": str(wait)},
        )
    per_ip = _per_ip("sent", ip, settings.EMAIL_SENDS_PER_IP)
    try:
        await _redis(_count(per_ip, settings.LOGIN_LOCK_MINUTES * 60, TOO_MANY_EMAILS))
    except HTTPException:
        await _give_back([], delete=[cooldown])
        raise
    try:
        yield
    except BaseException:
        await _give_back([c.key for c in per_ip], delete=[cooldown])
        raise
