from __future__ import annotations

import io

import pytest
from PIL import Image

from tenderlens import models as m
from tenderlens import uploads
from tenderlens.config import settings
from tenderlens.exports import csv_safe, to_csv
from tenderlens.uploads import UploadError, process_image

from .conftest import csrf_of, post

XSS = '<script>alert(1)</script><img src=x onerror=alert(2)>'


# ------------------------------------------------------------ CSRF
POST_TARGETS = [("/signin", {"email": "a@b.test", "password": "x"}), ("/signup", {"name": "a"}), ("/corrections", {"record_type": "tender"}),
                ("/signout", {}), ("/w/saved", {"name": "n"}), ("/w/collections", {"name": "n"}), ("/account/totp", {"code": "1"})]


@pytest.mark.parametrize("path,data", POST_TARGETS)
def test_post_without_csrf_token_is_refused(as_role, path, data):
    c = as_role("user")
    assert c.post(path, data=data, follow_redirects=False).status_code == 403
    assert c.post(path, data={**data, "csrf_token": "forged"}, follow_redirects=False).status_code == 403


def test_csrf_token_from_another_session_is_refused(as_role):
    victim, attacker = as_role("user"), as_role("user")
    tok = csrf_of(attacker, "/signin")
    assert victim.post("/w/collections", data={"name": "x", "csrf_token": tok}, follow_redirects=False).status_code == 403


def test_csrf_header_is_accepted_for_scripts(as_role):
    c = as_role("user")
    tok = csrf_of(c, "/signin")
    assert c.post("/w/collections", data={"name": "hdr"}, headers={"X-CSRF-Token": tok}, follow_redirects=False).status_code == 303


# ------------------------------------------------------------ XSS
def test_reflected_input_is_escaped(client):
    for url in (f"/tenders?q={XSS}", f"/corrections?record_id={XSS}&record_type={XSS}", f"/suppliers?q={XSS}", f"/contracts?q={XSS}",
                f"/tenders?county={XSS}&sector={XSS}", "/analytics?fy=%3Cscript%3E", f"/signin?next={XSS}"):
        html = client.get(url).text
        assert "<script>alert(1)" not in html and "onerror=alert(2)>" not in html, url


def test_stored_input_is_escaped_everywhere_it_renders(as_role, db):
    anon = as_role(None)
    r = post(anon, "/corrections", {"record_type": "tender", "record_id": "1", "kind": "other", "description": XSS + " plus text", "email": "x@y.test",
                                    "proposed_field": "title", "proposed_value": XSS})
    assert r.status_code == 303
    mod = as_role("moderator")
    q = mod.get("/w/corrections").text
    assert "<script>alert(1)" not in q and "&lt;script&gt;" in q
    cid = db.query(m.Correction).one().id
    assert post(mod, f"/w/corrections/{cid}/decide", {"decision": "accept", "reason": "test only"}).status_code == 303
    assert db.get(m.Tender, 1).title == XSS            # stored verbatim, escaped on output
    for url in ("/tenders", "/tenders/1", "/contracts", "/map", "/api/v1/tenders"):
        html = as_role(None).get(url).text
        assert "<script>alert(1)" not in html and "<img src=x onerror" not in html, url
    assert "<script>" not in mod.get("/w/corrections?status=accepted").text


def test_security_headers_present(client):
    h = client.get("/").headers
    csp = h["content-security-policy"]
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp and "unsafe-inline" not in csp
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY" and h["referrer-policy"]


def test_pages_have_no_inline_script_or_style_attributes(client):
    for url in ("/", "/tenders", "/contracts/7", "/analytics", "/map", "/indicators", "/sources"):
        html = client.get(url).text
        assert " style=" not in html and "<script>" not in html and " onclick=" not in html, url


# ------------------------------------------------------------ injection
@pytest.mark.parametrize("param", ["county", "sector", "category", "method", "status", "q", "entity_id", "supplier_id", "published_from", "value_min", "sort", "page"])
def test_sql_injection_attempts_are_inert(client, db, param):
    for payload in ("' OR '1'='1", "1; DROP TABLE tenders;--", "\" OR 1=1 --", "1 UNION SELECT 1,2,3--"):
        r = client.get("/tenders", params={param: payload})
        assert r.status_code == 200
    assert db.query(m.Tender).count() == 46
    assert "tenders found" in client.get("/tenders", params={"county": "' OR '1'='1"}).text
    assert client.get("/tenders", params={"county": "' OR '1'='1"}).text.count('class="folio">ocds-') == 0


def test_path_parameters_reject_non_integers(client):
    for p in ("/tenders/abc", "/contracts/1;drop", "/suppliers/-1", "/entities/99999", "/projects/x", "/indicators/I9"):
        assert client.get(p).status_code in {404, 422}


