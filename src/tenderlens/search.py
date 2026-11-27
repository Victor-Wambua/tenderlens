"""Tender discovery: filter builder + SQLite FTS5 full-text search (ILIKE fallback elsewhere)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from sqlalchemy import Select, and_, func, or_, select, text
from sqlalchemy.orm import Session

from . import models as m

SORTS: dict[str, Any] = {"newest": m.Tender.published_date.desc(), "closing": m.Tender.closing_date.asc(),
         "value_desc": m.Tender.estimate_minor.desc(), "value_asc": m.Tender.estimate_minor.asc()}
PAGE_SIZE = 10


def is_sqlite(db: Session) -> bool:
    return db.get_bind().dialect.name == "sqlite"


def ensure_fts(db: Session) -> None:
    db.execute(text("CREATE VIRTUAL TABLE IF NOT EXISTS tenders_fts USING fts5(title, description, entity, suppliers, ocid, tokenize='porter unicode61')"))


def rebuild_fts(db: Session) -> None:
    if not is_sqlite(db):
        return
    ensure_fts(db)
    db.execute(text("DELETE FROM tenders_fts"))
    db.execute(text(
        "INSERT INTO tenders_fts(rowid, title, description, entity, suppliers, ocid) "
        "SELECT t.id, t.title, t.description, COALESCE(e.name,''), "
        "COALESCE((SELECT group_concat(s.name,' ') FROM awards a JOIN suppliers s ON s.id=a.supplier_id WHERE a.tender_id=t.id),''), t.ocid "
        "FROM tenders t LEFT JOIN entities e ON e.id=t.entity_id"))
    db.commit()


def fts_query(q: str) -> str:
    toks = re.findall(r"\w+", q, flags=re.UNICODE)[:8]
    return " ".join(f'"{t}"*' for t in toks)


@dataclass
class TenderFilters:
    q: str = ""
    entity_id: int | None = None
    supplier_id: int | None = None
    county: str = ""
    sector: str = ""
    category: str = ""
    method: str = ""
    status: str = ""
    published_from: str = ""
    published_to: str = ""
    closing_within: int | None = None   # days from reference date
    value_min: int | None = None        # KES (major units)
    value_max: int | None = None
    sort: str = "newest"
    page: int = 1
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_params(cls, p: Any) -> TenderFilters:
        def i(k: str) -> int | None:
            v = p.get(k)
            try:
                return int(v) if v not in (None, "") else None
            except (TypeError, ValueError):
                return None

        def d(k: str) -> str:
            v = (p.get(k) or "").strip()
            try:
                date.fromisoformat(v)
                return v
            except ValueError:
                return ""
        sort = p.get("sort") or "newest"
        return cls(q=(p.get("q") or "").strip()[:200], entity_id=i("entity_id"), supplier_id=i("supplier_id"),
                   county=(p.get("county") or "")[:80], sector=(p.get("sector") or "")[:80], category=(p.get("category") or "")[:80],
                   method=(p.get("method") or "")[:80], status=(p.get("status") or "")[:40], published_from=d("published_from"),
                   published_to=d("published_to"), closing_within=i("closing_within"), value_min=i("value_min"),
                   value_max=i("value_max"), sort=sort if sort in SORTS else "newest", page=max(1, i("page") or 1))

    def as_query(self) -> dict[str, Any]:
        return {k: v for k, v in {
            "q": self.q, "entity_id": self.entity_id, "supplier_id": self.supplier_id, "county": self.county, "sector": self.sector,
            "category": self.category, "method": self.method, "status": self.status, "published_from": self.published_from,
            "published_to": self.published_to, "closing_within": self.closing_within, "value_min": self.value_min,
            "value_max": self.value_max, "sort": self.sort if self.sort != "newest" else ""}.items() if v not in (None, "")}


def _apply(db: Session, stmt: Select[Any], f: TenderFilters, ref: date, with_value: bool = True) -> Select[Any]:
    T = m.Tender
    if f.q:
        if is_sqlite(db):
            ensure_fts(db)
            ids = text("SELECT rowid FROM tenders_fts WHERE tenders_fts MATCH :q").bindparams(q=fts_query(f.q) or '""')
            stmt = stmt.where(T.id.in_(ids))
        else:
            like = f"%{f.q}%"
            stmt = stmt.where(or_(T.title.ilike(like), T.description.ilike(like), T.ocid.ilike(like)))
    for col, val in ((T.entity_id, f.entity_id), (T.county, f.county), (T.sector, f.sector), (T.category, f.category),
                     (T.method, f.method), (T.status, f.status)):
        if val not in (None, ""):
            stmt = stmt.where(col == val)
    if f.supplier_id:
        stmt = stmt.where(T.id.in_(select(m.Award.tender_id).where(m.Award.supplier_id == f.supplier_id)))
    if f.published_from:
        stmt = stmt.where(T.published_date >= f.published_from)
    if f.published_to:
        stmt = stmt.where(T.published_date <= f.published_to)
    if f.closing_within is not None:
        stmt = stmt.where(and_(T.closing_date >= ref.isoformat(), T.closing_date <= (ref + timedelta(days=f.closing_within)).isoformat(),
                               T.status == "active"))
    if with_value:
        if f.value_min is not None:
            stmt = stmt.where(T.estimate_minor >= f.value_min * 100)
        if f.value_max is not None:
            stmt = stmt.where(T.estimate_minor <= f.value_max * 100)
    return stmt


def search_tenders(db: Session, f: TenderFilters, ref: date, page_size: int | None = PAGE_SIZE) -> dict[str, Any]:
    base = _apply(db, select(m.Tender), f, ref)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    excluded = 0
    if f.value_min is not None or f.value_max is not None:
        no_val = _apply(db, select(m.Tender), f, ref, with_value=False).where(m.Tender.estimate_minor.is_(None))
        excluded = db.scalar(select(func.count()).select_from(no_val.subquery())) or 0
    order = SORTS[f.sort]
    stmt = base.order_by(order.nulls_last(), m.Tender.id)
    if page_size:
        stmt = stmt.limit(page_size).offset((f.page - 1) * page_size)
    rows = list(db.scalars(stmt))
    pages = max(1, -(-total // page_size)) if page_size else 1
    return {"rows": rows, "total": total, "pages": pages, "page": f.page, "excluded_no_value": excluded}


def facets(db: Session) -> dict[str, list[str]]:
    def distinct(col: Any) -> list[str]:
        return [v for v in db.scalars(select(col).where(col != "").distinct().order_by(col))]
    return {"county": distinct(m.Tender.county), "sector": distinct(m.Tender.sector), "category": distinct(m.Tender.category),
            "method": distinct(m.Tender.method), "status": distinct(m.Tender.status)}
