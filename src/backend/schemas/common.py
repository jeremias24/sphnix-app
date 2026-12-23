from pydantic import BaseModel


class ErrorOut(BaseModel):
    """Every error: {"errors": "<message>"} (main.py). Validation errors add `fields`."""

    errors: str
    fields: dict[str, str] | None = None


def errors(*codes: int) -> dict:
    """`responses=` for a route: documents these status codes as ErrorOut."""
    return {code: {"model": ErrorOut} for code in codes}
