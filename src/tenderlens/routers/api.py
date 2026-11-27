"""JSON API (read-only public data) and exports (authenticated)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import analytics, exports, search
from .. import models as m
from ..config import settings
from ..db import get_db
from ..indicators.definitions import DEFS, DISCLAIMER
from ..indicators.engine import load_config
from ..security import api_key_user, audit, limiter, session_user
from ..sources import LICENCE_UNDECLARED
from ..web import indicators_visible, today

router = APIRouter()
META = {"disclaimer": DISCLAIMER, "licence_note": f"PPRA-derived records: licence status {LICENCE_UNDECLARED}.",
        "note": "Values are recorded in loaded datasets; see /api/v1/analytics coverage. Not national totals."}


def _tender_json(t: m.Tender, detail: bool = False) -> dict[str, Any]:
    d: dict[str, Any] = {"id": t.id, "ocid": t.ocid, "title": t.title, "entity": {"id": t.entity_id, "name": t.entity.name if t.entity else None},
                         "county": t.county or None, "sector": t.sector or None, "category": t.category or None, "method": t.method or None,
                         "status": t.status, "published_date": t.published_date, "closing_date": t.closing_date,
                         "estimate_minor": t.estimate_minor, "currency": t.currency, "data_class": t.data_class,
                         "source_dataset": t.dataset.slug}
    if detail:
        d["awards"] = [{"id": a.id, "supplier_id": a.supplier_id, "value_minor": a.value_minor, "awarded_date": a.awarded_date,
                        "link": {"method": a.link_method, "confidence": a.link_confidence, "evidence": a.link_evidence}} for a in t.awards]
        d["number_of_tenderers"] = t.number_of_tenderers
    return d


@router.get("/api/v1/tenders")
def api_tenders(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    f = search.TenderFilters.from_params(request.query_params)
    res = search.search_tenders(db, f, today())
    return {"meta": META, "total": res["total"], "page": res["page"], "pages": res["pages"], "excluded_for_missing_value": res["excluded_no_value"],
            "results": [_tender_json(t) for t in res["rows"]]}


@router.get("/api/v1/tenders/{tid}")
def api_tender(tid: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    t = db.get(m.Tender, tid)
    if not t:
        raise HTTPException(404, "Not found")
    return {"meta": META, "tender": _tender_json(t, True)}


@router.get("/api/v1/contracts/{cid}")
def api_contract(cid: int, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    c = db.get(m.Contract, cid)
    if not c:
        raise HTTPException(404, "Not found")
    viewer = api_key_user(request, db) or session_user(request, db)
    visible = indicators_visible(viewer)
    inds = exports.indicator_results(db, "contract", cid) if visible else []
    return {"meta": META, "contract": {
        "id": c.id, "tender_id": c.tender_id, "original_value_minor": c.value_minor, "currency": c.currency, "signed_date": c.signed_date,
        "end_date": c.end_date, "completion_documented": c.completion_documented,
        "amendments": [{"ref": a.amend_ref, "date": a.date, "kind": a.kind, "value_change_minor": a.value_change_minor,
                        "days_extension": a.days_extension, "rationale": a.rationale} for a in c.amendments],
        "indicators_visible": visible,
        "indicators_note": None if visible else "Risk indicators are available to verified accounts only.",
        "indicators": [{"id": r.indicator, "confidence": r.confidence, "explanation": r.explanation, "computed_on": r.computed_on,
                        "supporting": r.supporting, "inputs": r.inputs, "statement": DISCLAIMER} for r in inds]}}


@router.get("/api/v1/suppliers/{sid}")
def api_supplier(sid: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    s = db.get(m.Supplier, sid)
    if not s:
        raise HTTPException(404, "Not found")
    aw = list(db.scalars(select(m.Award).where(m.Award.supplier_id == sid)))
    return {"meta": META, "supplier": {"id": s.id, "name": s.name, "identifier": {"scheme": s.identifier_scheme, "id": s.identifier_id},
            "awards": [{"id": a.id, "tender_id": a.tender_id, "value_minor": a.value_minor, "awarded_date": a.awarded_date,
                        "link_confidence": a.link_confidence} for a in aw],
            "caution": "Frequency of awards is not evidence of misconduct."}}


@router.get("/api/v1/entities/{eid}")
def api_entity(eid: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    e = db.get(m.Entity, eid)
    if not e:
        raise HTTPException(404, "Not found")
    n = db.scalar(select(func.count(m.Tender.id)).where(m.Tender.entity_id == eid))
    return {"meta": META, "entity": {"id": e.id, "name": e.name, "county": e.county or None, "tenders": n}}


@router.get("/api/v1/indicators")
def api_indicators(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = load_config()
    run = db.scalar(select(m.IndicatorRun).where(m.IndicatorRun.is_current.is_(True)))
    return {"meta": META, "methodology_version": cfg["methodology_version"], "thresholds": {k: v for k, v in cfg.items() if k != "methodology_version"},
            "definitions": DEFS, "current_run": None if not run else {"id": run.id, "reference_date": run.reference_date, "config_hash": run.config_hash,
                                                                         "data_fingerprint": run.data_fingerprint, "result_hash": run.result_hash}}


@router.get("/api/v1/analytics")
def api_analytics(fy: str = "", db: Session = Depends(get_db)) -> dict[str, Any]:
    out = analytics.compute(db, fy if analytics.fy_bounds(fy) else None)
    return {"meta": META, "analytics": out}


@router.get("/api/v1/sources")
def api_sources(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"meta": META, "sources": [{"slug": d.slug, "name": d.name, "url": d.url, "data_class": d.data_class, "licence_status": d.licence_status,
                                         "access_status": d.access_status, "product_status": d.product_status}
                                        for d in db.scalars(select(m.SourceDataset).order_by(m.SourceDataset.id))]}


def exporter(request: Request, db: Session) -> m.User:
    user = api_key_user(request, db) or session_user(request, db)
    if user is None:
        raise HTTPException(401, "Authentication required (session or X-API-Key)")
    if user.role not in {"analyst", "moderator", "admin"}:
        raise HTTPException(403, "Exports require an analyst role")
    if not limiter.allow(f"export:{user.id}", 20, 3600):
        raise HTTPException(429, "Export rate limit reached")
    return user


@router.get("/api/v1/export/tenders.{fmt}")
@router.get("/export/tenders.{fmt}")
def export_tenders(fmt: str, request: Request, db: Session = Depends(get_db)) -> Response:
    if fmt not in {"csv", "json"}:
        raise HTTPException(404)
    user = exporter(request, db)
    f = search.TenderFilters.from_params(request.query_params)
    res = search.search_tenders(db, f, today(), page_size=None)
    tenders = res["rows"][: exports.RESEARCH_ROW_CAP]
    rows = exports.tender_rows(db, tenders)
    db.add(m.ExportLog(user_id=user.id, kind="tenders", fmt=fmt, query=f.as_query(), row_count=len(rows)))
    db.commit()
    audit(db, request, user, "export.tenders", fmt, f"{len(rows)} rows")
    cov = analytics.compute(db, None)["coverage"]["statement"]
    meta = {**META, "coverage_statement": cov, "truncated": res["total"] > len(rows), "row_cap": exports.RESEARCH_ROW_CAP,
            "excluded_for_missing_value": res["excluded_no_value"], "use": "Non-commercial research use only until PPRA reuse terms are confirmed."}
    if fmt == "json":
        return Response(exports.to_json(rows, meta), media_type="application/json",
                        headers={"Content-Disposition": "attachment; filename=tenderlens-tenders.json"})
    body = "# " + cov.replace("\n", " ") + "\n# " + META["licence_note"] + "\n" + exports.to_csv(rows)
    return Response(body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=tenderlens-tenders.csv"})


@router.get("/api/v1/export/full.json")
def export_full(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    """Commercial-tier full dataset export. Disabled by configuration until PPRA confirms reuse in writing."""
    exporter(request, db)
    if not settings.commercial_exports:
        raise HTTPException(403, "Commercial exports are disabled. They require written confirmation of reuse rights from PPRA "
                                 "(outstanding external dependency); see docs/DECISIONS.md.")
    return JSONResponse({"meta": META, "tenders": exports.tender_rows(db, list(db.scalars(select(m.Tender).order_by(m.Tender.id))))})
