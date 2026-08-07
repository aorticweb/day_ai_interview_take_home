"""FastAPI dependencies.

The API layer never builds concrete storage/assigner objects: the composition
root (``main.py``) installs a ``service_provider`` generator on ``app.state``,
and this dependency simply resolves one service per request from it.
"""

from typing import Iterator

from fastapi import Request

from secret_santa.services.secret_santa import SecretSantaService


def get_service(request: Request) -> Iterator[SecretSantaService]:
    yield from request.app.state.service_provider()
