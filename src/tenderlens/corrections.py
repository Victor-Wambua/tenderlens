"""Corrections workflow: public submission -> moderator decision -> change applied with full history."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .geo import COUNTIES

EDITABLE: dict[str, set[str]] = {
    "tender": {"title", "sector", "category", "method", "county"},
    "supplier": {"name", "county"},
    "award": {"supplier_id"},
}
KINDS = ("wrong-value", "wrong-link", "missing-info", "other")
CATEGORIES = {"goods", "works", "services", ""}
MODELS = {"tender": m.Tender, "supplier": m.Supplier, "award": m.Award, "contract": m.Contract, "entity": m.Entity}


class CorrectionError(ValueError):
    pass


def submit(db: Session, record_type: str, record_id: int, kind: str, description: str, proposed_field: str = "",
           proposed_value: str = "", email: str = "", user: m.User | None = None) -> m.Correction:
    if record_type not in MODELS:
        raise CorrectionError("Unknown record type")
    if kind not in KINDS:
        raise CorrectionError("Unknown correction kind")
    if db.get(MODELS[record_type], record_id) is None:
        raise CorrectionError("Record not found")
    description = description.strip()
    if len(description) < 10:
        raise CorrectionError("Please describe the problem in at least 10 characters")
    if len(description) > 4000:
        raise CorrectionError("Description is too long")
    if proposed_field and proposed_field not in EDITABLE.get(record_type, set()):
        raise CorrectionError("That field cannot be corrected through this form")
    if "@" not in email and not user:
        raise CorrectionError("A contact email is required so we can reply")
    c = m.Correction(record_type=record_type, record_id=record_id, kind=kind, description=description, proposed_field=proposed_field,
                     proposed_value=proposed_value[:300], contact_email=email[:255], submitted_by=user.id if user else None)
    db.add(c)
    db.commit()
    return c


def _validate(record_type: str, field: str, value: str) -> str:
    if field == "county" and value and value not in COUNTIES:
        raise CorrectionError("County must be one of the 47 counties")
    if field == "category" and value not in CATEGORIES:
        raise CorrectionError("Category must be goods, works or services")
    if field in {"title", "name"} and not value.strip():
        raise CorrectionError("Value cannot be empty")
    return value.strip()


def apply_change(db: Session, record_type: str, record_id: int, field: str, value: str, reason: str,
                 user: m.User, correction_id: int | None = None) -> m.RecordHistory:
    if field not in EDITABLE.get(record_type, set()):
        raise CorrectionError("Field not editable")
    rec: Any = db.get(MODELS[record_type], record_id)
    if rec is None:
        raise CorrectionError("Record not found")
    if record_type == "award" and field == "supplier_id":
        sup = db.get(m.Supplier, int(value)) if value.isdigit() else None
        if sup is None:
            raise CorrectionError("Supplier not found")
        old = str(rec.supplier_id) if rec.supplier_id else None
        rec.supplier_id = sup.id
        rec.supplier_name_raw = rec.supplier_name_raw or sup.name
        rec.link_method, rec.link_confidence, rec.link_locked = "manual", "high", True
        rec.link_evidence = f"Manual correction #{correction_id or '-'} by moderator: {reason}"
        new = str(sup.id)
    else:
        value = _validate(record_type, field, value)
        old = getattr(rec, field)
        setattr(rec, field, value)
        new = value
    h = m.RecordHistory(record_type=record_type, record_id=record_id, field=field, old_value=None if old is None else str(old),
                        new_value=new, reason=reason, changed_by=user.id, correction_id=correction_id)
    db.add(h)
    return h


def decide(db: Session, c: m.Correction, moderator: m.User, accept: bool, reason: str, value_override: str | None = None) -> m.Correction:
    if c.status != "open":
        raise CorrectionError("Already decided")
    reason = reason.strip()
    if len(reason) < 5:
        raise CorrectionError("A reason is required for every decision")
    if accept and c.proposed_field:
        apply_change(db, c.record_type, c.record_id, c.proposed_field, value_override if value_override is not None else c.proposed_value,
                     reason, moderator, c.id)
    c.status = "accepted" if accept else "rejected"
    c.decision_reason, c.decided_by = reason, moderator.id
    db.commit()
    return c


def apply_overrides(db: Session, tender: m.Tender) -> None:
    """Re-apply accepted corrections after a re-ingest so reviewed fixes are not silently overwritten."""
    rows = db.scalars(select(m.RecordHistory).where(m.RecordHistory.record_type == "tender", m.RecordHistory.record_id == tender.id)
                      .order_by(m.RecordHistory.id))
    latest = {h.field: h.new_value for h in rows}
    for f, v in latest.items():
        if f in EDITABLE["tender"] and v is not None:
            setattr(tender, f, v)


def open_count(db: Session, record_type: str, record_id: int) -> int:
    return len(list(db.scalars(select(m.Correction.id).where(m.Correction.record_type == record_type,
                                                              m.Correction.record_id == record_id, m.Correction.status == "open"))))
