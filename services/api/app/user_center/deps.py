"""FastAPI 依赖：数据库会话与身份认证上下文。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .auth_service import authenticate_token
from .errors import UCError
from .models import UCToken, UCUser

bearer_scheme = HTTPBearer(auto_error=False, scheme_name="BearerToken", description="Bearer <access_token>")

# 单条报告删除时的派生数据清理钩子（F_REPORT P2-4）。
# 第五阶段保持可独立运行，因此默认实现什么都不做；统一入口（app/main.py）在
# ai + user_center 同时启用时用 ``configure_report_cascade()`` 注入真实清理
# （见 app/integration/report_bridge.delete_derived_report）。
ReportCascade = Callable[[str, str], dict[str, int]]


def _noop_cascade(user_id: str, analysis_id: str) -> dict[str, int]:  # noqa: ARG001 - 默认无操作
    return {}


_report_cascade: ReportCascade = _noop_cascade


def configure_report_cascade(fn: ReportCascade | None) -> None:
    """由统一入口注入派生数据清理实现；传 None 恢复默认 no-op。"""
    global _report_cascade
    _report_cascade = fn or _noop_cascade


def report_cascade(user_id: str, analysis_id: str) -> dict[str, int]:
    """清理某条报告对应的派生数据（默认 no-op）。"""
    return _report_cascade(user_id, analysis_id)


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
