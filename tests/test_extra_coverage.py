from __future__ import annotations

import json

import pytest

from tenderlens import corrections, models as m
from tenderlens.ocds.reader import iter_releases

REL = {"ocid": "o1", "id": "r1", "date": "2026-01-01T00:00:00Z", "tag": ["tender"]}


def test_reader_formats_and_errors(tmp_path):
    lst = tmp_path / "list.json"
    lst.write_text(json.dumps([REL, REL]))
    assert [e for _, e in iter_releases(lst)] == [None, None]
    pkg_line = tmp_path / "pkgs.jsonl"
    pkg_line.write_text(json.dumps({"releases": [REL]}) + "\n\n" + json.dumps(REL) + "\n")
    assert len(list(iter_releases(pkg_line))) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{nope")
    assert "invalid JSON" in list(iter_releases(bad))[0][1]
    other = tmp_path / "other.json"
    other.write_text('"just a string"')
    assert "neither a release package" in list(iter_releases(other))[0][1]


def test_correction_validation_branches(db):
    mod = db.query(m.User).filter_by(role="moderator").one()
    with pytest.raises(corrections.CorrectionError, match="Unknown correction kind"):
        corrections.submit(db, "tender", 1, "nope", "long enough description", email="a@b.test")
    with pytest.raises(corrections.CorrectionError, match="too long"):
        corrections.submit(db, "tender", 1, "other", "x" * 4001, email="a@b.test")
    with pytest.raises(corrections.CorrectionError, match="contact email"):
        corrections.submit(db, "tender", 1, "other", "long enough description")
    for field, value, msg in [("county", "Atlantis", "47 counties"), ("category", "magic", "goods, works or services"), ("title", "  ", "empty")]:
        with pytest.raises(corrections.CorrectionError, match=msg):
            corrections.apply_change(db, "tender", 1, field, value, "r", mod)
    with pytest.raises(corrections.CorrectionError, match="Field not editable"):
        corrections.apply_change(db, "tender", 1, "estimate_minor", "1", "r", mod)
    with pytest.raises(corrections.CorrectionError, match="Record not found"):
        corrections.apply_change(db, "tender", 9999, "title", "x", "r", mod)
    with pytest.raises(corrections.CorrectionError, match="Supplier not found"):
        corrections.apply_change(db, "award", 1, "supplier_id", "9999", "r", mod)
    c = corrections.submit(db, "tender", 1, "other", "long enough description", email="a@b.test")
    with pytest.raises(corrections.CorrectionError, match="reason"):
        corrections.decide(db, c, mod, True, "no")
    corrections.decide(db, c, mod, False, "not supported by evidence")
    assert corrections.open_count(db, "tender", 1) == 0


def test_api_entity_supplier_and_contract_errors(client):
    assert client.get("/api/v1/entities/1").json()["entity"]["tenders"] > 0
    s = client.get("/api/v1/suppliers/1").json()
    assert "not evidence of misconduct" in s["supplier"]["caution"] and s["supplier"]["awards"]
    assert client.get("/api/v1/entities/999").status_code == 404 and client.get("/api/v1/suppliers/999").status_code == 404
    assert client.get("/api/v1/contracts/999").status_code == 404
    ind = client.get("/api/v1/indicators").json()
    assert ind["methodology_version"] == "1.0.0" and set(ind["definitions"]) == {f"I{i}" for i in range(1, 9)} and ind["current_run"]["result_hash"]


def test_workspace_misc_pages(as_role):
    a = as_role("analyst")
    assert a.get("/w/collections").status_code == 200 and a.get("/w/alerts").status_code == 200
    mod = as_role("moderator")
    assert mod.get("/w/corrections?status=accepted").status_code == 200
    assert mod.get("/w/reports").status_code == 200 and "Awaiting editorial review" not in mod.get("/w/reports").text


def test_error_pages_and_validation_handler(client):
    assert client.get("/nope").status_code == 404
    r = client.get("/api/v1/tenders/abc")
    assert r.status_code == 422 and r.json()["detail"] == "Invalid request"
    r = client.get("/contracts/abc")
    assert r.status_code == 422 and "could not process" in r.text
