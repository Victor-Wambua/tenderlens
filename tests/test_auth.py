from __future__ import annotations

import pyotp
import pytest
from fastapi.testclient import TestClient

from tenderlens import models as m
from tenderlens.app import app
from tenderlens.config import settings
from tenderlens.security import hash_password, limiter, password_problems, verify_password

from .conftest import PASSWORD, TOTP_SECRET, csrf_of, login, post


def signin(c, email, pw, nxt="/w"):
    return c.post("/signin", data={"email": email, "password": pw, "csrf_token": csrf_of(c), "next": nxt}, follow_redirects=False)


def test_password_hashing_is_argon2_and_verifies():
    h = hash_password("a-long-enough-passphrase")
    assert h.startswith("$argon2") and "a-long-enough" not in h
    assert verify_password("a-long-enough-passphrase", h) and not verify_password("wrong", h) and not verify_password("x", None)
    assert password_problems("short") and password_problems("password123") and password_problems("a-long-enough-passphrase") is None


def test_signup_validation_and_success(client, db):
    c = client
    bad = c.post("/signup", data={"name": "", "email": "nope", "password": "x", "csrf_token": csrf_of(c, "/signup")})
    assert bad.status_code == 422 and bad.text.count("<li>") >= 4
    dup = c.post("/signup", data={"name": "N", "email": "user@example.test", "password": PASSWORD, "terms": "1", "csrf_token": csrf_of(c, "/signup")})
    assert dup.status_code == 422 and "already exists" in dup.text
    ok = c.post("/signup", data={"name": "New Person", "email": "New@Example.test", "password": PASSWORD, "terms": "1", "csrf_token": csrf_of(c, "/signup")},
                follow_redirects=False)
    assert ok.status_code == 303 and ok.headers["location"] == "/w"
    u = db.query(m.User).filter_by(email="new@example.test").one()
    assert u.role == "user" and u.password_hash != PASSWORD
    assert c.get("/w").status_code == 200


def test_login_failures_are_generic_audited_and_lock_account(client, db):
    r = signin(client, "ghost@example.test", "whatever-pass")
    r2 = signin(client, "user@example.test", "bad-password-1")
    assert r.status_code == r2.status_code == 401 and "incorrect" in r.text and "incorrect" in r2.text
    for _ in range(5):
        signin(client, "user@example.test", "bad-password-x")
    locked = signin(client, "user@example.test", PASSWORD)
    assert locked.status_code == 401        # correct password refused while locked
    assert db.query(m.AuditLog).filter(m.AuditLog.action == "login.failed").count() == 6
    assert db.query(m.AuditLog).filter(m.AuditLog.action == "login.locked").count() == 2


def test_login_rate_limit(client):
    settings.login_rate_limit = 3
    try:
        codes = [signin(client, "x@example.test", "bad-password-1").status_code for _ in range(5)]
    finally:
        settings.login_rate_limit = 10
        limiter.reset()
    assert codes[:3] == [401, 401, 401] and codes[3:] == [429, 429]


def test_totp_required_wrong_and_right_code(client):
    r = signin(client, "admin@example.test", PASSWORD)
    assert r.status_code == 303 and r.headers["location"] == "/signin/verify"
    assert client.get("/w", follow_redirects=False).status_code == 303      # not signed in yet
    tok = csrf_of(client, "/signin/verify")
    bad = client.post("/signin/verify", data={"code": "000000", "csrf_token": tok})
    assert bad.status_code == 401 and "not valid" in bad.text
    assert client.get("/w", follow_redirects=False).status_code == 303
    good = client.post("/signin/verify", data={"code": pyotp.TOTP(TOTP_SECRET).now(), "csrf_token": csrf_of(client, "/signin/verify")}, follow_redirects=False)
    assert good.status_code == 303 and client.get("/w/users").status_code == 200


def test_totp_secret_is_encrypted_at_rest(db):
    u = db.query(m.User).filter_by(role="admin").one()
    assert u.totp_secret and TOTP_SECRET not in u.totp_secret and u.totp_enabled


def test_totp_enrolment_flow_for_new_privileged_user(client, db):
    db.add(m.User(email="newmod@example.test", name="NM", role="moderator", password_hash=hash_password(PASSWORD)))
    db.commit()
    r = signin(client, "newmod@example.test", PASSWORD)
    assert r.headers["location"] == "/account"
    page = client.get("/account").text
    secret = page.split('id="totp-secret">')[1].split("<")[0]
    assert client.get("/w/corrections", follow_redirects=False).status_code == 303
    wrong = post(client, "/account/totp", {"code": "123456"}, page="/account")
    assert wrong.status_code == 303 and client.get("/w/corrections", follow_redirects=False).status_code == 303
    ok = post(client, "/account/totp", {"code": pyotp.TOTP(secret).now()}, page="/account")
    assert ok.status_code == 303 and client.get("/w/corrections").status_code == 200
    assert db.query(m.User).filter_by(email="newmod@example.test").one().totp_enabled


@pytest.mark.parametrize("nxt,expected", [("//evil.example/x", "/w"), ("https://evil.example", "/w"), ("/\\evil", "/w"), ("/w/saved", "/w/saved")])
def test_next_parameter_cannot_redirect_off_site(client, nxt, expected):
    r = signin(client, "user@example.test", PASSWORD, nxt)
    assert r.status_code == 303 and r.headers["location"] == expected


def test_session_is_reset_on_login_and_cleared_on_logout(client):
    client.get("/signin")
    before = client.cookies.get("tl_session")
    signin(client, "user@example.test", PASSWORD)
    assert client.cookies.get("tl_session") != before
    assert client.get("/w").status_code == 200
    post(client, "/signout")
    assert client.get("/w", follow_redirects=False).status_code == 303


def test_cookie_flags(client):
    c = client.get("/signin").headers["set-cookie"].lower()
    assert "httponly" in c and "samesite=lax" in c
    assert "no-store" in client.get("/signin").headers["cache-control"].lower()


def test_signout_requires_csrf(as_role):
    c = as_role("user")
    assert c.post("/signout", follow_redirects=False).status_code == 403
    assert c.get("/w").status_code == 200
