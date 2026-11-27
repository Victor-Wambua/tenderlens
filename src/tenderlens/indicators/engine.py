"""Transparent, reproducible risk-indicator engine.

Pure functions over a Snapshot (no DB access) so golden tests can use hand-computed fixtures.
Indicators are for further investigation - never allegations. No numeric "risk score" is produced.
"""
from __future__ import annotations

import hashlib
import json
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..models import now

THRESHOLDS_PATH = Path(__file__).with_name("thresholds.json")


def load_config() -> dict[str, Any]:
    return json.loads(THRESHOLDS_PATH.read_text())  # type: ignore[no-any-return]


@dataclass
class TenderRow:
    id: int
    ocid: str
    entity_id: int | None
    category: str
    sector: str
    method: str
    status: str
    published_date: str | None
    closing_date: str | None
    estimate_minor: int | None
    number_of_tenderers: int | None


@dataclass
class AwardRow:
    id: int
    tender_id: int
    supplier_id: int | None
    value_minor: int | None
    currency: str
    awarded_date: str | None


@dataclass
class ContractRow:
    id: int
    award_id: int
    tender_id: int
    value_minor: int | None
    currency: str
    end_date: str | None
    completion_documented: bool


@dataclass
class AmendmentRow:
    contract_id: int
    kind: str
    value_change_minor: int | None
    days_extension: int | None
    rationale: str


@dataclass
class Snapshot:
    tenders: list[TenderRow] = field(default_factory=list)
    awards: list[AwardRow] = field(default_factory=list)
    contracts: list[ContractRow] = field(default_factory=list)
    amendments: list[AmendmentRow] = field(default_factory=list)


@dataclass
class Result:
    indicator: str
    subject_type: str
    subject_id: int
    confidence: str
    explanation: str
    supporting: list[dict[str, Any]]
    inputs: dict[str, Any]


def load_snapshot(db: Session) -> Snapshot:
    s = Snapshot()
    for t in db.scalars(select(m.Tender).order_by(m.Tender.id)):
        s.tenders.append(TenderRow(t.id, t.ocid, t.entity_id, t.category, t.sector, t.method, t.status, t.published_date,
                                   t.closing_date, t.estimate_minor, t.number_of_tenderers))
    for a in db.scalars(select(m.Award).order_by(m.Award.id)):
        s.awards.append(AwardRow(a.id, a.tender_id, a.supplier_id, a.value_minor, a.currency, a.awarded_date))
    for c in db.scalars(select(m.Contract).order_by(m.Contract.id)):
        s.contracts.append(ContractRow(c.id, c.award_id, c.tender_id, c.value_minor, c.currency, c.end_date, c.completion_documented))
    for am in db.scalars(select(m.Amendment).order_by(m.Amendment.id)):
        s.amendments.append(AmendmentRow(am.contract_id, am.kind, am.value_change_minor, am.days_extension, am.rationale))
    return s


def fingerprint(s: Snapshot) -> str:
    payload = json.dumps(asdict_snapshot(s), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def asdict_snapshot(s: Snapshot) -> dict[str, Any]:
    return {"tenders": [asdict(x) for x in s.tenders], "awards": [asdict(x) for x in s.awards],
            "contracts": [asdict(x) for x in s.contracts], "amendments": [asdict(x) for x in s.amendments]}


def fmt_kes(minor: int) -> str:
    return f"KES {minor / 100:,.2f}"


def entity_completeness(s: Snapshot) -> dict[int, tuple[int, int, int]]:
    """entity_id -> (passed, applicable, n_tenders). Field completeness - see METHODOLOGY I7."""
    awarded = {a.tender_id for a in s.awards}
    out: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0])
    for t in s.tenders:
        if t.entity_id is None:
            continue
        checks = [bool(t.method), bool(t.published_date), bool(t.closing_date), t.estimate_minor is not None]
        if t.status == "complete":
            checks.append(t.id in awarded)
        o = out[t.entity_id]
        o[0] += sum(checks)
        o[1] += len(checks)
        o[2] += 1
    return {k: (v[0], v[1], v[2]) for k, v in out.items()}


