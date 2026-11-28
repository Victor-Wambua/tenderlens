"""Roles x endpoints. Expected codes are written out by hand from docs/SECURITY.md (permission table)."""
from __future__ import annotations

import pytest

from tenderlens import models as m
from tenderlens.db import SessionLocal

from .conftest import post

ROLES = [None, "user", "analyst", "contributor", "moderator", "admin"]
ALL, SIGNED, ANALYST_UP, MOD_UP, ADMIN = "all", "signed", "analyst_up", "mod_up", "admin"
ALLOWED = {
    ALL: {None, "user", "analyst", "contributor", "moderator", "admin"},
    SIGNED: {"user", "analyst", "contributor", "moderator", "admin"},
    ANALYST_UP: {"analyst", "moderator", "admin"},
    MOD_UP: {"moderator", "admin"},
    ADMIN: {"admin"},
}
GETS = [
    ("/", ALL), ("/tenders", ALL), ("/tenders/1", ALL), ("/contracts", ALL), ("/contracts/7", ALL), ("/suppliers", ALL), ("/suppliers/1", ALL),
    ("/entities", ALL), ("/entities/1", ALL), ("/analytics", ALL), ("/map", ALL), ("/projects/1", ALL), ("/indicators", ALL), ("/indicators/I3", ALL),
    ("/sources", ALL), ("/opportunities", ALL), ("/corrections", ALL), ("/about", ALL), ("/healthz", ALL), ("/api/v1/tenders", ALL),
    ("/api/v1/analytics", ALL), ("/w", SIGNED), ("/w/saved", SIGNED), ("/w/collections", SIGNED), ("/w/alerts", SIGNED), ("/w/watchlist", SIGNED), ("/w/field", SIGNED),
    ("/w/search", ANALYST_UP), ("/w/compare", ANALYST_UP), ("/w/reports", ANALYST_UP), ("/w/exports", ANALYST_UP),
    ("/w/corrections", MOD_UP), ("/w/ingestion", ADMIN), ("/w/users", ADMIN), ("/w/audit", ADMIN),
]


@pytest.mark.parametrize("path,rule", GETS)
@pytest.mark.parametrize("role", ROLES)
def test_get_access(as_role, role, path, rule):
    r = as_role(role).get(path, follow_redirects=False)
    if role in ALLOWED[rule]:
        assert r.status_code == 200, (role, path, r.status_code)
    elif role is None:
        assert r.status_code == 303 and r.headers["location"].startswith("/signin?next="), (role, path)
    else:
        assert r.status_code == 403, (role, path, r.status_code)


EXPORTS = [("/export/tenders.csv", ANALYST_UP), ("/export/tenders.json", ANALYST_UP), ("/api/v1/export/tenders.csv", ANALYST_UP)]


@pytest.mark.parametrize("path,rule", EXPORTS)
@pytest.mark.parametrize("role", ROLES)
def test_export_access(as_role, role, path, rule):
    r = as_role(role).get(path)
    assert r.status_code == (200 if role in ALLOWED[rule] else 401 if role is None else 403), (role, path)
    if r.status_code == 200:
        assert "licence status" in r.text.lower()


@pytest.mark.parametrize("role", ROLES)
def test_full_export_is_blocked_for_everyone_while_flag_is_off(as_role, role):
    r = as_role(role).get("/api/v1/export/full.json")
    assert r.status_code == (401 if role is None else 403)
    if role == "admin":
        assert "Commercial exports are disabled" in r.json()["detail"]


def test_full_export_works_only_when_flag_is_on(as_role):
    from tenderlens.config import settings
    settings.commercial_exports = True
    try:
        r = as_role("analyst").get("/api/v1/export/full.json")
        assert r.status_code == 200 and "licence_note" in r.json()["meta"] and len(r.json()["tenders"]) == 46
    finally:
        settings.commercial_exports = False


@pytest.fixture()
def open_correction(app_db):
    with SessionLocal() as db:
        c = m.Correction(record_type="tender", record_id=1, kind="wrong-value", description="Title has a typo in it", proposed_field="title",
                         proposed_value="Fixed", contact_email="a@b.test")
        db.add(c)
        db.commit()
        return c.id


POSTS = [
    ("/w/corrections/{cid}/decide", {"decision": "accept", "reason": "verified"}, MOD_UP),
    ("/w/users/1/role", {"role": "user"}, ADMIN),
    ("/w/users/1/active", {"active": "1"}, ADMIN),
    ("/w/indicators/recompute", {}, ADMIN),
    ("/w/field/1/decide", {"decision": "approve"}, MOD_UP),
    ("/w/projects/1/inspection", {"inspected_on": "2026-11-01", "finding": "Site visited, work ongoing", "document_ref": "DOC-1"}, MOD_UP),
    ("/w/reports", {"collection_id": "1"}, ANALYST_UP),
    ("/w/saved", {"name": "n", "qs": "q=x"}, SIGNED),
    ("/w/collections", {"name": "c"}, SIGNED),
    ("/w/alerts", {"county": "Nyeri"}, SIGNED),
    ("/w/watchlist", {"item_type": "tender", "item_id": "1"}, SIGNED),
    ("/account/apikeys", {"label": "k"}, ANALYST_UP),
]


