"""CSV/JSON exports with mandatory provenance and licence-status columns, and printable source-linked reports."""
from __future__ import annotations

import csv
import io
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .sources import LICENCE_UNDECLARED

RESEARCH_ROW_CAP = 5000
FORMULA_CHARS = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(v: Any) -> Any:
    """Neutralise spreadsheet formula injection."""
    if isinstance(v, str) and v.startswith(FORMULA_CHARS):
        return "'" + v
    return v


def tender_rows(db: Session, tenders: list[m.Tender]) -> list[dict[str, Any]]:
    rows = []
    for t in tenders:
        raw = db.get(m.RawRelease, t.raw_release_id) if t.raw_release_id else None
        awards = t.awards
        rows.append({
            "ocid": t.ocid, "title": t.title, "entity": t.entity.name if t.entity else "", "county": t.county, "sector": t.sector,
            "category": t.category, "method": t.method, "status": t.status, "published_date": t.published_date or "",
            "closing_date": t.closing_date or "", "estimate_kes": "" if t.estimate_minor is None else f"{t.estimate_minor / 100:.2f}",
            "number_of_tenderers": "" if t.number_of_tenderers is None else t.number_of_tenderers,
            "supplier": "; ".join(a.supplier.name for a in awards if a.supplier),
            "award_value_kes": "; ".join("" if a.value_minor is None else f"{a.value_minor / 100:.2f}" for a in awards),
            "data_class": t.data_class, "source_dataset": t.dataset.name, "source_url": raw.source_url if raw else "",
            "retrieved_at": raw.retrieved_at.isoformat() if raw else "", "content_hash": raw.content_hash if raw else "",
            "licence_status": t.dataset.licence_status if t.dataset.licence_status else LICENCE_UNDECLARED,
            "note": "Recorded values in loaded data; see coverage statement. Not an allegation of wrongdoing.",
        })
    return rows


def to_csv(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow({k: csv_safe(v) for k, v in r.items()})
    return buf.getvalue()


def to_json(rows: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    return json.dumps({"meta": meta, "records": rows}, indent=1, ensure_ascii=False)


def indicator_results(db: Session, subject_type: str, subject_id: int) -> list[m.IndicatorResult]:
    run = db.scalar(select(m.IndicatorRun).where(m.IndicatorRun.is_current.is_(True)))
    if not run:
        return []
    return list(db.scalars(select(m.IndicatorResult).where(m.IndicatorResult.run_id == run.id, m.IndicatorResult.subject_type == subject_type,
                                                           m.IndicatorResult.subject_id == subject_id).order_by(m.IndicatorResult.indicator)))
