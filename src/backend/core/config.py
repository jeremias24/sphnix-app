from typing import Annotated

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Read from the environment (docker-compose passes .env through env_file); the
    .env file covers running uvicorn by hand from src/backend. Empty values fall back
    to the defaults below."""

    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    PROJECT_NAME: str = "Sphnix API"
    PROJECT_VERSION: str = Field("1.0.0", validation_alias=AliasChoices("APP_VERSION", "PROJECT_VERSION"))
    API_PREFIX: str = "/api"
    # Public path prefix behind a reverse proxy (Traefik: /sphnix-app). Requests work
    # with or without it, so the direct port keeps serving /api/... too.
    ROOT_PATH: str = ""

    # MySQL: the shared `mysql` container, database `sphnix`, its own `sphnix` user.
    DB_HOST: str = "mysql"
    DB_PORT: int = 3306
    DB_USER: str = "sphnix"
    DB_PASSWORD: str = ""
    DB_NAME: str = "sphnix"

    REDIS_URL: str = "redis://redis:6379/0"

    # Passwords
    PASSWORD_MIN_LENGTH: int = 8

    # Email (sign-in codes, password resets). Empty SMTP_HOST = print emails to the
    # container log instead of sending them (dev).
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "Sphnix <no-reply@localhost>"
    SMTP_STARTTLS: bool = True
    # Lifetime of an emailed sign-in code / password reset code.
    CODE_TTL_SECONDS: int = 600
    RESET_TTL_SECONDS: int = 1800
    # Seconds before the same address may ask for another email.
    CODE_RESEND_SECONDS: int = 60
    # Emails one client IP may ask for per LOGIN_LOCK_MINUTES; 0 = off.
    EMAIL_SENDS_PER_IP: int = 50

    # Device sessions
    DEVICE_SESSION_DAYS: int = 90
    MAX_DEVICES_PER_USER: int = 2

    # Sign-in throttling (failed passwords / codes)
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_LOCK_MINUTES: int = 15
    # Per client IP. Every phone on one Wi-Fi shares one public IP, so keep this high
    # (or 0 = off); the per-account limit above is the real guard.
    LOGIN_IP_MAX_FAILURES: int = 20

    # /api/docs, /redoc, /openapi.json. Off in production (DOCS_ENABLED=0).
    DOCS_ENABLED: bool = True

    # DEV ONLY. A username: item requests sent with no token act as this user, so the API
    # can be tried in Swagger / curl without signing in. Ignored while DOCS_ENABLED=0.
    # Never set it on a server others can reach.
    DEV_AUTH_USER: str = ""

    # Times are stored in UTC and sent in this offset.
    TZ_OFFSET: str = "+08:00"

    # Comma-separated origins for the future web frontend; empty = no CORS.
    CORS_ORIGINS: Annotated[list[str], NoDecode] = []

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def TORTOISE_CONFIG(self) -> dict:
        return {
            "connections": {
                "default": {
                    "engine": "tortoise.backends.mysql",
                    "credentials": {
                        "host": self.DB_HOST,
                        "port": self.DB_PORT,
                        "user": self.DB_USER,
                        "password": self.DB_PASSWORD,
                        "database": self.DB_NAME,
                        "charset": "utf8mb4",
                        "minsize": 1,
                        "maxsize": 10,
                        "connect_timeout": 5,
                        # Every DATETIME is stored and compared in UTC, whatever the
                        # server's own time zone (also makes NOW() / CURRENT_TIMESTAMP UTC).
                        "init_command": "SET time_zone = '+00:00'",
                    },
                },
            },
            "apps": {
                "models": {
                    "models": ["models", "aerich.models"],
                    "default_connection": "default",
                }
            },
            "use_tz": True,
            "timezone": "UTC",
        }


settings = Settings()

# Aerich (migrations) reads this module-level name; see pyproject.toml.
TORTOISE_ORM = settings.TORTOISE_CONFIG
