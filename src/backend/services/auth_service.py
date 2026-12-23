# Who is this? Passwords are checked against users.password_hash (argon2id). Emailed
# one-time codes (sign-in and password reset) live in Redis, hashed, with a TTL:
#
#   sphnix:code:<kind>:<sha256(email)>   {"userId": .., "digest": sha256(code)}
#
# Nothing here says whether a username or email exists: unknown accounts get the same
# answers (and take the same time) as wrong passwords.

import json

from core import mailer, security
from core.config import settings
from core.redis_client import redis_client
from core.timefmt import utcnow
from models import User

CODE_PREFIX = "sphnix:code:"


def normalize(value: str) -> str:
    return value.strip().lower()


def mask_email(email: str) -> str:
    """j***z@example.com"""
    name, _, domain = email.partition("@")
    shown = name[0] + "***" + name[-1] if len(name) > 2 else name[:1] + "***"
    return f"{shown}@{domain}"


async def authenticate(identity: str, password: str) -> User | None:
    """The user for a correct username (or email) + password, else None.
    Inactive users are returned too; the caller decides what to tell them."""
    identity = normalize(identity)
    lookup = {"email": identity} if "@" in identity else {"username": identity}
    user = await User.get_or_none(**lookup)
    ok, new_hash = security.verify_password(password, user.password_hash if user else None)
    if not (user and ok):
        return None
    if new_hash:  # stored with older argon2 parameters: upgrade it now
        user.password_hash = new_hash
        await user.save(update_fields=["password_hash"])
    return user


async def set_password(user: User, new_password: str) -> None:
    user.password_hash = security.hash_password(new_password)
    user.password_changed_at = utcnow()
    await user.save(update_fields=["password_hash", "password_changed_at", "updated_at"])


async def record_login(user: User) -> None:
    user.last_login_at = utcnow()
    await user.save(update_fields=["last_login_at"])


# ─── Emailed one-time codes ───────────────────────────────────────────────────


def _code_key(kind: str, email: str) -> str:
    return f"{CODE_PREFIX}{kind}:{security.digest(email)}"


async def _issue_code(kind: str, email: str, ttl: int) -> str | None:
    """Stores a new code for an active user with this email and returns it; None if
    there's no such user (the caller answers the same either way)."""
    user = await User.get_or_none(email=email, is_active=True)
    if user is None:
        return None
    code = security.new_code()
    record = {"userId": user.id, "digest": security.digest(code)}
    await redis_client.set(_code_key(kind, email), json.dumps(record), ex=ttl)
    return code


async def _redeem_code(kind: str, email: str, code: str) -> User | None:
    """The user for a valid, unexpired code; the code is used up. None otherwise."""
    key = _code_key(kind, email)
    raw = await redis_client.get(key)
    if not raw:
        return None
    record = json.loads(raw)
    if not security.same(record["digest"], security.digest(code)):
        return None
    if not await redis_client.delete(key):  # someone else redeemed it a moment ago
        return None
    return await User.get_or_none(id=record["userId"], is_active=True)


async def send_sign_in_code(email: str) -> dict:
    ttl = settings.CODE_TTL_SECONDS
    code = await _issue_code("signin", email, ttl)
    if code:
        await mailer.send(
            email,
            f"Your {settings.PROJECT_NAME} sign-in code",
            f"Your sign-in code is {code}.\n\nIt expires in {ttl // 60} minutes. "
            "If you didn't ask for it, ignore this email.",
        )
    return {"sentTo": mask_email(email), "ttlSeconds": ttl}


async def redeem_sign_in_code(email: str, code: str) -> User | None:
    return await _redeem_code("signin", email, code)


async def send_reset_code(email: str) -> None:
    ttl = settings.RESET_TTL_SECONDS
    code = await _issue_code("reset", email, ttl)
    if code:
        await mailer.send(
            email,
            f"Reset your {settings.PROJECT_NAME} password",
            f"Your password reset code is {code}.\n\nEnter it in the app with your new "
            f"password. It expires in {ttl // 60} minutes. If you didn't ask for it, "
            "ignore this email; your password stays the same.",
        )


async def redeem_reset_code(email: str, code: str) -> User | None:
    return await _redeem_code("reset", email, code)
