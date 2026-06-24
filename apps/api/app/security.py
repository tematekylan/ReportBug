import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from app.config import settings

ALGORITHM = "HS256"


def _fernet() -> Fernet:
    key = settings.master_encryption_key.encode()
    if len(key) != 44 or not key.endswith(b"="):
        digest = hashlib.sha256(key).digest()
        key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_api_key(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt_api_key(encrypted: str) -> str:
    try:
        return _fernet().decrypt(encrypted.encode()).decode()
    except InvalidToken as e:
        raise ValueError("Invalid encrypted key") from e


def create_access_token(user_id: str, email: str, expires_hours: int = 24 * 7) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=expires_hours),
    }
    return jwt.encode(payload, settings.internal_api_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.internal_api_secret, algorithms=[ALGORITHM])
    except JWTError as e:
        raise ValueError("Invalid token") from e


def generate_project_key() -> str:
    return f"rb_{secrets.token_urlsafe(24)}"
