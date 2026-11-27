from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest
from sqlalchemy import func, select

from tenderlens import models as m
from tenderlens.db import Base, SessionLocal, make_engine, rebind
from tenderlens.ocds.ingest import compile_releases, get_dataset, ingest_file, merge, norm_name, to_date, to_minor
from tenderlens.ocds.reader import canonical_hash
from tenderlens.ocds.schema import validate_release

FIX = Path(__file__).resolve().parents[1] / "data" / "fixtures"


@pytest.fixture()
def empty(tmp_path: Path):
    url = f"sqlite:///{tmp_path / 'e.db'}"
    rebind(url)
    Base.metadata.create_all(make_engine(url))
    with SessionLocal() as s:
        ds = get_dataset(s, "synthetic-ocds", name="Synthetic", data_class="synthetic test data", licence_status="n/a")
        s.commit()
        yield s, ds


def counts(s):
    return {t.__tablename__: s.scalar(select(func.count()).select_from(t)) for t in (m.Tender, m.Award, m.Contract, m.Amendment, m.Supplier, m.Entity, m.RawRelease)}


def test_fixture_counts_are_exact(empty):
    s, ds = empty
    run = ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds, source_url="file://x")
    assert run.status == "succeeded"
    assert run.counts["releases_seen"] == 116 and run.counts["releases_new"] == 116
    assert counts(s) == {"tenders": 46, "awards": 34, "contracts": 32, "amendments": 4, "suppliers": 8, "entities": 10, "raw_releases": 116}


def test_reingest_is_idempotent(empty):
    s, ds = empty
    ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds)
    before = counts(s)
    r2 = ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds)
    assert r2.counts["releases_new"] == 0 and r2.counts["releases_unchanged"] == 116
    assert counts(s) == before
    assert r2.counts.get("tenders_created", 0) == 0 and r2.counts.get("tenders_updated", 0) == 0


def test_provenance_preserved(empty):
    s, ds = empty
    from datetime import datetime
    when = datetime(2026, 11, 1, 12, 0, 0)
    ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds, source_url="https://example.invalid/f.jsonl", retrieved_at=when)
    original = {json.loads(line)["id"]: json.loads(line) for line in (FIX / "synthetic-ocds-releases.jsonl").read_text().splitlines()}
    for raw in s.scalars(select(m.RawRelease)):
        assert raw.source_url == "https://example.invalid/f.jsonl" and raw.retrieved_at == when
        assert raw.body == original[raw.release_id]
        assert raw.content_hash == canonical_hash(raw.body)
    run = s.scalar(select(m.IngestRun))
    assert len(run.file_hash) == 64 and run.file_name == "synthetic-ocds-releases.jsonl"
    t = s.scalar(select(m.Tender))
    assert t.raw_release_id is not None and t.data_class == "synthetic test data"


def test_changed_release_creates_new_raw_and_updates_tender(empty, tmp_path):
    s, ds = empty
    ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds)
    lines = (FIX / "synthetic-ocds-releases.jsonl").read_text().splitlines()
    rel = json.loads(lines[0])
    rel["tender"]["title"] = "Renamed in a corrected release"
    rel["date"] = "2026-11-20T00:00:00Z"
    rel["id"] = rel["id"] + "-corr"
    p = tmp_path / "upd.jsonl"
    p.write_text(json.dumps(rel) + "\n")
    r = ingest_file(s, p, ds)
    assert r.counts["releases_new"] == 1 and r.counts["tenders_updated"] == 1
    assert s.scalar(select(m.Tender.title).where(m.Tender.ocid == rel["ocid"])) == "Renamed in a corrected release"
    assert s.scalar(select(func.count()).select_from(m.RawRelease).where(m.RawRelease.ocid == rel["ocid"])) == 4


def test_invalid_input_recorded_not_dropped(empty, tmp_path):
    s, ds = empty
    good = json.loads((FIX / "synthetic-ocds-releases.jsonl").read_text().splitlines()[0])
    p = tmp_path / "bad.jsonl"
    p.write_text("\n".join([json.dumps(good), "{not json", json.dumps({"id": "x", "date": "2026-01-01", "tag": ["tender"]}),
                            json.dumps({"ocid": "o", "id": "y", "date": "2026-01-01", "tag": "tender"})]) + "\n")
    r = ingest_file(s, p, ds)
    assert r.status == "succeeded" and r.counts["releases_new"] == 1 and r.counts["releases_invalid"] == 3
    codes = {i.code for i in s.scalars(select(m.QualityIssue))}
    assert {"PARSE_ERROR", "SCHEMA_ERROR"} <= codes


def test_failure_leaves_existing_data_untouched(empty, tmp_path, monkeypatch):
    s, ds = empty
    ingest_file(s, FIX / "synthetic-ocds-package.json", ds)
    before = counts(s)
    import tenderlens.ocds.ingest as ing
    monkeypatch.setattr(ing, "normalise_ocid", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds)
    assert r.status == "failed" and "boom" in r.error
    assert counts(s) == before


def test_package_and_gzip_formats(empty, tmp_path):
    s, ds = empty
    r = ingest_file(s, FIX / "synthetic-ocds-package.json", ds)
    assert r.counts["releases_seen"] > 0
    gz = tmp_path / "all.jsonl.gz"
    with gzip.open(gz, "wt") as f:
        f.write((FIX / "synthetic-ocds-releases.jsonl").read_text())
    r2 = ingest_file(s, gz, ds)
    assert r2.status == "succeeded" and counts(s)["tenders"] == 46


