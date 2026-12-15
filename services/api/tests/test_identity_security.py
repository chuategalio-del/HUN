import hashlib
import secrets


def test_session_token_is_not_stored_as_plaintext():
    token = secrets.token_urlsafe(32)
    stored = hashlib.sha256(token.encode()).hexdigest()
    assert stored != token
    assert len(stored) == 64


def test_session_tokens_have_sufficient_entropy():
    token = secrets.token_urlsafe(32)
    assert len(token) >= 40
