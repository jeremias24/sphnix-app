from typing import Annotated, Literal, Self

from pydantic import BaseModel, StringConstraints, model_validator

from core.config import settings

EMAIL_RE = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"

# Reusable constrained string types.
Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Password = Annotated[str, StringConstraints(min_length=1, max_length=200)]
NewPassword = Annotated[str, StringConstraints(min_length=settings.PASSWORD_MIN_LENGTH, max_length=200)]
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=EMAIL_RE, max_length=150)
]
Code = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{6}$")]


# ─── Requests ─────────────────────────────────────────────────────────────────


class ActivateRequest(BaseModel):
    method: Literal["password", "code"] = "password"
    username: Username | None = None
    password: Password | None = None
    email: Email | None = None
    code: Code | None = None
    deviceId: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9-]{8,100}$")]
    deviceName: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    platform: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = None

    @model_validator(mode="after")
    def _fields_for_method(self) -> Self:
        if self.method == "password" and not (self.username and self.password):
            raise ValueError("username and password are required")
        if self.method == "code" and not (self.email and self.code):
            raise ValueError("email and a 6-digit code are required")
        return self


class EmailRequest(BaseModel):
    email: Email


class _NewPasswordMixin(BaseModel):
    newPassword: NewPassword
    confirmPassword: Annotated[str, StringConstraints(max_length=200)]

    @model_validator(mode="after")
    def _passwords_match(self) -> Self:
        if self.newPassword != self.confirmPassword:
            raise ValueError("The two passwords do not match.")
        return self


class ResetRequest(_NewPasswordMixin):
    email: Email
    code: Code


class ChangeRequest(_NewPasswordMixin):
    username: Username
    password: Password

    @model_validator(mode="after")
    def _different(self) -> Self:
        if self.newPassword == self.password:
            raise ValueError("Your new password must be different from the current one.")
        return self


# ─── Responses ────────────────────────────────────────────────────────────────


class SessionOut(BaseModel):
    token: str
    expiresAt: str


class UserOut(BaseModel):
    """The app's User type (services/user_service.public_user)."""

    id: str | None
    employeeId: str
    employeeNo: str | None
    username: str
    fullName: str | None
    firstName: str | None
    lastName: str | None
    email: str | None
    section: str | None
    department: str | None
    division: str | None
    position: str | None


class SessionResponse(BaseModel):
    session: SessionOut
    user: UserOut


class CodeSentOut(BaseModel):
    sentTo: str  # masked, e.g. j***@example.com
    ttlSeconds: int


class LogoutAllOut(BaseModel):
    revoked: int
    at: str


class MessageOut(BaseModel):
    status: Literal["Passed"]
    message: str


class PasswordSetOut(BaseModel):
    status: Literal["Passed"]
    signedOutDevices: int