def test_csv_formula_injection_is_neutralised(as_role, db):
    db.query(m.Tender).filter_by(id=1).update({"title": "=HYPERLINK(\"http://evil\",\"x\")"})
    db.query(m.Tender).filter_by(id=2).update({"title": "+cmd|' /C calc'!A0"})
    db.commit()
    body = as_role("analyst").get("/export/tenders.csv").text
    assert "'=HYPERLINK" in body and "'+cmd" in body and ",=HYPERLINK" not in body
    assert csv_safe("@SUM(1)") == "'@SUM(1)" and csv_safe("ok") == "ok" and csv_safe(5) == 5 and to_csv([]) == ""


def test_export_contains_provenance_coverage_and_licence(as_role):
    body = as_role("analyst").get("/export/tenders.csv?county=Kisumu").text
    head = body.splitlines()
    assert head[0].startswith("# Figures cover only") and "licence status" in head[1].lower() and "undeclared" in head[1]
    cols = head[2].split(",")
    for c in ("source_url", "retrieved_at", "content_hash", "licence_status", "data_class", "ocid"):
        assert c in cols
    j = as_role("analyst").get("/export/tenders.json?value_min=1&county=Kisumu").json()
    assert j["meta"]["coverage_statement"] and j["meta"]["licence_note"] and j["meta"]["excluded_for_missing_value"] >= 0 and j["records"]


# ------------------------------------------------------------ uploads
def img_bytes(fmt="JPEG", size=(40, 30), exif=False):
    im = Image.new("RGB", size, (200, 30, 30))
    buf = io.BytesIO()
    kw = {}
    if exif:
        ex = Image.Exif()
        ex[0x010F] = "SecretCameraMaker"
        ex[0x8825] = {1: "S", 2: (1.0, 17.0, 0.0), 3: "E", 4: (36.0, 49.0, 0.0)}   # GPS IFD
        kw["exif"] = ex
    im.save(buf, fmt, **kw)
    return buf.getvalue()


def test_exif_and_gps_are_stripped_on_reencode():
    src = img_bytes(exif=True)
    assert b"SecretCameraMaker" in src and Image.open(io.BytesIO(src)).getexif()
    out = process_image(src)
    assert b"SecretCameraMaker" not in out and b"Exif" not in out
    im = Image.open(io.BytesIO(out))
    assert im.format == "JPEG" and not im.getexif() and im.size == (40, 30)


def test_png_is_reencoded_to_jpeg():
    out = process_image(img_bytes("PNG"))
    assert Image.open(io.BytesIO(out)).format == "JPEG"


