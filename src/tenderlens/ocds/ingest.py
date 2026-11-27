"""OCDS ingestion: raw release preservation + deterministic normalisation + quality capture.

Guarantees (all covered by tests):
* idempotent - a release (ocid, release id, content hash) is stored once; re-ingesting the same file is a no-op;
* provenance - every raw release keeps source URL, retrieval timestamp, content hash and the original JSON;
* nothing is dropped silently - invalid input is recorded as a QualityIssue and counted in the run.
"""
from __future__ import annotations

import re
import statistics
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import models as m
from ..corrections import apply_overrides
from ..geo import normalise_county
from ..models import now
from ..search import rebuild_fts
from .reader import canonical_hash, file_sha256, iter_releases
from .schema import validate_release

OUTLIER_RATIO = 50  # award value > 50x dataset median is flagged (informational, never excluded)


def norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def to_minor(v: Any) -> int | None:
    if v is None or v == "":
        return None
    try:
        return int((Decimal(str(v)) * 100).to_integral_value())
    except (InvalidOperation, ValueError):
        return None


def to_date(v: Any) -> str | None:
    if not isinstance(v, str) or len(v) < 10:
        return None
    try:
        date.fromisoformat(v[:10])
    except ValueError:
        return None
    return v[:10]


def merge(a: Any, b: Any) -> Any:
    """OCDS-style merge of release b over a: objects merge, arrays of id-ed objects merge by id, null deletes."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            if v is None:
                out.pop(k, None)
            else:
                out[k] = merge(a[k], v) if k in a else v
        return out
    if isinstance(a, list) and isinstance(b, list) and all(isinstance(x, dict) and "id" in x for x in a + b):
        idx = {x["id"]: x for x in a}
        for x in b:
            idx[x["id"]] = merge(idx[x["id"]], x) if x["id"] in idx else x
        return list(idx.values())
    return b


def compile_releases(releases: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for r in sorted(releases, key=lambda r: (r.get("date") or "", r.get("id") or "")):
        out = merge(out, {k: v for k, v in r.items() if k not in {"id", "tag", "date"}})
    return out


def get_dataset(db: Session, slug: str, **defaults: Any) -> m.SourceDataset:
    ds = db.scalar(select(m.SourceDataset).where(m.SourceDataset.slug == slug))
    if ds is None:
        ds = m.SourceDataset(slug=slug, **defaults)
        db.add(ds)
        db.flush()
    return ds


def issue(db: Session, run_id: int, ocid: str, code: str, detail: str, severity: str = "warning") -> None:
    db.add(m.QualityIssue(run_id=run_id, ocid=ocid, code=code, severity=severity, detail=detail))


def ingest_file(db: Session, path: Path, dataset: m.SourceDataset, source_url: str = "",
                retrieved_at: datetime | None = None) -> m.IngestRun:
    retrieved_at = retrieved_at or now()
    run = m.IngestRun(dataset_id=dataset.id, source_url=source_url, file_name=path.name, file_hash=file_sha256(path))
    db.add(run)
    db.flush()
    counts: dict[str, int] = defaultdict(int)
    for k in ("releases_seen", "releases_new", "releases_unchanged", "releases_invalid"):
        counts[k] = 0
    touched: dict[str, None] = {}
    try:
        for rel, perr in iter_releases(path):
            if perr is not None:
                counts["releases_invalid"] += 1
                issue(db, run.id, "", "PARSE_ERROR", perr, "error")
                continue
            errs = validate_release(rel)
            if errs:
                counts["releases_invalid"] += 1
                issue(db, run.id, str(rel.get("ocid", "")) if isinstance(rel, dict) else "", "SCHEMA_ERROR", "; ".join(errs[:3]), "error")
                continue
            counts["releases_seen"] += 1
            chash = canonical_hash(rel)
            exists = db.scalar(select(m.RawRelease.id).where(
                m.RawRelease.ocid == rel["ocid"], m.RawRelease.release_id == rel["id"], m.RawRelease.content_hash == chash))
            if exists:
                counts["releases_unchanged"] += 1
                continue
            db.add(m.RawRelease(dataset_id=dataset.id, run_id=run.id, ocid=rel["ocid"], release_id=rel["id"],
                                release_date=to_date(rel.get("date")), source_url=source_url, retrieved_at=retrieved_at,
                                content_hash=chash, body=rel))
            counts["releases_new"] += 1
            touched[rel["ocid"]] = None
        db.flush()
        for ocid in touched:
            normalise_ocid(db, ocid, run, dataset, counts)
        flag_outliers(db, run)
        db.flush()
        rebuild_fts(db)
        run.status = "succeeded"
    except Exception as e:  # keep existing data untouched on failure
        db.rollback()
        run = db.get(m.IngestRun, run.id) or run
        run.status = "failed"
        run.error = f"{type(e).__name__}: {e}"[:1000]
        db.add(run)
    run.counts = dict(counts)
    run.finished_at = now()
    db.commit()
    return run


def _party(parties: list[dict[str, Any]], pid: str | None) -> dict[str, Any]:
    return next((p for p in parties if p.get("id") == pid), {})


def _upsert_entity(db: Session, comp: dict[str, Any], ds: m.SourceDataset) -> m.Entity | None:
    buyer = comp.get("buyer") or {}
    party = _party(comp.get("parties", []), buyer.get("id"))
    name = party.get("name") or buyer.get("name")
    if not name:
        return None
    ident = party.get("identifier") or {}
    ident_id = str(ident.get("id") or "")
    nn = norm_name(name)
    ent = db.scalar(select(m.Entity).where(m.Entity.norm_name == nn, m.Entity.identifier_id == ident_id))
    addr = party.get("address") or {}
    county = normalise_county(addr.get("region")) or normalise_county(addr.get("locality"))
    if ent is None:
        ent = m.Entity(name=name, norm_name=nn, identifier_scheme=str(ident.get("scheme") or ""), identifier_id=ident_id,
                       county=county, data_class=ds.data_class)
        db.add(ent)
        db.flush()
    elif county and not ent.county:
        ent.county = county
    return ent


def _upsert_supplier(db: Session, sup: dict[str, Any], parties: list[dict[str, Any]], ds: m.SourceDataset,
                     ) -> tuple[m.Supplier | None, str, str, str]:
    party = _party(parties, sup.get("id"))
    name = sup.get("name") or party.get("name")
    if not name:
        return None, "", "", ""
    ident = party.get("identifier") or sup.get("identifier") or {}
    ident_id = str(ident.get("id") or "")
    scheme = str(ident.get("scheme") or "")
    nn = norm_name(name)
    county = normalise_county((party.get("address") or {}).get("region"))
    if ident_id:
        s = db.scalar(select(m.Supplier).where(m.Supplier.identifier_id == ident_id, m.Supplier.identifier_scheme == scheme))
        if s is None:
            s = m.Supplier(name=name, norm_name=nn, identifier_scheme=scheme, identifier_id=ident_id, county=county, data_class=ds.data_class)
            db.add(s)
            db.flush()
        return s, "identifier", "high", f"party identifier {scheme}/{ident_id}"
    s = db.scalar(select(m.Supplier).where(m.Supplier.norm_name == nn).order_by(m.Supplier.id))
    if s is None:
        s = m.Supplier(name=name, norm_name=nn, county=county, data_class=ds.data_class)
        db.add(s)
        db.flush()
    return s, "exact-name", "medium", f"exact normalised name match '{nn}' (no identifier published)"


def _amounts(v: Any) -> tuple[int | None, str]:
    if not isinstance(v, dict):
        return None, "KES"
    return to_minor(v.get("amount")), v.get("currency") or "KES"


def normalise_ocid(db: Session, ocid: str, run: m.IngestRun, ds: m.SourceDataset, counts: dict[str, int]) -> None:
    raws = list(db.scalars(select(m.RawRelease).where(m.RawRelease.ocid == ocid)))
    raws.sort(key=lambda r: (r.release_date or "", r.release_id))
    comp = compile_releases([r.body for r in raws])
    db.execute(delete(m.QualityIssue).where(m.QualityIssue.ocid == ocid))
    t = comp.get("tender") or {}
    ent = _upsert_entity(db, comp, ds)
    if ent is None:
        issue(db, run.id, ocid, "MISSING_BUYER", "No buyer name published")
    elif not ent.identifier_id:
        issue(db, run.id, ocid, "MISSING_BUYER_ID", "Buyer has no identifier (registry caveat: no buyer identifier scheme)", "info")
    items = t.get("items") or []
    sector = ""
    if items and isinstance(items[0].get("classification"), dict):
        sector = items[0]["classification"].get("description") or ""
    if not sector:
        ac = t.get("additionalClassifications") or []
        sector = (ac[0].get("description") if ac else "") or ""
    period = t.get("tenderPeriod") or {}
    est, cur = _amounts(t.get("value"))
    if cur != "KES":
        issue(db, run.id, ocid, "CURRENCY_NOT_KES", f"Tender currency {cur}; excluded from KES aggregates", "info")
    for label, v in (("tenderPeriod.startDate", period.get("startDate")), ("tenderPeriod.endDate", period.get("endDate"))):
        if v and not to_date(v):
            issue(db, run.id, ocid, "INVALID_DATE", f"{label} not a valid ISO date: {v!r}")
    tender = db.scalar(select(m.Tender).where(m.Tender.ocid == ocid))
    new = tender is None
    if tender is None:
        tender = m.Tender(ocid=ocid, dataset_id=ds.id)
        db.add(tender)
    tender.title = (t.get("title") or "")[:500]
    tender.description = t.get("description") or ""
    tender.entity_id = ent.id if ent else None
    tender.county = ent.county if ent else ""
    tender.sector = sector
    tender.category = t.get("mainProcurementCategory") or ""
    tender.method = t.get("procurementMethodDetails") or t.get("procurementMethod") or ""
    tender.status = t.get("status") or ""
    tender.published_date = to_date(period.get("startDate")) or to_date(raws[0].body.get("date"))
    tender.closing_date = to_date(period.get("endDate"))
    tender.estimate_minor, tender.currency = est, cur
    tender.number_of_tenderers = t.get("numberOfTenderers") if isinstance(t.get("numberOfTenderers"), int) else None
    tender.raw_release_id = raws[-1].id
    tender.data_class = ds.data_class
    db.flush()
    apply_overrides(db, tender)
    counts["tenders_created" if new else "tenders_updated"] += 1
    if est is None:
        issue(db, run.id, ocid, "MISSING_TENDER_VALUE", "Tender value not published", "info")

    awards = comp.get("awards") or []
    if not awards and tender.status == "complete":
        issue(db, run.id, ocid, "EMPTY_AWARDS", "Tender status 'complete' but awards array is empty (known registry quality issue)")
    sids: dict[str, m.Award] = {}
    for a in awards:
        ref = str(a.get("id") or "")
        if not ref:
            issue(db, run.id, ocid, "AWARD_WITHOUT_ID", "Award has no id; skipped", "error")
            continue
        aw = db.scalar(select(m.Award).where(m.Award.tender_id == tender.id, m.Award.award_ref == ref))
        anew = aw is None
        if aw is None:
            aw = m.Award(tender_id=tender.id, award_ref=ref)
            db.add(aw)
        val, acur = _amounts(a.get("value"))
        aw.value_minor, aw.currency = val, acur
        aw.awarded_date = to_date(a.get("date"))
        aw.status = a.get("status") or ""
        suppliers = a.get("suppliers") or []
        if not aw.link_locked:
            if suppliers:
                s, method, conf, ev = _upsert_supplier(db, suppliers[0], comp.get("parties", []), ds)
                if s is not None:
                    aw.supplier_id = s.id
                    aw.supplier_name_raw = suppliers[0].get("name") or s.name
                    aw.link_method, aw.link_confidence = method, conf
                    aw.link_evidence = f"Tender<->award via shared OCID {ocid}; award<->supplier via {ev}"
                    if not (_party(comp.get("parties", []), suppliers[0].get("id")).get("identifier") or {}).get("scheme") and method == "identifier":
                        issue(db, run.id, ocid, "INVALID_SUPPLIER_SCHEME", "Supplier identifier lacks a scheme", "info")
            else:
                aw.supplier_id = None
                issue(db, run.id, ocid, "AWARD_WITHOUT_SUPPLIER", f"Award {ref} lists no supplier")
        db.flush()
        sids[ref] = aw
        counts["awards_created" if anew else "awards_updated"] += 1
        if val is None:
            issue(db, run.id, ocid, "MISSING_AWARD_VALUE", f"Award {ref} has no value", "info")
        if acur != "KES":
            issue(db, run.id, ocid, "CURRENCY_NOT_KES", f"Award currency {acur}", "info")

    contracts = comp.get("contracts") or []
    if awards and not contracts and tender.status == "complete":
        issue(db, run.id, ocid, "EMPTY_CONTRACTS", "Awards published but no contract recorded (known registry quality issue)", "info")
    for c in contracts:
        ref = str(c.get("id") or "")
        aw = sids.get(str(c.get("awardID"))) or (next(iter(sids.values())) if len(sids) == 1 and not c.get("awardID") else None)
        if not ref or aw is None:
            issue(db, run.id, ocid, "ORPHAN_CONTRACT", f"Contract {ref or '?'} cannot be linked to an award; not imported", "error")
            continue
        ct = db.scalar(select(m.Contract).where(m.Contract.award_id == aw.id, m.Contract.contract_ref == ref))
        cnew = ct is None
        if ct is None:
            ct = m.Contract(award_id=aw.id, tender_id=tender.id, contract_ref=ref)
            db.add(ct)
        per = c.get("period") or {}
        first_val = _first_contract_value(raws, ref)
        ct.value_minor = first_val if first_val is not None else _amounts(c.get("value"))[0]
        ct.currency = _amounts(c.get("value"))[1]
        ct.title = (c.get("title") or tender.title)[:500]
        ct.signed_date = to_date(c.get("dateSigned"))
        ct.start_date = to_date(per.get("startDate"))
        ct.end_date = to_date(per.get("endDate"))
        ct.status = c.get("status") or ""
        docs = [d for d in (c.get("documents") or []) if d.get("documentType") == "completionCertificate"]
        ms = [x for x in ((c.get("implementation") or {}).get("milestones") or []) if x.get("type") == "completion" and x.get("status") == "met"]
        ct.completion_documented = bool(docs or ms)
        ct.completion_date = to_date((docs[0].get("datePublished") if docs else None) or (ms[0].get("dateMet") if ms else None))
        db.flush()
        counts["contracts_created" if cnew else "contracts_updated"] += 1
        _derive_amendments(db, ct, raws, ref, counts)


def _contract_in(rel: dict[str, Any], ref: str) -> dict[str, Any] | None:
    return next((c for c in rel.get("contracts") or [] if str(c.get("id")) == ref), None)


def _first_contract_value(raws: list[m.RawRelease], ref: str) -> int | None:
    for r in raws:
        c = _contract_in(r.body, ref)
        if c is not None and to_minor((c.get("value") or {}).get("amount")) is not None:
            return to_minor((c.get("value") or {}).get("amount"))
    return None


def _derive_amendments(db: Session, ct: m.Contract, raws: list[m.RawRelease], ref: str, counts: dict[str, int]) -> None:
    """Amendments are derived from the sequence of published releases (value / end-date changes), keeping the
    publisher's rationale text where given. No amendment is invented where the history is not published."""
    prev_val: int | None = None
    prev_end: str | None = None
    seen = False
    for r in raws:
        c = _contract_in(r.body, ref)
        if c is None:
            continue
        val = to_minor((c.get("value") or {}).get("amount"))
        end = to_date((c.get("period") or {}).get("endDate"))
        explicit = c.get("amendments") or []
        rationale = "; ".join(str(x.get("rationale") or "") for x in explicit if x.get("rationale"))
        adate = to_date((explicit[0].get("date") if explicit else None) or r.body.get("date"))
        if seen:
            made = False
            if val is not None and prev_val is not None and val != prev_val:
                _put_amend(db, ct, f"{r.release_id}#value", adate, "variation", val - prev_val, None, rationale, counts)
                made = True
            if end and prev_end and end != prev_end:
                days = (date.fromisoformat(end) - date.fromisoformat(prev_end)).days
                _put_amend(db, ct, f"{r.release_id}#period", adate, "extension", None, days, rationale, counts)
                made = True
            if explicit and not made:
                for x in explicit:
                    _put_amend(db, ct, f"{r.release_id}#{x.get('id', 'amendment')}", to_date(x.get("date")) or adate, "other", None, None,
                               str(x.get("rationale") or x.get("description") or ""), counts)
        seen = True
        prev_val = val if val is not None else prev_val
        prev_end = end or prev_end


