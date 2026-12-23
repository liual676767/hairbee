"""密码哈希与访问令牌（纯标准库实现，无额外三方依赖）。"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass

from .config import get_uc_config

PBKDF2_ITERATIONS = 260_000
PBKDF2_PREFIX = "pbkdf2_sha256"
JWT_ISSUER = "hairbee-user-center"
JWT_ALG = "HS256"


class TokenError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return "$".join(
        [
            PBKDF2_PREFIX,
            str(PBKDF2_ITERATIONS),
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(digest).decode("ascii"),
        ]
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        prefix, iterations_raw, salt_raw, digest_raw = encoded.split("$")
        if prefix != PBKDF2_PREFIX:
            return False
        iterations = int(iterations_raw)
        salt = base64.urlsafe_b64decode(salt_raw.encode("ascii"))
        expected = base64.urlsafe_b64decode(digest_raw.encode("ascii"))
    except (ValueError, TypeError):
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _sign(signing_input: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return _b64url_encode(digest)


def issue_access_token(subject: str, jti: str, ttl_seconds: int | None = None) -> tuple[str, int]:
    """签发 HS256 JWT，返回 (token, exp 秒级时间戳)。"""
    config = get_uc_config()
    now = int(time.time())
    ttl = int(ttl_seconds if ttl_seconds is not None else config.token_ttl_seconds)
    exp = now + ttl
    header = {"alg": JWT_ALG, "typ": "JWT"}
    payload = {"sub": subject, "jti": jti, "iat": now, "exp": exp, "iss": JWT_ISSUER}
    header_part = _b64url_encode(json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    payload_part = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signing_input = f"{header_part}.{payload_part}".encode("ascii")
    signature = _sign(signing_input, config.jwt_secret)
    return f"{header_part}.{payload_part}.{signature}", exp


@dataclass(frozen=True)
class TokenClaims:
    subject: str
    jti: str
    issued_at: int
    expires_at: int


def decode_access_token(token: str) -> TokenClaims:
    config = get_uc_config()
    try:
        header_part, payload_part, signature = token.split(".")
    except ValueError as exc:
        raise TokenError("TOKEN_INVALID", "登录凭证格式不正确") from exc
    signing_input = f"{header_part}.{payload_part}".encode("ascii")
    expected = _sign(signing_input, config.jwt_secret)
    if not hmac.compare_digest(signature, expected):
        raise TokenError("TOKEN_INVALID", "登录凭证校验失败")
    try:
        header = json.loads(_b64url_decode(header_part))
        payload = json.loads(_b64url_decode(payload_part))
    except (ValueError, json.JSONDecodeError) as exc:
        raise TokenError("TOKEN_INVALID", "登录凭证无法解析") from exc
    if header.get("alg") != JWT_ALG:
        raise TokenError("TOKEN_INVALID", "登录凭证签名算法不受支持")
    if payload.get("iss") != JWT_ISSUER:
        raise TokenError("TOKEN_INVALID", "登录凭证签发方不正确")
    subject = payload.get("sub")
    jti = payload.get("jti")
    exp = payload.get("exp")
    iat = payload.get("iat", 0)
    if not isinstance(subject, str) or not subject or not isinstance(jti, str) or not jti:
        raise TokenError("TOKEN_INVALID", "登录凭证缺少必要字段")
    if not isinstance(exp, int) or exp <= int(time.time()):
        raise TokenError("TOKEN_EXPIRED", "登录已过期，请重新登录")
    return TokenClaims(subject=subject, jti=jti, issued_at=int(iat), expires_at=exp)


def hash_verification_code(code: str) -> str:
    """验证码只保存 HMAC 摘要，不落明文。"""
    secret = get_uc_config().jwt_secret
    return hmac.new(secret.encode("utf-8"), code.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_invite_code(length: int = 8) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(length))
