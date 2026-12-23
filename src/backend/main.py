from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from tortoise.contrib.fastapi import RegisterTortoise

from core import device_auth, mailer
from core.config import settings
from routes.auth_routes import router as auth_router
from routes.item_routes import router as item_router
from routes.system_routes import router as system_router

P = settings.API_PREFIX


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tables come from Aerich migrations (`aerich upgrade`), never generate_schemas.
    # Tortoise connects lazily, so startup doesn't fail while MySQL is briefly down.
    async with RegisterTortoise(app, config=settings.TORTOISE_CONFIG, generate_schemas=False):
        print(f"[sphnix] Ready. db={settings.DB_HOST}/{settings.DB_NAME} mail={settings.SMTP_HOST or 'log only'}")
        if device_auth.dev_auth_enabled():
            print(f"[sphnix] WARNING: DEV_AUTH_USER={settings.DEV_AUTH_USER!r}: item requests without a token act as this user.")
        yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.PROJECT_VERSION,
    lifespan=lifespan,
    docs_url=f"{P}/docs" if settings.DOCS_ENABLED else None,
    redoc_url=f"{P}/redoc" if settings.DOCS_ENABLED else None,
    openapi_url=f"{P}/openapi.json" if settings.DOCS_ENABLED else None,
)

# Phones are often on mobile data.
app.add_middleware(GZipMiddleware, minimum_size=2048)

if settings.CORS_ORIGINS:  # for the future web frontend (src/frontend)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )


class RootPathMiddleware:
    """Serve requests under settings.ROOT_PATH (Traefik: /sphnix-app/api/...) as well as
    direct ones (/api/...). Set per request, so the docs work from both URLs."""

    def __init__(self, app, root_path: str):
        self.app = app
        self.root_path = root_path

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket") and scope["path"].startswith(f"{self.root_path}/"):
            scope = {**scope, "root_path": self.root_path}
        await self.app(scope, receive, send)


if settings.ROOT_PATH:
    app.add_middleware(RootPathMiddleware, root_path=settings.ROOT_PATH.rstrip("/"))


# The app reads errors from {"errors": "<message>"}.
@app.exception_handler(StarletteHTTPException)
async def http_error(_, exc: StarletteHTTPException):
    content = exc.detail if isinstance(exc.detail, dict) else {"errors": str(exc.detail)}
    return JSONResponse(content, status_code=exc.status_code, headers=getattr(exc, "headers", None))


def _clean_msg(msg: str) -> str:
    # pydantic v2 prefixes messages raised inside validators with "Value error, ".
    return msg.removeprefix("Value error, ")


@app.exception_handler(RequestValidationError)
async def validation_error(_, exc: RequestValidationError):
    # loc is ("body", "field", ...); a model validator's error has only ("body",).
    fields = {".".join(str(p) for p in e["loc"][1:]): _clean_msg(e["msg"]) for e in exc.errors()}
    field, msg = next(iter(fields.items()), ("request", "is invalid"))
    message = f"{field}: {msg}" if field else msg  # model validators: message only
    return JSONResponse({"errors": message, "fields": fields}, status_code=422)


@app.exception_handler(mailer.MailUnavailable)
@app.exception_handler(device_auth.SessionStoreUnavailable)
async def upstream_unavailable(request, exc: Exception):
    print(f"[sphnix] {request.url.path}: {exc}")
    return JSONResponse(
        {"errors": "The service is busy right now. Try again in a minute."},
        status_code=503,
    )


app.include_router(auth_router, prefix=P, tags=["Device"])
app.include_router(item_router, prefix=P, tags=["Items"])
app.include_router(system_router, prefix=P, tags=["System"])