def _put_amend(db: Session, ct: m.Contract, ref: str, adate: str | None, kind: str, vchg: int | None, days: int | None,
               rationale: str, counts: dict[str, int]) -> None:
    am = db.scalar(select(m.Amendment).where(m.Amendment.contract_id == ct.id, m.Amendment.amend_ref == ref))
    if am is None:
        am = m.Amendment(contract_id=ct.id, amend_ref=ref)
        db.add(am)
        counts["amendments_created"] += 1
    am.date, am.kind, am.value_change_minor, am.days_extension, am.rationale = adate, kind, vchg, days, rationale


def flag_outliers(db: Session, run: m.IngestRun) -> None:
    db.execute(delete(m.QualityIssue).where(m.QualityIssue.code == "OUTLIER_VALUE"))
    rows = [(aid, int(v), ocid) for aid, v, ocid in db.execute(
        select(m.Award.id, m.Award.value_minor, m.Tender.ocid).join(m.Tender, m.Tender.id == m.Award.tender_id)
        .where(m.Award.value_minor.is_not(None), m.Award.currency == "KES", m.Award.value_minor > 0)) if v is not None]
    if len(rows) < 10:
        return
    med = statistics.median(r[1] for r in rows)
    for _aid, val, ocid in rows:
        if val > OUTLIER_RATIO * med:
            issue(db, run.id, ocid, "OUTLIER_VALUE",
                  f"Award value is {val / med:.0f}x the dataset median; retained but flagged (registry caveat: extreme outliers)", "info")