@pytest.mark.parametrize("path,data,rule", POSTS)
@pytest.mark.parametrize("role", ROLES)
def test_post_access(as_role, open_correction, role, path, data, rule):
    c = as_role(role)
    r = post(c, path.format(cid=open_correction), data)
    if role in ALLOWED[rule]:
        assert r.status_code in {200, 303, 404, 422}, (role, path, r.status_code)   # authorised: any business outcome except 401/403
        assert r.status_code != 403
    elif role is None:
        assert r.status_code == 303 and "/signin" in r.headers["location"], (role, path, r.status_code)
    else:
        assert r.status_code == 403, (role, path, r.status_code)


def test_privileged_role_without_mfa_cannot_reach_workspace(client, db):
    from tenderlens.security import hash_password
    from .conftest import PASSWORD, csrf_of
    db.add(m.User(email="fresh-analyst@example.test", name="F", role="analyst", password_hash=hash_password(PASSWORD)))
    db.commit()
    r = client.post("/signin", data={"email": "fresh-analyst@example.test", "password": PASSWORD, "csrf_token": csrf_of(client)}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/account"
    for p in ("/w", "/w/search", "/export/tenders.csv"):
        assert client.get(p, follow_redirects=False).status_code in {303, 401}, p
    assert "requires two-step verification" in client.get("/account").text


def test_deactivated_user_session_is_rejected(as_role, db):
    c = as_role("analyst")
    assert c.get("/w/search").status_code == 200
    db.query(m.User).filter_by(email="analyst@example.test").update({"is_active": False})
    db.commit()
    assert c.get("/w/search", follow_redirects=False).status_code == 303


def test_idor_other_users_collections_reports_and_saved_searches(as_role, db):
    a = as_role("analyst")
    r = post(a, "/w/collections", {"name": "mine"})
    cid = int(r.headers["location"].rsplit("/", 1)[1])
    post(a, "/w/collections/add", {"collection_id": cid, "item_type": "tender", "item_id": 1})
    rr = post(a, "/w/reports", {"collection_id": cid})
    rid = int(rr.headers["location"].rsplit("/", 1)[1])
    post(a, "/w/saved", {"name": "s", "qs": "county=Nyeri"})
    sid = db.query(m.SavedSearch).one().id
    other = as_role("user")
    assert other.get(f"/w/collections/{cid}").status_code == 404
    assert post(other, f"/w/collections/{cid}/delete").status_code == 404
    assert post(other, "/w/collections/add", {"collection_id": cid, "item_type": "tender", "item_id": 2}).status_code == 404
    assert post(other, f"/w/saved/{sid}/delete").status_code == 404
    third = as_role("contributor")
    assert third.get(f"/w/reports/{rid}").status_code == 403    # not an analyst at all
    assert as_role("moderator").get(f"/w/reports/{rid}").status_code == 200   # editors may review
    assert db.query(m.SavedSearch).count() == 1 and db.query(m.Collection).count() == 1


def test_api_keys_bind_to_owner_and_can_be_revoked(as_role, db):
    from .conftest import csrf_of
    a = as_role("analyst")
    r = post(a, "/account/apikeys", {"label": "ci"})
    assert r.status_code == 303
    key = a.get("/account").text.split('id="new-key">')[1].split("<")[0]
    assert key.startswith("tl_") and key not in a.get("/account").text   # shown once
    from fastapi.testclient import TestClient

    from tenderlens.app import app
    anon = TestClient(app)
    assert anon.get("/api/v1/export/tenders.csv", headers={"X-API-Key": key}).status_code == 200
    assert anon.get("/api/v1/export/tenders.csv", headers={"X-API-Key": key + "x"}).status_code == 401
    stored = db.query(m.ApiKey).one()
    assert stored.key_hash != key and key not in stored.key_hash
    other = as_role("admin")
    assert post(other, f"/account/apikeys/{stored.id}/revoke").status_code == 404
    assert post(a, f"/account/apikeys/{stored.id}/revoke").status_code == 303
    assert anon.get("/api/v1/export/tenders.csv", headers={"X-API-Key": key}).status_code == 401
    del csrf_of


def test_user_role_key_cannot_export(as_role, db):
    from fastapi.testclient import TestClient

    from tenderlens.app import app
    from tenderlens.security import new_api_key
    raw, prefix, h = new_api_key()
    uid = db.query(m.User).filter_by(role="user").one().id
    db.add(m.ApiKey(user_id=uid, prefix=prefix, key_hash=h))
    db.commit()
    assert TestClient(app).get("/api/v1/export/tenders.csv", headers={"X-API-Key": raw}).status_code == 403
