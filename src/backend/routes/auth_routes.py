# Sign-in for the mobile app. Mounted at /api (see main.py).
#
#   POST /api/activate            {method:"password", username, password, deviceId, deviceName?, platform?}
#                                     {method:"code", email, code, deviceId, ...}
#                                     -> {session: {token, expiresAt}, user}
#                                     `username` may also be the account's email.
#   POST /api/activate/send-code  {email} -> {sentTo, ttlSeconds}   emails a 6-digit sign-in code
#   POST /api/refresh             bearer -> {session, user}   (slides expiry forward)
#   POST /api/logout              bearer -> 204               (ends this device only)
#   POST /api/logout-all          bearer -> {revoked}         (ends every device of the user)
#   POST /api/password/forgot     {email} -> {status, message}  emails a reset code
#   POST /api/password/reset      {email, code, newPassword, confirmPassword}
#   POST /api/password/change     {username, password, newPassword, confirmPassword}
#
# Password changes and resets sign out every device of the user.
# Unknown usernames/emails get the same answers as wrong passwords.
# Errors are {"errors": "<message>"}, which is what the app parses.

import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from core import device_auth, rate_limit
from core.device_auth import current_device
from core.timefmt import epoch_iso
from models import User
from schemas.auth import (
    ActivateRequest,
    ChangeRequest,
    CodeSentOut,
    EmailRequest,
    LogoutAllOut,
    MessageOut,
    PasswordSetOut,
    ResetRequest,
    SessionResponse,
)
from schemas.common import errors
from services import auth_service, user_service

router = APIRouter()

Session = Annotated[dict, Depends(current_device)]

BAD_CREDENTIALS = "The username or password you entered is incorrect."
BAD_CODE = "That code is wrong or has expired. Ask for a new one."
DISABLED = "Your account is disabled. Please contact the administrator."
FORGOT_SENT = "If the address is registered, a reset code has been sent."


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _email_key(email: str) -> str:
    # Prefixed so an email can never share a throttle counter with a username.
    return f"email:{email}"


def _session_body(token: str, expires_at: float, profile: dict) -> dict:
    return {
        "session": {"token": token, "expiresAt": epoch_iso(expires_at)},
        "user": user_service.public_user(profile),
    }


async def _sign_out_everywhere(user: User) -> int:
    try:
        return await device_auth.end_all_sessions(user.id)
    except Exception as exc:  # noqa: BLE001 - the password is changed either way
        print(f"[sphnix] sign-out after password change failed: {exc}")
        return 0


@router.post("/activate/send-code", response_model=CodeSentOut, responses=errors(422, 429))
async def send_code(body: EmailRequest, request: Request):
    """Emails a one-time sign-in code if the address belongs to an active user.
    The answer is the same either way."""
    async with rate_limit.email_send("code", body.email, client_ip(request)):
        return await auth_service.send_sign_in_code(body.email)


@router.post("/activate", response_model=SessionResponse, responses=errors(401, 403, 422, 429))
async def activate(body: ActivateRequest, request: Request):
    ip = client_ip(request)
    by_code = body.method == "code"
    # Wrong codes are counted per email, so guessing one user's code locks that email
    # after LOGIN_MAX_FAILURES tries.
    identity = _email_key(body.email) if by_code else auth_service.normalize(body.username)
    async with rate_limit.attempt(identity, ip) as attempt:
        if by_code:
            user = await auth_service.redeem_sign_in_code(body.email, body.code)
        else:
            user = await auth_service.authenticate(body.username, body.password)
        if user is None:
            attempt.failed()
            raise HTTPException(401, BAD_CODE if by_code else BAD_CREDENTIALS)
        attempt.succeeded()

    if not user.is_active:
        raise HTTPException(403, DISABLED)

    await auth_service.record_login(user)
    profile = user_service.profile(user)
    device = {
        "deviceId": body.deviceId,
        "deviceName": body.deviceName,
        "platform": body.platform,
        "ip": ip,
        "userAgent": request.headers.get("user-agent", "")[:200],
    }
    token, expires_at = await device_auth.start_session(profile, device)
    print(f"[sphnix] user {user.id} signed in on device {body.deviceId}")
    return _session_body(token, expires_at, profile)


@router.post("/refresh", response_model=SessionResponse, responses=errors(401))
async def refresh(request: Request, session: Session):
    user = await user_service.active_user(int(session["profile"]["employeeId"]))
    if user is None:
        await device_auth.end_session(request.state.device_token)
        raise HTTPException(401, DISABLED)
    # Pick up name/department changes made since sign-in.
    session = {**session, "profile": user_service.profile(user)}
    expires_at = await device_auth.refresh_session(request.state.device_token, session)
    return _session_body(request.state.device_token, expires_at, session["profile"])


@router.post("/logout", status_code=204, response_class=Response)
async def logout(request: Request):
    # No auth dependency: signing out must work even with an expired session.
    token = device_auth.bearer_token(request)
    if token:
        await device_auth.end_session(token)
    return Response(status_code=204)


@router.post("/logout-all", response_model=LogoutAllOut, responses=errors(401))
async def logout_all(session: Session):
    revoked = await device_auth.end_all_sessions(session["profile"]["employeeId"])
    return {"revoked": revoked, "at": epoch_iso(time.time())}


@router.post("/password/forgot", response_model=MessageOut, responses=errors(422, 429))
async def password_forgot(body: EmailRequest, request: Request):
    """Never says whether the email exists."""
    async with rate_limit.email_send("reset", body.email, client_ip(request)):
        await auth_service.send_reset_code(body.email)
    return {"status": "Passed", "message": FORGOT_SENT}


@router.post("/password/reset", response_model=PasswordSetOut, responses=errors(401, 422, 429))
async def password_reset(body: ResetRequest, request: Request):
    async with rate_limit.attempt(_email_key(body.email), client_ip(request)) as attempt:
        user = await auth_service.redeem_reset_code(body.email, body.code)
        if user is None:
            attempt.failed()
            raise HTTPException(401, BAD_CODE)
        attempt.succeeded()
    await auth_service.set_password(user, body.newPassword)
    signed_out = await _sign_out_everywhere(user)
    print(f"[sphnix] password reset for user {user.id}; {signed_out} device(s) signed out")
    return {"status": "Passed", "signedOutDevices": signed_out}


@router.post("/password/change", response_model=PasswordSetOut, responses=errors(401, 403, 422, 429))
async def password_change(body: ChangeRequest, request: Request):
    """Works without a device session (e.g. before the first sign-in): the current
    password is the proof, throttled like sign-in."""
    async with rate_limit.attempt(auth_service.normalize(body.username), client_ip(request)) as attempt:
        user = await auth_service.authenticate(body.username, body.password)
        if user is None:
            attempt.failed()
            raise HTTPException(401, BAD_CREDENTIALS)
        attempt.succeeded()
    if not user.is_active:
        raise HTTPException(403, DISABLED)
    await auth_service.set_password(user, body.newPassword)
    signed_out = await _sign_out_everywhere(user)
    print(f"[sphnix] password changed for user {user.id}; {signed_out} device(s) signed out")
    return {"status": "Passed", "signedOutDevices": signed_out}
