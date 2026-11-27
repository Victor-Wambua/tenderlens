"""Source-linked report snapshots built from evidence collections."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import analytics
from . import models as m
from .bootstrap import reference_date
from .exports import indicator_results
from .indicators.definitions import DEFS, DISCLAIMER
from .sources import LICENCE_UNDECLARED

ITEM_TYPES = {"tender", "contract", "supplier", "entity"}


def resolve_item(db: Session, it: m.CollectionItem) -> dict[str, Any] | None:
    t, i = it.item_type, it.item_id
    if t == "tender":
        r = db.get(m.Tender, i)
        if not r:
            return None
        raw = db.get(m.RawRelease, r.raw_release_id) if r.raw_release_id else None
        return {"type": t, "id": i, "label": r.title, "url": f"/tenders/{i}", "facts": {"OCID": r.ocid, "Entity": r.entity.name if r.entity else "Not published",
                "Status": r.status, "Estimate": "Not published" if r.estimate_minor is None else f"KES {r.estimate_minor / 100:,.0f}"},
                "source": {"dataset": r.dataset.name, "data_class": r.data_class, "retrieved_at": raw.retrieved_at.isoformat() if raw else "",
                           "content_hash": raw.content_hash if raw else "", "licence_status": r.dataset.licence_status or LICENCE_UNDECLARED},
                "indicators": [], "note": it.note}
    if t == "contract":
        c = db.get(m.Contract, i)
        if not c:
            return None
        raw = db.get(m.RawRelease, c.tender.raw_release_id) if c.tender.raw_release_id else None
        var = sum(a.value_change_minor or 0 for a in c.amendments if a.kind == "variation")
        return {"type": t, "id": i, "label": c.title, "url": f"/contracts/{i}", "facts": {
            "Supplier": c.award.supplier.name if c.award.supplier else "Not published",
            "Original value": "Not published" if c.value_minor is None else f"KES {c.value_minor / 100:,.0f}",
            "Recorded variations": f"KES {var / 100:,.0f}", "Amendments": str(len(c.amendments)), "End date": c.end_date or "Not published",
            "Completion record": "published" if c.completion_documented else "not published"},
            "source": {"dataset": c.tender.dataset.name, "data_class": c.tender.data_class, "retrieved_at": raw.retrieved_at.isoformat() if raw else "",
                       "content_hash": raw.content_hash if raw else "", "licence_status": c.tender.dataset.licence_status or LICENCE_UNDECLARED},
            "indicators": _inds(db, "contract", i), "note": it.note}
    if t == "supplier":
        s = db.get(m.Supplier, i)
        if not s:
            return None
        n = len(list(db.scalars(select(m.Award.id).where(m.Award.supplier_id == i))))
        return {"type": t, "id": i, "label": s.name, "url": f"/suppliers/{i}", "facts": {"Identifier": f"{s.identifier_scheme}/{s.identifier_id}" if s.identifier_id else "Not published",
                "Recorded awards": str(n)}, "source": {"dataset": "see supplier page", "data_class": s.data_class, "retrieved_at": "", "content_hash": "",
                "licence_status": LICENCE_UNDECLARED}, "indicators": _inds(db, "supplier", i), "note": it.note}
    if t == "entity":
        e = db.get(m.Entity, i)
        if not e:
            return None
        return {"type": t, "id": i, "label": e.name, "url": f"/entities/{i}", "facts": {"County": e.county or "Not published"},
                "source": {"dataset": "see entity page", "data_class": e.data_class, "retrieved_at": "", "content_hash": "", "licence_status": LICENCE_UNDECLARED},
                "indicators": _inds(db, "entity", i), "note": it.note}
    return None


def _inds(db: Session, st: str, sid: int) -> list[dict[str, Any]]:
    return [{"id": r.indicator, "name": DEFS[r.indicator]["name"], "confidence": r.confidence, "explanation": r.explanation,
             "computed_on": r.computed_on, "supporting": r.supporting} for r in indicator_results(db, st, sid)]


def build_snapshot(db: Session, col: m.Collection) -> dict[str, Any]:
    items = [x for x in (resolve_item(db, it) for it in col.items) if x]
    cov = analytics.compute(db, None)["coverage"]
    run = db.scalar(select(m.IndicatorRun).where(m.IndicatorRun.is_current.is_(True)))
    return {"generated_on": reference_date().isoformat(), "collection": col.name, "items": items, "coverage_statement": cov["statement"],
            "methodology_version": run.methodology_version if run else "n/a", "indicator_run_reference_date": run.reference_date if run else "n/a",
            "disclaimer": DISCLAIMER, "locked_sections": ["coverage", "indicator disclaimer", "source and licence status"]}
