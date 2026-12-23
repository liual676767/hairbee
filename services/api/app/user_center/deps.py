"""FastAPI 依赖：数据库会话与身份认证上下文。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .auth_service import authenticate_token
from .errors import UCError
from .models import UCToken, UCUser

bearer_scheme = HTTPBearer(auto_error=False, scheme_name="BearerToken", description="Bearer <access_token>")


@dataclass
class AuthContext:
    user: UCUser
    token: UCToken

    @property
    def user_id(self) -> str:
        return self.user.id


def get_session(request: Request) -> Iterator[Session]:
    database = request.app.state.db
    with database.session() as session:
        yield session


def _unauthorized(message: str = "请先登录") -> UCError:
    return UCError("AUTH_REQUIRED", message, 401, {"www_authenticate": "Bearer"})


def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise _unauthorized("请先登录后再操作")
    user, token_row = authenticate_token(session, credentials.credentials.strip())
    return AuthContext(user=user, token=token_row)