def compute(s: Snapshot, ref: date, cfg: dict[str, Any]) -> list[Result]:
    res: list[Result] = []
    tenders = {t.id: t for t in s.tenders}
    awards = {a.id: a for a in s.awards}
    amends: dict[int, list[AmendmentRow]] = defaultdict(list)
    for am in s.amendments:
        amends[am.contract_id].append(am)

    # ---- I1
    for c in s.contracts:
        t, a = tenders[c.tender_id], awards[c.award_id]
        missing = []
        if c.value_minor is None:
            missing.append("contract value")
        if t.number_of_tenderers is None:
            missing.append("number of tenderers")
        if a.awarded_date is None:
            missing.append("award date")
        if missing:
            res.append(Result("I1", "contract", c.id, "High", "Fields not published: " + ", ".join(missing) + ".",
                              [{"type": "tender", "id": t.id, "ref": t.ocid}], {"missing": missing}))

    # ---- I3 / I6 per contract
    c3, c6 = cfg["I3"], cfg["I6"]
    for c in s.contracts:
        ams = amends.get(c.id, [])
        t = tenders[c.tender_id]
        sup = [{"type": "tender", "id": t.id, "ref": t.ocid}]
        vchg = [x for x in ams if x.kind == "variation" and x.value_change_minor is not None]
        if c.value_minor and vchg:
            total = sum(x.value_change_minor or 0 for x in vchg)
            pct = total / c.value_minor
            if pct > c3["max_cumulative_increase"]:
                conf = "High" if all(x.rationale for x in vchg) else "Medium"
                res.append(Result("I3", "contract", c.id, conf,
                                  f"Recorded variations add {pct * 100:.1f}% to the original value ({fmt_kes(c.value_minor)} + {fmt_kes(total)}; {len(vchg)} amendments).",
                                  sup, {"original_minor": c.value_minor, "variation_total_minor": total, "pct": round(pct, 6), "n": len(vchg),
                                        "threshold": c3["max_cumulative_increase"]}))
        ext = [x for x in ams if x.kind == "extension"]
        if len(ext) >= c6["min_extensions"]:
            days = sum(x.days_extension or 0 for x in ext)
            res.append(Result("I6", "contract", c.id, "High", f"{len(ext)} time extensions totalling {days} days.", sup,
                              {"n": len(ext), "days": days, "threshold": c6["min_extensions"]}))

    # ---- I5
    for c in s.contracts:
        t = tenders[c.tender_id]
        if t.number_of_tenderers is not None and t.number_of_tenderers <= cfg["I5"]["max_bidders"] and "open" in t.method.lower():
            res.append(Result("I5", "contract", c.id, "Medium", f"Open tender with {t.number_of_tenderers} published tenderer(s).",
                              [{"type": "tender", "id": t.id, "ref": t.ocid}],
                              {"tenderers": t.number_of_tenderers, "method": t.method, "threshold": cfg["I5"]["max_bidders"]}))

    # ---- I8
    grace = cfg["I8"]["grace_days"]
    for c in s.contracts:
        if c.end_date and not c.completion_documented:
            overdue = (ref - date.fromisoformat(c.end_date)).days
            if overdue > grace:
                t = tenders[c.tender_id]
                res.append(Result("I8", "contract", c.id, "Medium",
                                  f"End date {c.end_date} passed {overdue} days ago; no completion record published.",
                                  [{"type": "tender", "id": t.id, "ref": t.ocid}], {"end_date": c.end_date, "days_overdue": overdue, "grace_days": grace}))

    # ---- I4
    c4 = cfg["I4"]
    groups: dict[tuple[str, str], list[ContractRow]] = defaultdict(list)
    for c in s.contracts:
        t = tenders[c.tender_id]
        if c.value_minor and c.currency == "KES" and t.category and t.sector:
            groups[(t.category, t.sector)].append(c)
    for (cat, sec), cs in sorted(groups.items()):
        for c in cs:
            others = [o.value_minor for o in cs if o.id != c.id and o.value_minor]
            if len(others) < c4["min_comparables"] or not c.value_minor:
                continue
            med = statistics.median(others)
            ratio = c.value_minor / med
            if ratio > c4["high_ratio"] or ratio < c4["low_ratio"]:
                disp = max(others) / min(others)
                conf = "Low" if disp > c4["low_confidence_dispersion"] else "Medium"
                t = tenders[c.tender_id]
                res.append(Result("I4", "contract", c.id, conf,
                                  f"Contract value is {ratio:.2f}x the median ({fmt_kes(int(med))}) of {len(others)} comparable {cat} contracts in sector '{sec}'.",
                                  [{"type": "tender", "id": t.id, "ref": t.ocid}],
                                  {"value_minor": c.value_minor, "median_minor": med, "ratio": round(ratio, 6), "n_comparables": len(others),
                                   "dispersion": round(disp, 4), "category": cat, "sector": sec}))

    # ---- I2 (entity x supplier)
    c2 = cfg["I2"]
    comp = entity_completeness(s)
    start = ref - timedelta(days=c2["window_days"])
    by_entity: dict[int, list[AwardRow]] = defaultdict(list)
    for a in s.awards:
        t = tenders[a.tender_id]
        if t.entity_id and a.value_minor and a.currency == "KES" and a.awarded_date and start <= date.fromisoformat(a.awarded_date) <= ref:
            by_entity[t.entity_id].append(a)
    for eid, aws in sorted(by_entity.items()):
        total = sum(a.value_minor or 0 for a in aws)
        per: dict[int, list[AwardRow]] = defaultdict(list)
        for a in aws:
            if a.supplier_id:
                per[a.supplier_id].append(a)
        for sid, mine in sorted(per.items()):
            share = sum(a.value_minor or 0 for a in mine) / total
            if len(mine) >= c2["min_awards"] and share >= c2["min_value_share"]:
                passed, appl, _n = comp.get(eid, (1, 1, 0))
                if appl and passed / appl < c2["low_confidence_below_completeness"]:
                    conf = "Low"
                elif len(mine) >= c2["high_confidence_min_awards"]:
                    conf = "High"
                else:
                    conf = "Medium"
                res.append(Result("I2", "supplier", sid, conf,
                                  f"{len(mine)} awards from one entity within {c2['window_days']} days, {share * 100:.0f}% of that entity's published award value in the window.",
                                  [{"type": "tender", "id": a.tender_id, "ref": tenders[a.tender_id].ocid, "award_id": a.id} for a in sorted(mine, key=lambda x: x.id)],
                                  {"entity_id": eid, "n_awards": len(mine), "share": round(share, 6), "supplier_value_minor": sum(a.value_minor or 0 for a in mine),
                                   "entity_value_minor": total, "window_start": start.isoformat(), "window_end": ref.isoformat()}))

    # ---- I7
    c7 = cfg["I7"]
    for eid, (passed, appl, n) in sorted(comp.items()):
        if n >= c7["min_tenders"] and appl and passed / appl < c7["min_completeness"]:
            res.append(Result("I7", "entity", eid, "Medium",
                              f"{passed} of {appl} applicable fields populated ({passed / appl * 100:.0f}%) across {n} tender records.", [],
                              {"passed": passed, "applicable": appl, "tenders": n, "completeness": round(passed / appl, 6), "threshold": c7["min_completeness"]}))
    res.sort(key=lambda r: (r.indicator, r.subject_type, r.subject_id))
    return res


