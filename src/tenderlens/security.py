"""Authentication, MFA, CSRF, rate limiting, RBAC and audit helpers."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta
from typing import Any

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .config import settings
from .db import get_db
from .models import PRIVILEGED, now

_ph = PasswordHasher()
_DUMMY = _ph.hash("not-a-real-password")
MIN_PASSWORD = 10
MAX_FAILED = 5
LOCK_MINUTES = 15

# capability -> roles allowed
CAPS: dict[str, set[str]] = {
    "signed_in": {"user", "analyst", "contributor", "moderator", "admin"},
    "analyst_tools": {"analyst", "moderator", "admin"},
    "observe": {"contributor", "moderator", "admin"},
    "moderate": {"moderator", "admin"},
    "ingest": {"admin"},
    "admin": {"admin"},
}


def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(pw: str, h: str | None) -> bool:
    try:
        return _ph.verify(h or _DUMMY, pw) and h is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_problems(pw: str) -> str | None:
    if len(pw) < MIN_PASSWORD:
        return f"Password must be at least {MIN_PASSWORD} characters"
    if pw.lower() in {"password123", "1234567890", "qwertyuiop"}:
        return "That password is too common"
    return None


# --- secrets at rest (TOTP seeds)
def _fernet() -> Fernet:
    key = base64.urlsafe_b64encode(hashlib.sha256(("tl-fernet:" + settings.secret_key).encode()).digest())
    return Fernet(key)


def encrypt(s: str) -> str:
    return _fernet().encrypt(s.encode()).decode()


def decrypt(s: str) -> str | None:
    try:
        return _fernet().decrypt(s.encode()).decode()
    except InvalidToken:
        return None


def new_totp_secret() -> str:
    return pyotp.random_base32()


def verify_totp(user: m.User, code: str) -> bool:
    secret = decrypt(user.totp_secret) if user.totp_secret else None
    return bool(secret and code.strip().isdigit() and pyotp.TOTP(secret).verify(code.strip(), valid_window=1))


def totp_uri(user: m.User, secret: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="TenderLens")


# --- CSRF
def csrf_token(request: Request) -> str:
    tok = request.session.get("csrf")
    if not tok:
        tok = secrets.token_urlsafe(32)
        request.session["csrf"] = tok
    return str(tok)


async def csrf_protect(request: Request) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    sent = request.headers.get("x-csrf-token")
    if not sent:
        form = await request.form()
        sent = str(form.get("csrf_token") or "")
    expected = request.session.get("csrf")
    if not expected or not sent or not hmac.compare_digest(str(expected), sent):
        raise HTTPException(403, "CSRF token missing or invalid")


# --- rate limiting (in-memory, per process; see docs/SECURITY.md for the multi-instance caveat)
class RateLimiter:
    def __init__(self) -> None:
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window: int = 60) -> bool:
        t = time.monotonic()
        q = self.hits[key]
        while q and q[0] <= t - window:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(t)
        return True

    def reset(self) -> None:
        self.hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# --- users / RBAC
class NeedLogin(Exception):
    def __init__(self, next_url: str) -> None:
        self.next_url = next_url


class Forbidden(Exception):
    pass


def session_user(request: Request, db: Session, require_mfa: bool = True) -> m.User | None:
    uid = request.session.get("uid")
    if not uid:
        return None
    if require_mfa and not request.session.get("mfa_ok"):
        return None
    u = db.get(m.User, uid)
    return u if u and u.is_active else None


def current_user(request: Request, db: Session = Depends(get_db)) -> m.User | None:
    return session_user(request, db)


def require(cap: str):  # type: ignore[no-untyped-def]
    def dep(request: Request, db: Session = Depends(get_db)) -> m.User:
        user = session_user(request, db)
        if user is None:
            if request.url.path.startswith("/api/"):
                raise HTTPException(401, "Authentication required")
            raise NeedLogin(request.url.path + (("?" + request.url.query) if request.url.query else ""))
        if user.role not in CAPS[cap]:
            if request.url.path.startswith("/api/"):
                raise HTTPException(403, "Forbidden")
            raise Forbidden()
        return user
    return dep


def needs_mfa(user: m.User) -> bool:
    return user.role in PRIVILEGED


def audit(db: Session, request: Request | None, actor: m.User | None, action: str, target: str = "", detail: str = "",
          label: str = "") -> None:
    db.add(m.AuditLog(actor_id=actor.id if actor else None, actor_label=(actor.email if actor else label)[:255], action=action,
                      target=target[:120], detail=detail[:2000], ip=client_ip(request) if request else ""))
    db.commit()


def register_failure(db: Session, user: m.User) -> None:
    user.failed_logins += 1
    if user.failed_logins >= MAX_FAILED:
        user.locked_until = now() + timedelta(minutes=LOCK_MINUTES)
        user.failed_logins = 0
    db.commit()


def is_locked(user: m.User) -> bool:
    return bool(user.locked_until and user.locked_until > now())


# --- API keys
def new_api_key() -> tuple[str, str, str]:
    raw = "tl_" + secrets.token_urlsafe(32)
    return raw, raw[:11], hashlib.sha256(raw.encode()).hexdigest()


def api_key_user(request: Request, db: Session) -> m.User | None:
    raw = request.headers.get("x-api-key", "")
    if not raw.startswith("tl_"):
        return None
    k = db.scalar(select(m.ApiKey).where(m.ApiKey.prefix == raw[:11], m.ApiKey.revoked.is_(False)))
    if k and hmac.compare_digest(k.key_hash, hashlib.sha256(raw.encode()).hexdigest()):
        u = db.get(m.User, k.user_id)
        return u if u and u.is_active else None
    return None


def security_headers() -> dict[str, Any]:
    return {
        "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                                   "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
        "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    }
