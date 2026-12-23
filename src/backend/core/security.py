# Password hashing (argon2id via pwdlib — what the FastAPI docs recommend) and the
# one-time codes that get emailed (sign-in codes, password resets).

import hashlib
import hmac
import secrets

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()  # argon2id with sensible defaults

# Verified against when the username doesn't exist, so a wrong username takes as long
# as a wrong password and response times don't reveal which usernames exist.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> tuple[bool, str | None]:
    """(matches, new_hash). new_hash is set when the stored hash uses older parameters
    and should be replaced (pwdlib rehashes transparently)."""
    if not password_hash:
        _hasher.verify(password, _DUMMY_HASH)
        return False, None
    try:
        return _hasher.verify_and_update(password, password_hash)
    except Exception:  # noqa: BLE001 - malformed hash = no match
        return False, None


def new_code(digits: int = 6) -> str:
    return f"{secrets.randbelow(10**digits):0{digits}d}"


def digest(value: str) -> str:
    """For storing one-time codes: never keep the code itself."""
    return hashlib.sha256(value.encode()).hexdigest()


def same(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)
