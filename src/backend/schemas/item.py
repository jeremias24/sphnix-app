import re
from typing import Annotated

from pydantic import BaseModel, StringConstraints, field_validator

# Control characters except tab and newline (descriptions may be multi-line).
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


class ItemIn(BaseModel):
    """Body of POST /items and PUT /items/{id}."""

    title: Annotated[str, StringConstraints(max_length=150)]
    description: Annotated[str, StringConstraints(max_length=2000)] | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        v = _CONTROL.sub(" ", v).replace("\n", " ").strip()
        if not v:
            raise ValueError("Enter a title.")
        return v

    @field_validator("description")
    @classmethod
    def clean_description(cls, v: str | None) -> str | None:
        v = _CONTROL.sub(" ", v or "").strip()
        return v or None


class ItemOut(BaseModel):
    """The app's Item type (src/types/index.ts in sphnix-mobile)."""

    id: int
    title: str
    description: str | None
    createdAt: str  # ISO 8601 in TZ_OFFSET, e.g. 2026-11-29T19:01:34+08:00
    updatedAt: str


class ItemList(BaseModel):
    data: list[ItemOut]
