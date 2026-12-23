from pydantic import BaseModel


class HealthCheck(BaseModel):
    name: str
    ok: bool
    latencyMs: int
    detail: str


class HealthOut(BaseModel):
    ok: bool
    version: str
    checks: list[HealthCheck]
    checkedAt: str