@pytest.mark.parametrize("name,data", [
    ("empty", b""), ("text", b"hello world this is not an image"), ("php", b"<?php system($_GET['c']); ?>"),
    ("gif", b"GIF89a" + b"\x00" * 50), ("svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
    ("png-magic-garbage", b"\x89PNG\r\n\x1a\n" + b"garbage" * 20), ("jpeg-magic-garbage", b"\xff\xd8\xff" + b"nonsense" * 20),
    ("html", b"<html><body onload=alert(1)>"), ("truncated-jpeg", img_bytes()[:30]),
])
def test_malicious_or_invalid_files_are_rejected(name, data):
    with pytest.raises(UploadError):
        process_image(data)


def test_oversize_and_huge_dimensions_rejected():
    old = settings.max_upload_bytes
    settings.max_upload_bytes = 100
    try:
        with pytest.raises(UploadError, match="too large"):
            process_image(img_bytes())
    finally:
        settings.max_upload_bytes = old
    with pytest.raises(UploadError, match="dimensions"):
        process_image(img_bytes("PNG", size=(9000, 1)))


def test_polyglot_payload_is_removed_by_reencoding():
    payload = b"<?php echo 'pwned'; ?>"
    out = process_image(img_bytes() + payload)
    assert payload not in out and b"<?php" not in out


def test_declared_type_must_match_content():
    png_as_jpeg_magic = b"\xff\xd8\xff" + img_bytes("PNG")[3:]
    with pytest.raises(UploadError):
        process_image(png_as_jpeg_magic)


def test_stored_filename_is_random_and_traversal_is_blocked(app_db, tmp_path):
    settings.upload_dir = tmp_path / "up"
    n1, n2 = uploads.save_photo(img_bytes()), uploads.save_photo(img_bytes())
    assert n1 != n2 and n1.endswith(".jpg") and len(n1) == 36
    assert uploads.photo_path(n1) is not None
    for bad in ("../../etc/passwd", "..\\x", "a/b.jpg", "", n1.replace(".jpg", ".php")):
        assert uploads.photo_path(bad) is None


def obs_form(project_id=1, **kw):
    d = {"project_id": str(project_id), "observed_at": "2026-11-20T10:00", "reported_status": "ongoing",
         "text": "Workers on site, foundation laid.", "consent": "1", "document_ref": ""}
    d.update(kw)
    return d


def test_upload_endpoint_rejects_disguised_files_and_accepts_real_photo(as_role, db):
    c = as_role("contributor")
    tok = csrf_of(c, "/w/field")
    bad = c.post("/w/field", data={**obs_form(), "csrf_token": tok}, files={"photo": ("evil.jpg", b"<?php evil ?>", "image/jpeg")})
    assert bad.status_code == 422 and "Only JPEG or PNG" in bad.text and db.query(m.Observation).count() == 0
    svg = c.post("/w/field", data={**obs_form(), "csrf_token": tok}, files={"photo": ("a.svg", b"<svg onload=alert(1)>", "image/svg+xml")})
    assert svg.status_code == 422
    ok = c.post("/w/field", data={**obs_form(), "csrf_token": tok}, files={"photo": ("p.jpg", img_bytes(exif=True), "image/jpeg")}, follow_redirects=False)
    assert ok.status_code == 303
    ob = db.query(m.Observation).one()
    assert ob.status == "pending" and ob.photo_path.endswith(".jpg") and ob.photo_path != "p.jpg"
    stored = (settings.upload_dir / "observations" / ob.photo_path).read_bytes()
    assert b"SecretCameraMaker" not in stored and not Image.open(io.BytesIO(stored)).getexif()


def test_unapproved_photo_not_public_then_visible_after_approval(as_role, db):
    c = as_role("contributor")
    tok = csrf_of(c, "/w/field")
    c.post("/w/field", data={**obs_form(), "csrf_token": tok}, files={"photo": ("p.jpg", img_bytes(), "image/jpeg")})
    ob = db.query(m.Observation).one()
    url = f"/media/observations/{ob.photo_path}"
    assert as_role(None).get(url).status_code == 404
    assert as_role("user").get(url).status_code == 404
    assert c.get(url).status_code == 200                      # owner
    mod = as_role("moderator")
    assert mod.get(url).status_code == 200
    post(mod, f"/w/field/{ob.id}/decide", {"decision": "approve", "reason": ""})
    r = as_role(None).get(url)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.headers["x-content-type-options"] == "nosniff"
    assert as_role(None).get("/media/observations/..%2f..%2fetc%2fpasswd").status_code == 404


@pytest.mark.parametrize("override,msg", [
    ({"lat": "50", "lon": "0"}, "within Kenya"), ({"text": "short"}, "Describe"), ({"reported_status": "magic"}, "reported status"),
    ({"consent": ""}, "Confirm you took"), ({"observed_at": "2099-01-01T00:00"}, "future"), ({"observed_at": "yesterday"}, "date and time"),
    ({"project_id": "999"}, "Choose a project"), ({"lat": "abc", "lon": "1"}, "numbers"),
])
def test_observation_validation(as_role, db, override, msg):
    c = as_role("contributor")
    tok = csrf_of(c, "/w/field")
    r = c.post("/w/field", data={**obs_form(), **override, "csrf_token": tok})
    assert r.status_code == 422 and msg in r.text and db.query(m.Observation).count() == 0


def test_observation_daily_limit(as_role):
    c = as_role("contributor")
    codes = []
    for _ in range(12):
        tok = csrf_of(c, "/w/field")
        codes.append(c.post("/w/field", data={**obs_form(), "csrf_token": tok}, follow_redirects=False).status_code)
    assert codes[:10] == [303] * 10 and codes[10:] == [429, 429]


def test_global_rate_limit_returns_429(client):
    from tenderlens.security import limiter
    settings.rate_limit_per_minute = 5
    limiter.reset()
    try:
        codes = [client.get("/healthz").status_code for _ in range(8)]
    finally:
        settings.rate_limit_per_minute = 100000
        limiter.reset()
    assert codes[:5] == [200] * 5 and codes[5:] == [429] * 3


def test_rate_limit_and_server_error_pages_are_readable_html(app_db):
    from fastapi.testclient import TestClient

    from tenderlens.app import app
    from tenderlens.security import limiter
    settings.rate_limit_per_minute = 2
    limiter.reset()
    try:
        c = TestClient(app)
        c.get("/about"), c.get("/about")
        page, api = c.get("/about"), c.get("/api/v1/tenders")
    finally:
        settings.rate_limit_per_minute = 100000
        limiter.reset()
    assert page.status_code == 429 and page.headers["retry-after"] == "60" and "Too many requests" in page.text and "<main" in page.text
    assert api.status_code == 429 and api.json()["detail"] == "Rate limit exceeded"

    @app.get("/_boom_test")
    def boom() -> None:
        raise RuntimeError("secret internals")
    r = TestClient(app, raise_server_exceptions=False).get("/_boom_test")
    assert r.status_code == 500 and "Something went wrong on our side" in r.text and "secret internals" not in r.text and "<main" in r.text


def test_error_pages_do_not_leak_internals(client):
    r = client.get("/tenders/99999")
    assert r.status_code == 404 and "Traceback" not in r.text and "sqlalchemy" not in r.text.lower()