def result_hash(results: list[Result]) -> str:
    payload = json.dumps([asdict(r) for r in results], sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def config_hash(cfg: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()


def run_indicators(db: Session, ref: date, cfg: dict[str, Any] | None = None) -> m.IndicatorRun:
    cfg = cfg or load_config()
    snap = load_snapshot(db)
    results = compute(snap, ref, cfg)
    for old in db.scalars(select(m.IndicatorRun).where(m.IndicatorRun.is_current.is_(True))):
        old.is_current = False
    run = m.IndicatorRun(reference_date=ref.isoformat(), methodology_version=cfg["methodology_version"], config=cfg,
                         config_hash=config_hash(cfg), data_fingerprint=fingerprint(snap), result_hash=result_hash(results),
                         result_count=len(results), created_at=now())
    db.add(run)
    db.flush()
    for r in results:
        db.add(m.IndicatorResult(run_id=run.id, indicator=r.indicator, subject_type=r.subject_type, subject_id=r.subject_id,
                                 confidence=r.confidence, explanation=r.explanation, supporting=r.supporting, inputs=r.inputs,
                                 computed_on=ref.isoformat()))
    db.commit()
    return run


def verify_run(db: Session, run: m.IndicatorRun) -> tuple[bool, str]:
    """Recompute from the CURRENT data using the STORED config + reference date; compare to the stored hashes."""
    snap = load_snapshot(db)
    if fingerprint(snap) != run.data_fingerprint:
        return False, "data changed since this run (fingerprint differs); recompute a new run to compare"
    results = compute(snap, date.fromisoformat(run.reference_date), run.config)
    ok = result_hash(results) == run.result_hash
    return ok, "recomputed result hash matches stored run" if ok else "recomputed result hash differs"