def test_quality_issues_captured(empty):
    s, ds = empty
    ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds)
    codes = {c: n for c, n in s.execute(select(m.QualityIssue.code, func.count()).group_by(m.QualityIssue.code))}
    assert codes["EMPTY_AWARDS"] == 1 and codes["OUTLIER_VALUE"] == 1 and codes["EMPTY_CONTRACTS"] == 2
    assert codes["MISSING_TENDER_VALUE"] == 7 and codes["MISSING_AWARD_VALUE"] == 1
    out = s.scalar(select(m.QualityIssue).where(m.QualityIssue.code == "OUTLIER_VALUE"))
    assert out.ocid == "ocds-syn001-0030"
    # outlier is retained, not dropped
    assert s.scalar(select(m.Tender).where(m.Tender.ocid == "ocds-syn001-0030")) is not None


def test_amendments_derived_from_history(empty):
    s, ds = empty
    ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds)
    c = s.scalar(select(m.Contract).join(m.Tender, m.Tender.id == m.Contract.tender_id).where(m.Tender.ocid == "ocds-syn001-0007"))
    assert c.value_minor == 170_000_000 * 100
    kinds = [(a.kind, a.value_change_minor, a.days_extension) for a in c.amendments]
    assert kinds == [("variation", 13_940_000_00, None), ("variation", 17_000_000_00, None), ("extension", None, 60), ("extension", None, 45)]
    assert all(a.rationale for a in c.amendments)


def test_link_evidence_identifier_vs_name(empty, tmp_path):
    s, ds = empty
    ingest_file(s, FIX / "synthetic-ocds-package.json", ds)
    a = s.scalar(select(m.Award))
    assert a.link_method == "identifier" and a.link_confidence == "high" and "OCID" in a.link_evidence
    rel = {"ocid": "ocds-x-1", "id": "r1", "date": "2026-02-01T00:00:00Z", "tag": ["award"], "buyer": {"name": "Buyer X"},
           "tender": {"id": "t", "title": "Name only", "status": "complete"},
           "awards": [{"id": "a1", "status": "active", "date": "2026-02-01T00:00:00Z", "suppliers": [{"id": "z", "name": "Anonymous Co Ltd"}],
                       "value": {"amount": 100, "currency": "KES"}}]}
    p = tmp_path / "n.jsonl"
    p.write_text(json.dumps(rel) + "\n")
    ingest_file(s, p, ds)
    a2 = s.scalar(select(m.Award).where(m.Award.award_ref == "a1"))
    assert a2.link_method == "exact-name" and a2.link_confidence == "medium"


def test_manual_link_and_correction_survive_reingest(empty, tmp_path):
    s, ds = empty
    ingest_file(s, FIX / "synthetic-ocds-releases.jsonl", ds)
    from tenderlens.corrections import apply_change
    mod = m.User(email="mod@x.test", name="m", password_hash="x", role="moderator")
    s.add(mod)
    s.commit()
    aw = s.scalar(select(m.Award).order_by(m.Award.id))
    other = s.scalar(select(m.Supplier).where(m.Supplier.id != aw.supplier_id))
    apply_change(s, "award", aw.id, "supplier_id", str(other.id), "documented in notice", mod)
    t = s.scalar(select(m.Tender).where(m.Tender.id == aw.tender_id))
    apply_change(s, "tender", t.id, "title", "Corrected title", "typo in source", mod)
    s.commit()
    # force re-normalisation of that ocid via an extra (new) release
    rel = json.loads([line for line in (FIX / "synthetic-ocds-releases.jsonl").read_text().splitlines() if t.ocid in line][0])
    rel["id"] += "-again"
    rel["date"] = "2026-11-25T00:00:00Z"
    p = tmp_path / "again.jsonl"
    p.write_text(json.dumps(rel) + "\n")
    ingest_file(s, p, ds)
    s.refresh(aw)
    s.refresh(t)
    assert aw.supplier_id == other.id and aw.link_method == "manual" and aw.link_locked
    assert t.title == "Corrected title"


def test_unit_helpers():
    assert to_minor("1234.56") == 123456 and to_minor(10) == 1000 and to_minor(None) is None and to_minor("abc") is None
    assert to_date("2026-02-30T00:00:00Z") is None and to_date("2026-02-28T10:00:00Z") == "2026-02-28" and to_date(5) is None
    assert norm_name("  Kilele   Civil-Works Ltd. ") == "kilele civil works ltd"
    assert merge({"a": 1, "b": {"c": 2}}, {"b": {"d": 3}, "a": None}) == {"b": {"c": 2, "d": 3}}
    assert merge({"l": [{"id": 1, "x": 1}]}, {"l": [{"id": 1, "y": 2}, {"id": 2}]}) == {"l": [{"id": 1, "x": 1, "y": 2}, {"id": 2}]}
    comp = compile_releases([{"id": "2", "date": "2026-02", "ocid": "o", "tender": {"title": "new"}}, {"id": "1", "date": "2026-01", "ocid": "o", "tender": {"title": "old", "s": 1}}])
    assert comp["tender"] == {"title": "new", "s": 1}
    assert validate_release([]) and not validate_release({"ocid": "o", "id": "i", "date": "d", "tag": []})
