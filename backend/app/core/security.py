from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta
from typing import Any


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${base64.urlsafe_b64encode(digest).decode('ascii')}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, salt, digest = stored_hash.split("$", 2)
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    expected = hash_password_with_salt(password, salt)
    return hmac.compare_digest(expected, digest)


def hash_password_with_salt(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return base64.urlsafe_b64encode(digest).decode("ascii")


def create_access_token(payload: dict[str, Any], secret: str, expires_minutes: int) -> str:
    expires_at = datetime.utcnow() + timedelta(minutes=expires_minutes)
    body = {**payload, "exp": int(expires_at.timestamp())}
    encoded_body = _b64(json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    signature = _sign(encoded_body, secret)
    return f"{encoded_body}.{signature}"


def decode_access_token(token: str, secret: str) -> dict[str, Any]:
    try:
        encoded_body, signature = token.rsplit(".", 1)
    except ValueError as exc:
        raise ValueError("invalid token") from exc
    expected = _sign(encoded_body, secret)
    if not hmac.compare_digest(expected, signature):
        raise ValueError("invalid token signature")
    try:
        payload = json.loads(_unb64(encoded_body).decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("invalid token payload") from exc
    if int(payload.get("exp") or 0) < int(datetime.utcnow().timestamp()):
        raise ValueError("token expired")
    return payload


def _sign(encoded_body: str, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), encoded_body.encode("ascii"), hashlib.sha256).digest()
    return _b64(digest)


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    padded = value + "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))
