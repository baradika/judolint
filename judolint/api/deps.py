"""FastAPI dependencies: database sessions, services, worker, and auth."""

from __future__ import annotations

from typing import Iterator

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..db import get_session_factory
from ..jobs.worker import JobWorker
from ..services import Services

_bearer = HTTPBearer(auto_error=False)


def get_session() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def get_services(request: Request) -> Services:
    return request.app.state.services


def get_worker(request: Request) -> JobWorker:
    return request.app.state.worker


def require_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    token = request.app.state.settings.api_auth_token
    if not token:
        return
    if credentials is None or credentials.credentials != token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="token autentikasi tidak valid",
            headers={"WWW-Authenticate": "Bearer"},
        )
