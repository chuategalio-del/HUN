import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

import redis
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
import psycopg
from psycopg.rows import dict_row

router = APIRouter(prefix="/v1/auth", tags=["identity"])
_password_hasher = PasswordHasher()
COOKIE_NAME = "hun_founder_session"
SESSION_HOURS = 12


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)


def _database_url() -> str:
    value = os.environ.get("DATABASE_URL", "")
    return value.replace("postgresql+psycopg://", "postgresql://", 1)


def _connect():
    dsn = _database_url()
    if not dsn:
        raise HTTPException(status_code=503, detail="Identity database is not configured")
    return psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5)


def _allowed_origins() -> set[str]:
    raw = os.environ.get("HUN_ALLOWED_ORIGINS", "http://localhost:3000")
    return {item.strip().rstrip("/") for item in raw.split(",") if item.strip()}


def _require_trusted_origin(request: Request) -> None:
    origin = request.headers.get("origin", "").rstrip("/")
    if not origin or origin not in _allowed_origins():
        raise HTTPException(status_code=403, detail="Untrusted request origin")


def _rate_limit(request: Request, email: str) -> str:
    client_ip = request.client.host if request.client else "unknown"
    identity = hashlib.sha256(f"{client_ip}:{email.lower()}".encode()).hexdigest()
    key = f"hun:identity:login:{identity}"
    try:
        client = redis.Redis.from_url(
            os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=True,
        )
        count = client.incr(key)
        if count == 1:
            client.expire(key, 900)
        if count > 8:
            raise HTTPException(status_code=429, detail="Too many login attempts. Try again later.")
        return key
    except HTTPException:
        raise
    except redis.RedisError:
        raise HTTPException(status_code=503, detail="Identity rate limiter is unavailable")


def _cookie_settings() -> tuple[bool, str]:
    secure = os.environ.get("HUN_COOKIE_SECURE", "true").lower() == "true"
    return secure, "strict"


@router.post("/login")
def login(payload: LoginInput, request: Request, response: Response):
    _require_trusted_origin(request)
    normalized_email = str(payload.email).strip().lower()
    rate_key = _rate_limit(request, normalized_email)

    with _connect() as conn:
        user = conn.execute(
            """
            SELECT id, email, password_hash, role, is_active
            FROM hun_users
            WHERE email = %s
            """,
            (normalized_email,),
        ).fetchone()

        # Verify a fixed dummy hash for unknown accounts to reduce timing-based enumeration.
        if user is None:
            dummy_hash = os.environ.get("HUN_DUMMY_PASSWORD_HASH", "")
            if dummy_hash:
                try:
                    _password_hasher.verify(dummy_hash, payload.password)
                except (VerifyMismatchError, InvalidHashError):
                    pass
            raise HTTPException(status_code=401, detail="Invalid email or password")

        try:
            valid = _password_hasher.verify(user["password_hash"], payload.password)
        except (VerifyMismatchError, InvalidHashError):
            valid = False

        if not valid or not user["is_active"] or user["role"] != "founder":
            raise HTTPException(status_code=401, detail="Invalid email or password")

        if _password_hasher.check_needs_rehash(user["password_hash"]):
            conn.execute(
                "UPDATE hun_users SET password_hash = %s WHERE id = %s",
                (_password_hasher.hash(payload.password), user["id"]),
            )

        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        expires_at = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
        conn.execute(
            """
            INSERT INTO hun_sessions (user_id, token_hash, expires_at)
            VALUES (%s, %s, %s)
            """,
            (user["id"], token_hash, expires_at),
        )

    try:
        redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0")).delete(rate_key)
    except redis.RedisError:
        pass

    secure, same_site = _cookie_settings()
    response.set_cookie(
        key=COOKIE_NAME,
        value=raw_token,
        max_age=SESSION_HOURS * 3600,
        httponly=True,
        secure=secure,
        samesite=same_site,
        path="/",
    )
    return {"authenticated": True, "user": {"email": user["email"], "role": user["role"]}}


@router.get("/me")
def current_identity(request: Request):
    raw_token = request.cookies.get(COOKIE_NAME)
    if not raw_token:
        raise HTTPException(status_code=401, detail="Authentication required")
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT u.email, u.role
            FROM hun_sessions s
            JOIN hun_users u ON u.id = s.user_id
            WHERE s.token_hash = %s
              AND s.expires_at > now()
              AND u.is_active = true
              AND u.role = 'founder'
            """,
            (token_hash,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return {"authenticated": True, "user": row}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response):
    _require_trusted_origin(request)
    raw_token = request.cookies.get(COOKIE_NAME)
    if raw_token:
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        with _connect() as conn:
            conn.execute("DELETE FROM hun_sessions WHERE token_hash = %s", (token_hash,))
    secure, same_site = _cookie_settings()
    response.delete_cookie(
        key=COOKIE_NAME, path="/", httponly=True, secure=secure, samesite=same_site
    )
    return response
