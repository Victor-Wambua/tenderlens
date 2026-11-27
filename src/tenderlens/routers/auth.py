"""Sign-in, TOTP step-up, sign-up, sign-out and account security."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..config import settings
from ..db import get_db
from ..security import (
    audit,
    csrf_protect,
    decrypt,
    encrypt,
    hash_password,
    is_locked,
    limiter,
    needs_mfa,
    new_api_key,
    new_totp_secret,
    password_problems,
    register_failure,
    require,
    session_user,
    totp_uri,
    verify_password,
    verify_totp,
)
from ..web import flash, render

router = APIRouter(dependencies=[Depends(csrf_protect)])
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,200}\.[^@\s]{2,}$")


def safe_next(n: str | None) -> str:
    return n if n and n.startswith("/") and not n.startswith("//") and "\\" not in n else "/w"


def _ip(request: Request) -> str:
    return request.client.host if request.client else "x"


def start_session(request: Request, uid: int, mfa_ok: bool) -> None:
    keep = {k: request.session[k] for k in ("flash",) if k in request.session}
    request.session.clear()
    request.session.update(keep)
    request.session["uid"], request.session["mfa_ok"] = uid, mfa_ok


@router.get("/signin", response_class=HTMLResponse)
def signin_form(request: Request, db: Session = Depends(get_db), next: str = "/w") -> HTMLResponse:
    return render(request, db, "signin.html", next=safe_next(next), errors=[], email="")


@router.post("/signin", response_class=HTMLResponse)
def signin(request: Request, db: Session = Depends(get_db), email: str = Form(""), password: str = Form(""), next: str = Form("/w")):
    if not limiter.allow(f"login:{_ip(request)}", settings.login_rate_limit):
        raise HTTPException(429, "Too many sign-in attempts. Try again in a minute.")
    email = email.strip().lower()
    user = db.scalar(select(m.User).where(m.User.email == email))
    generic = "Email or password is incorrect, or the account is temporarily locked."
    if user is not None and is_locked(user):
        audit(db, request, None, "login.locked", email)
        return render(request, db, "signin.html", status=401, next=safe_next(next), errors=[generic], email=email)
    ok = verify_password(password, user.password_hash if user else None)
    if not ok or user is None or not user.is_active:
        if user is not None:
            register_failure(db, user)
        audit(db, request, None, "login.failed", email)
        return render(request, db, "signin.html", status=401, next=safe_next(next), errors=[generic], email=email)
    user.failed_logins = 0
    db.commit()
    nxt = safe_next(next)
    if user.totp_enabled:
        request.session.clear()
        request.session["pre_uid"], request.session["next"] = user.id, nxt
        return RedirectResponse("/signin/verify", 303)
    if needs_mfa(user):
        start_session(request, user.id, False)
        flash(request, "Two-step verification is required for your role. Set it up now to continue.", "bad")
        return RedirectResponse("/account", 303)
    start_session(request, user.id, True)
    audit(db, request, user, "login.ok")
    return RedirectResponse(nxt, 303)


@router.get("/signin/verify", response_class=HTMLResponse)
def verify_form(request: Request, db: Session = Depends(get_db)):
    if not request.session.get("pre_uid"):
        return RedirectResponse("/signin", 303)
    return render(request, db, "verify.html", errors=[])


@router.post("/signin/verify", response_class=HTMLResponse)
def verify(request: Request, db: Session = Depends(get_db), code: str = Form("")):
    uid = request.session.get("pre_uid")
    if not uid:
        return RedirectResponse("/signin", 303)
    if not limiter.allow(f"totp:{uid}", 8, 300):
        raise HTTPException(429, "Too many attempts")
    user = db.get(m.User, uid)
    if user is None or not verify_totp(user, code):
        audit(db, request, user, "login.totp_failed")
        return render(request, db, "verify.html", status=401, errors=["That code is not valid. Check the code and your device clock."])
    nxt = request.session.get("next", "/w")
    start_session(request, user.id, True)
    audit(db, request, user, "login.ok", detail="totp")
    return RedirectResponse(safe_next(nxt), 303)


@router.get("/signup", response_class=HTMLResponse)
def signup_form(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return render(request, db, "signup.html", errors=[], form={})


@router.post("/signup", response_class=HTMLResponse)
def signup(request: Request, db: Session = Depends(get_db), name: str = Form(""), email: str = Form(""), password: str = Form(""),
           terms: str = Form("")):
    if not limiter.allow(f"signup:{_ip(request)}", 10, 3600):
        raise HTTPException(429, "Too many sign-ups from this address")
    email = email.strip().lower()
    errs = []
    if not name.strip() or len(name) > 120:
        errs.append("Enter your name (up to 120 characters)")
    if not EMAIL.match(email):
        errs.append("Enter a valid email address")
    if (p := password_problems(password)):
        errs.append(p)
    if not terms:
        errs.append("You must accept the terms and the not-an-allegation statement")
    if not errs and db.scalar(select(m.User.id).where(m.User.email == email)):
        errs.append("An account with that email already exists")
    if errs:
        return render(request, db, "signup.html", status=422, errors=errs, form={"name": name, "email": email})
    user = m.User(email=email, name=name.strip(), password_hash=hash_password(password), role="user")
    db.add(user)
    db.commit()
    audit(db, request, user, "user.signup")
    start_session(request, user.id, True)
    flash(request, "Welcome to TenderLens. Your account is ready.")
    return RedirectResponse("/w", 303)


@router.post("/signout")
def signout(request: Request, db: Session = Depends(get_db)):
    user = session_user(request, db)
    if user:
        audit(db, request, user, "logout")
    request.session.clear()
    return RedirectResponse("/", 303)


@router.get("/account", response_class=HTMLResponse)
def account(request: Request, db: Session = Depends(get_db)):
    uid = request.session.get("uid")
    user = db.get(m.User, uid) if uid else None
    if not user:
        return RedirectResponse("/signin?next=/account", 303)
    secret = None
    if not user.totp_enabled:
        pend = request.session.get("totp_pending")
        if not pend:
            pend = new_totp_secret()
            request.session["totp_pending"] = pend
        secret = pend
    keys = list(db.scalars(select(m.ApiKey).where(m.ApiKey.user_id == user.id).order_by(m.ApiKey.id)))
    return render(request, db, "account.html", acct=user, secret=secret, uri=totp_uri(user, secret) if secret else "", keys=keys,
                  forced=needs_mfa(user) and not request.session.get("mfa_ok"), errors=[], new_key=request.session.pop("new_key", None))


@router.post("/account/totp")
def enrol_totp(request: Request, db: Session = Depends(get_db), code: str = Form("")):
    uid = request.session.get("uid")
    user = db.get(m.User, uid) if uid else None
    if not user:
        return RedirectResponse("/signin", 303)
    secret = request.session.get("totp_pending")
    import pyotp
    if not secret or not code.strip().isdigit() or not pyotp.TOTP(secret).verify(code.strip(), valid_window=1):
        flash(request, "That code did not match. Try the current code from your authenticator app.", "bad")
        return RedirectResponse("/account", 303)
    user.totp_secret, user.totp_enabled = encrypt(secret), True
    db.commit()
    request.session.pop("totp_pending", None)
    request.session["mfa_ok"] = True
    audit(db, request, user, "mfa.enrolled")
    flash(request, "Two-step verification is on.")
    return RedirectResponse("/account", 303)


@router.post("/account/apikeys")
def create_key(request: Request, db: Session = Depends(get_db), user: m.User = Depends(require("analyst_tools")), label: str = Form("")):
    raw, prefix, h = new_api_key()
    db.add(m.ApiKey(user_id=user.id, prefix=prefix, key_hash=h, label=label.strip()[:80]))
    db.commit()
    audit(db, request, user, "apikey.created", prefix)
    request.session["new_key"] = raw
    return RedirectResponse("/account", 303)


@router.post("/account/apikeys/{kid}/revoke")
def revoke_key(kid: int, request: Request, db: Session = Depends(get_db), user: m.User = Depends(require("analyst_tools"))):
    k = db.get(m.ApiKey, kid)
    if k is None or k.user_id != user.id:
        raise HTTPException(404)
    k.revoked = True
    db.commit()
    audit(db, request, user, "apikey.revoked", k.prefix)
    return RedirectResponse("/account", 303)


__all__ = ["router", "decrypt"]
