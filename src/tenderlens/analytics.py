"""Coverage-aware analytics. Every result carries its coverage block and inputs; nothing is ever labelled a national total."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any

from sqlalchemy import Integer, case, cast, func, literal, select
from sqlalchemy.orm import Session

from . import models as m

VERSION = "1.0.0"
LOW_COVERAGE = 0.60


def fy_bounds(fy: str | None) -> tuple[str, str] | None:
    """Kenyan financial year '2025/26' -> (2025-07-01, 2026-06-30)."""
    if not fy:
        return None
    try:
        a, b = fy.split("/")
        y = int(a)
        if int(b) != (y + 1) % 100:
            return None
        return f"{y}-07-01", f"{y + 1}-06-30"
    except ValueError:
        return None


def fy_options(db: Session) -> list[str]:
    dates = [d for d in db.scalars(select(m.Award.awarded_date).where(m.Award.awarded_date.is_not(None)).distinct()) if d]
    fys = set()
    for d in dates:
        y, mo = int(d[:4]), int(d[5:7])
        s = y if mo >= 7 else y - 1
        fys.add(f"{s}/{str(s + 1)[2:]}")
    return sorted(fys, reverse=True)


def _tender_passed():  # type: ignore[no-untyped-def]
    has_award = select(m.Award.id).where(m.Award.tender_id == m.Tender.id).exists()
    one = literal(1)
    zero = literal(0)
    passed = (case((m.Tender.method != "", one), else_=zero) + case((m.Tender.published_date.is_not(None), one), else_=zero)
              + case((m.Tender.closing_date.is_not(None), one), else_=zero) + case((m.Tender.estimate_minor.is_not(None), one), else_=zero)
              + case(((m.Tender.status == "complete") & has_award, one), else_=zero))
    applicable = literal(4) + case((m.Tender.status == "complete", one), else_=zero)
    return passed, applicable


def pct(n: int, d: int) -> float | None:
    return round(100 * n / d, 1) if d else None


def compute(db: Session, fy: str | None = None) -> dict[str, Any]:
    bounds = fy_bounds(fy)
    T, A, C = m.Tender, m.Award, m.Contract
    t_scope = []
    a_scope = [A.currency == "KES"]
    if bounds:
        t_scope = [T.published_date >= bounds[0], T.published_date <= bounds[1]]
        a_scope += [A.awarded_date >= bounds[0], A.awarded_date <= bounds[1]]
    n_t = db.scalar(select(func.count(T.id)).where(*t_scope)) or 0
    n_t_est = db.scalar(select(func.count(T.id)).where(*t_scope, T.estimate_minor.is_not(None))) or 0
    n_complete = db.scalar(select(func.count(T.id)).where(*t_scope, T.status == "complete")) or 0
    n_complete_aw = db.scalar(select(func.count(T.id)).where(*t_scope, T.status == "complete",
                                                              select(A.id).where(A.tender_id == T.id).exists())) or 0
    all_a = [A.awarded_date >= bounds[0], A.awarded_date <= bounds[1]] if bounds else []
    n_a = db.scalar(select(func.count(A.id)).where(*all_a)) or 0
    n_a_val = db.scalar(select(func.count(A.id)).where(*all_a, A.value_minor.is_not(None))) or 0
    n_a_ct = db.scalar(select(func.count(A.id)).where(*all_a, select(C.id).where(C.award_id == A.id).exists())) or 0
    n_a_sup = db.scalar(select(func.count(A.id)).where(*all_a, A.supplier_id.is_not(None))) or 0
    passed, applicable = _tender_passed()
    fp, fa = db.execute(select(func.coalesce(func.sum(passed), 0), func.coalesce(func.sum(applicable), 0)).where(*t_scope)).one()

    # entity-level completeness
    ent_rows = db.execute(select(T.entity_id, func.sum(passed), func.sum(applicable), func.count(T.id)).where(*t_scope, T.entity_id.is_not(None))
                          .group_by(T.entity_id)).all()
    ent_reporting = len(ent_rows)
    ent_below = sum(1 for _e, p, a, _n in ent_rows if a and p / a < 0.75)

    datasets = [{"slug": d.slug, "name": d.name, "data_class": d.data_class, "licence_status": d.licence_status}
                for d in db.scalars(select(m.SourceDataset).where(m.SourceDataset.id.in_(select(T.dataset_id).distinct())).order_by(m.SourceDataset.slug))]
    issues = {code: n for code, n in db.execute(select(m.QualityIssue.code, func.count()).group_by(m.QualityIssue.code).order_by(m.QualityIssue.code))}
    comp_pct = pct(int(fp or 0), int(fa or 0))
    coverage: dict[str, Any] = {
        "tenders_in_scope": n_t, "tenders_with_estimate_pct": pct(n_t_est, n_t), "complete_tenders": n_complete,
        "complete_with_award_pct": pct(n_complete_aw, n_complete), "awards_in_scope": n_a, "awards_with_value_pct": pct(n_a_val, n_a),
        "awards_with_contract_pct": pct(n_a_ct, n_a), "awards_with_supplier_pct": pct(n_a_sup, n_a), "entities_reporting": ent_reporting,
        "entities_below_75pct_completeness": ent_below, "field_completeness_pct": comp_pct, "datasets": datasets,
        "quality_issue_counts": issues,
    }
    names = ", ".join(d["name"] for d in datasets) or "no dataset loaded"
    coverage["statement"] = (
        f"Figures cover only records loaded from: {names}. {n_t} tender records in scope; "
        f"{coverage['tenders_with_estimate_pct'] if coverage['tenders_with_estimate_pct'] is not None else 'n/a'}% publish an estimate; "
        f"field completeness is {comp_pct if comp_pct is not None else 'n/a'}%; {ent_below} of {ent_reporting} reporting entities are below 75%. "
        "Values are RECORDED in loaded data. They are not national totals and must not be read as total public spending.")

    # value aggregates (KES only)
    var_sum = func.coalesce(select(func.sum(m.Amendment.value_change_minor)).where(m.Amendment.contract_id == C.id, m.Amendment.kind == "variation")
                            .scalar_subquery(), 0)
    ct_scope = [C.currency == "KES", C.value_minor.is_not(None)]
    if bounds:
        ct_scope += [C.award_id.in_(select(A.id).where(A.awarded_date >= bounds[0], A.awarded_date <= bounds[1]))]
    orig, cur, nct = db.execute(select(func.coalesce(func.sum(C.value_minor), 0), func.coalesce(func.sum(C.value_minor + var_sum), 0), func.count(C.id))
                                .where(*ct_scope)).one()
    n_var = db.scalar(select(func.count(func.distinct(m.Amendment.contract_id))).where(m.Amendment.kind == "variation",
                                                                                          m.Amendment.contract_id.in_(select(C.id).where(*ct_scope)))) or 0
    aw_val = db.scalar(select(func.coalesce(func.sum(A.value_minor), 0)).where(*a_scope, A.value_minor.is_not(None))) or 0
    kpis = {"recorded_award_value_minor": int(aw_val or 0), "recorded_contract_original_value_minor": int(orig or 0),
            "recorded_contract_current_value_minor": int(cur or 0), "contracts_with_value": int(nct or 0), "contracts_with_variation": int(n_var or 0)}

    def top(group_col: Any, name_col: Any, joiner: Any, n: int = 10) -> list[dict[str, Any]]:
        q = (select(group_col, name_col, func.count(A.id), func.coalesce(func.sum(A.value_minor), 0)).select_from(A).join(T, T.id == A.tender_id)
             .join(joiner[0], joiner[1]).where(*a_scope).group_by(group_col, name_col).order_by(func.sum(A.value_minor).desc().nulls_last(), group_col).limit(n))
        return [{"id": i, "name": nm, "awards": c, "value_minor": int(v)} for i, nm, c, v in db.execute(q)]

    by_entity = top(m.Entity.id, m.Entity.name, (m.Entity, m.Entity.id == T.entity_id))
    by_supplier = top(m.Supplier.id, m.Supplier.name, (m.Supplier, m.Supplier.id == A.supplier_id))

    def by_tender_dim(col: Any) -> list[dict[str, Any]]:
        q = (select(col, func.count(A.id), func.coalesce(func.sum(A.value_minor), 0)).select_from(A).join(T, T.id == A.tender_id)
             .where(*a_scope, col != "").group_by(col).order_by(func.sum(A.value_minor).desc().nulls_last(), col))
        return [{"name": nm, "awards": c, "value_minor": int(v)} for nm, c, v in db.execute(q)]

    by_sector, by_method = by_tender_dim(T.sector), by_tender_dim(T.method)

    # county: tenders + completeness (for the cartogram; hatch where coverage low)
    county_rows = db.execute(select(T.county, func.count(T.id), func.sum(passed), func.sum(applicable), func.coalesce(func.sum(T.estimate_minor), 0))
                             .where(*t_scope, T.county != "").group_by(T.county).order_by(T.county)).all()
    by_county = [{"county": c, "tenders": n, "completeness_pct": pct(int(p or 0), int(a or 0)), "estimate_value_minor": int(v),
                  "low_coverage": bool(a and p / a < LOW_COVERAGE)} for c, n, p, a, v in county_rows]
    no_county = db.scalar(select(func.count(T.id)).where(*t_scope, T.county == "")) or 0

    # trend by quarter of award date
    year = cast(func.substr(A.awarded_date, 1, 4), Integer)
    month = cast(func.substr(A.awarded_date, 6, 2), Integer)
    q = (select(year, month, func.count(A.id), func.coalesce(func.sum(A.value_minor), 0)).where(*a_scope, A.awarded_date.is_not(None))
         .group_by(year, month).order_by(year, month))
    quarters: dict[str, list[int]] = {}
    for y, mo, c, v in db.execute(q):
        k = f"{y}-Q{(int(mo) - 1) // 3 + 1}"
        cur_q = quarters.setdefault(k, [0, 0])
        cur_q[0] += c
        cur_q[1] += int(v or 0)
    trend = [{"quarter": k, "awards": v[0], "value_minor": v[1]} for k, v in sorted(quarters.items())]

    out = {"version": VERSION, "fy": fy or "all", "period": list(bounds) if bounds else None, "coverage": coverage, "kpis": kpis,
           "by_entity": by_entity, "by_supplier": by_supplier, "by_sector": by_sector, "by_method": by_method, "by_county": by_county,
           "tenders_without_county": no_county, "trend": trend}
    return out


def output_hash(out: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(out, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def snapshot(db: Session, fy: str | None) -> m.AnalyticsSnapshot:
    out = compute(db, fy)
    inputs = {"fy": fy or "all", "version": VERSION, "tenders": db.scalar(select(func.count(m.Tender.id))),
              "awards": db.scalar(select(func.count(m.Award.id))), "contracts": db.scalar(select(func.count(m.Contract.id))),
              "amendments": db.scalar(select(func.count(m.Amendment.id))), "max_raw_release_id": db.scalar(select(func.max(m.RawRelease.id)))}
    snap = m.AnalyticsSnapshot(version=VERSION, inputs=inputs, output=out, output_hash=output_hash(out))
    db.add(snap)
    db.commit()
    return snap


def verify_snapshot(db: Session, snap: m.AnalyticsSnapshot) -> bool:
    return output_hash(compute(db, snap.inputs.get("fy") if snap.inputs.get("fy") != "all" else None)) == snap.output_hash


def today_ref(ref: date) -> str:
    return ref.isoformat()


_CACHE: dict[tuple[str, int, int], tuple[float, dict[str, Any]]] = {}


def coverage_cached(db: Session, ttl: float = 30.0) -> dict[str, Any]:
    """Coverage block for page banners. Cached briefly per database and data state so list pages stay cheap."""
    import time
    key = (str(db.get_bind().engine.url), db.scalar(select(func.coalesce(func.max(m.RawRelease.id), 0))) or 0,
           db.scalar(select(func.coalesce(func.max(m.RecordHistory.id), 0))) or 0)
    hit = _CACHE.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    cov: dict[str, Any] = compute(db, None)["coverage"]
    _CACHE[key] = (time.monotonic(), cov)
    return cov
