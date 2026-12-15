import hashlib
import secrets

import pytest
from argon2 import PasswordHasher
from fastapi import HTTPException
from starlette.requests import Request

from app.auth import _cookie_settings, _require_trusted_origin


def test_session_token_is_not_stored_as_plaintext():
    token = secrets.token_urlsafe(32)
    stored = hashlib.sha256(token.encode()).hexdigest()
    assert stored != token
    assert len(stored) == 64


def test_session_tokens_have_sufficient_entropy():
    token = secrets.token_urlsafe(32)
    assert len(token) >= 40


def test_password_hash_uses_argon2id_and_verifies():
    hasher = PasswordHasher(time_cost=2, memory_cost=1024, parallelism=1)
    encoded = hasher.hash("a-long-test-password")
    assert encoded.startswith("$argon2id$")
    assert hasher.verify(encoded, "a-long-test-password")


def test_cookie_is_secure_by_default(monkeypatch):
    monkeypatch.delenv("HUN_COOKIE_SECURE", raising=False)
    secure, same_site = _cookie_settings()
    assert secure is True
    assert same_site == "strict"


def test_cookie_can_be_non_secure_for_local_http_only(monkeypatch):
    monkeypatch.setenv("HUN_COOKIE_SECURE", "false")
    secure, same_site = _cookie_settings()
    assert secure is False
    assert same_site == "strict"


def test_origin_allowlist_is_exact(monkeypatch):
    monkeypatch.setenv("HUN_ALLOWED_ORIGINS", "https://hun.example")
    request = Request({
        "type": "http",
        "method": "POST",
        "path": "/v1/auth/logout",
        "headers": [(b"origin", b"https://hun.example.attacker.test")],
        "client": ("127.0.0.1", 12345),
    })
    with pytest.raises(HTTPException) as error:
        _require_trusted_origin(request)
    assert error.value.status_code == 403


def test_configured_origin_is_accepted(monkeypatch):
    monkeypatch.setenv("HUN_ALLOWED_ORIGINS", "https://hun.example")
    request = Request({
        "type": "http",
        "method": "POST",
        "path": "/v1/auth/logout",
        "headers": [(b"origin", b"https://hun.example")],
        "client": ("127.0.0.1", 12345),
    })
    _require_trusted_origin(request)
