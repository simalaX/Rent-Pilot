import hashlib
import hmac
import secrets

from app.config import settings


def new_token() -> str:
    """A 256-bit random token. Only its keyed hash is ever stored."""
    return secrets.token_urlsafe(32)


def hash_token(purpose: str, token: str) -> str:
    """Keyed hash so a leaked database cannot be used to open links. The purpose keeps invites and share links apart."""
    key = settings.jwt_secret_key.encode()
    return hmac.new(key, f"{purpose}:{token}".encode(), hashlib.sha256).hexdigest()
