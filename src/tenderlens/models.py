"""Relational schema. Portable across SQLite (dev/test) and PostgreSQL. Money = integer minor units."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


ROLES = ("user", "analyst", "contributor", "moderator", "admin")
PRIVILEGED = ("analyst", "moderator", "admin")  # MFA required


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="user")
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ApiKey(Base):
    __tablename__ = "api_keys"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    prefix: Mapped[str] = mapped_column(String(12), index=True)
    key_hash: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(80), default="")
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SourceDataset(Base):
    __tablename__ = "source_datasets"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(500), default="")
    data_class: Mapped[str] = mapped_column(String(40))  # see DATA_CLASSES
    licence_status: Mapped[str] = mapped_column(String(300), default="undeclared")
    access_status: Mapped[str] = mapped_column(String(300), default="")
    product_status: Mapped[str] = mapped_column(String(60), default="adapter")
    notes: Mapped[str] = mapped_column(Text, default="")


DATA_CLASSES = ("verified live", "verified historical", "user-submitted", "officially published",
                "synthetic test data", "mock integration")


class IngestRun(Base):
    __tablename__ = "ingest_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("source_datasets.id"))
    source_url: Mapped[str] = mapped_column(String(600), default="")
    file_name: Mapped[str] = mapped_column(String(300), default="")
    file_hash: Mapped[str] = mapped_column(String(64), default="")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="running")  # running/succeeded/failed
    counts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    dataset: Mapped[SourceDataset] = relationship()


class RawRelease(Base):
    """Original OCDS release preserved verbatim for provenance."""
    __tablename__ = "raw_releases"
    __table_args__ = (UniqueConstraint("ocid", "release_id", "content_hash", name="uq_raw_release"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("source_datasets.id"))
    run_id: Mapped[int] = mapped_column(ForeignKey("ingest_runs.id"))
    ocid: Mapped[str] = mapped_column(String(120), index=True)
    release_id: Mapped[str] = mapped_column(String(160))
    release_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source_url: Mapped[str] = mapped_column(String(600), default="")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    content_hash: Mapped[str] = mapped_column(String(64))
    body: Mapped[dict[str, Any]] = mapped_column(JSON)


class QualityIssue(Base):
    __tablename__ = "quality_issues"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("ingest_runs.id"), index=True)
    ocid: Mapped[str] = mapped_column(String(120), default="")
    code: Mapped[str] = mapped_column(String(60), index=True)
    severity: Mapped[str] = mapped_column(String(10), default="warning")
    detail: Mapped[str] = mapped_column(Text, default="")


class Entity(Base):
    __tablename__ = "entities"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(300))
    norm_name: Mapped[str] = mapped_column(String(300), index=True)
    identifier_scheme: Mapped[str] = mapped_column(String(60), default="")
    identifier_id: Mapped[str] = mapped_column(String(120), default="")
    county: Mapped[str] = mapped_column(String(80), default="")
    entity_type: Mapped[str] = mapped_column(String(80), default="")
    data_class: Mapped[str] = mapped_column(String(40), default="")
    __table_args__ = (UniqueConstraint("norm_name", "identifier_id", name="uq_entity"),)


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(300))
    norm_name: Mapped[str] = mapped_column(String(300), index=True)
    identifier_scheme: Mapped[str] = mapped_column(String(60), default="")
    identifier_id: Mapped[str] = mapped_column(String(120), default="")
    county: Mapped[str] = mapped_column(String(80), default="")
    data_class: Mapped[str] = mapped_column(String(40), default="")
    __table_args__ = (UniqueConstraint("norm_name", "identifier_id", name="uq_supplier"),)


class Tender(Base):
    __tablename__ = "tenders"
    id: Mapped[int] = mapped_column(primary_key=True)
    ocid: Mapped[str] = mapped_column(String(120), unique=True)
    title: Mapped[str] = mapped_column(String(500), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    entity_id: Mapped[int | None] = mapped_column(ForeignKey("entities.id"), nullable=True, index=True)
    county: Mapped[str] = mapped_column(String(80), default="", index=True)
    sector: Mapped[str] = mapped_column(String(80), default="", index=True)
    category: Mapped[str] = mapped_column(String(80), default="", index=True)  # goods/works/services
    method: Mapped[str] = mapped_column(String(80), default="", index=True)
    status: Mapped[str] = mapped_column(String(40), default="", index=True)
    published_date: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    closing_date: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    estimate_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="KES")
    number_of_tenderers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("source_datasets.id"))
    raw_release_id: Mapped[int | None] = mapped_column(ForeignKey("raw_releases.id"), nullable=True)
    data_class: Mapped[str] = mapped_column(String(40), default="")
    entity: Mapped[Entity | None] = relationship()
    dataset: Mapped[SourceDataset] = relationship()
    awards: Mapped[list[Award]] = relationship(back_populates="tender")


class Award(Base):
    __tablename__ = "awards"
    __table_args__ = (UniqueConstraint("tender_id", "award_ref", name="uq_award"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    award_ref: Mapped[str] = mapped_column(String(120))
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"), nullable=True, index=True)
    supplier_name_raw: Mapped[str] = mapped_column(String(300), default="")
    value_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="KES")
    awarded_date: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(40), default="")
    # explicit evidence / confidence for the tender<->award<->supplier link
    link_method: Mapped[str] = mapped_column(String(40), default="")   # ocid / identifier / exact-name / manual
    link_confidence: Mapped[str] = mapped_column(String(10), default="")  # high / medium / low
    link_evidence: Mapped[str] = mapped_column(Text, default="")
    link_locked: Mapped[bool] = mapped_column(Boolean, default=False)  # manual correction wins over re-ingest
    tender: Mapped[Tender] = relationship(back_populates="awards")
    supplier: Mapped[Supplier | None] = relationship()
    contracts: Mapped[list[Contract]] = relationship(back_populates="award")


class Contract(Base):
    __tablename__ = "contracts"
    __table_args__ = (UniqueConstraint("award_id", "contract_ref", name="uq_contract"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    award_id: Mapped[int] = mapped_column(ForeignKey("awards.id"), index=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    contract_ref: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(500), default="")
    value_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # original value as published
    currency: Mapped[str] = mapped_column(String(3), default="KES")
    signed_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    start_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    end_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="")
    completion_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    completion_documented: Mapped[bool] = mapped_column(Boolean, default=False)
    award: Mapped[Award] = relationship(back_populates="contracts")
    tender: Mapped[Tender] = relationship()
    amendments: Mapped[list[Amendment]] = relationship(back_populates="contract", order_by="Amendment.date")


class Amendment(Base):
    __tablename__ = "amendments"
    __table_args__ = (UniqueConstraint("contract_id", "amend_ref", name="uq_amendment"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"), index=True)
    amend_ref: Mapped[str] = mapped_column(String(160))
    date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    kind: Mapped[str] = mapped_column(String(20), default="other")  # variation / extension / other
    value_change_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    days_extension: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rationale: Mapped[str] = mapped_column(Text, default="")
    contract: Mapped[Contract] = relationship(back_populates="amendments")


class IndicatorResult(Base):
    __tablename__ = "indicator_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("indicator_runs.id"), index=True)
    indicator: Mapped[str] = mapped_column(String(4), index=True)
    subject_type: Mapped[str] = mapped_column(String(20), index=True)  # contract / supplier / entity
    subject_id: Mapped[int] = mapped_column(Integer, index=True)
    confidence: Mapped[str] = mapped_column(String(10))
    explanation: Mapped[str] = mapped_column(Text)
    supporting: Mapped[list[Any]] = mapped_column(JSON, default=list)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    computed_on: Mapped[str] = mapped_column(String(10))


class IndicatorRun(Base):
    __tablename__ = "indicator_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    reference_date: Mapped[str] = mapped_column(String(10))
    methodology_version: Mapped[str] = mapped_column(String(20))
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    config_hash: Mapped[str] = mapped_column(String(64))
    data_fingerprint: Mapped[str] = mapped_column(String(64))
    result_hash: Mapped[str] = mapped_column(String(64), default="")
    result_count: Mapped[int] = mapped_column(Integer, default=0)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)


class AnalyticsSnapshot(Base):
    __tablename__ = "analytics_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    version: Mapped[str] = mapped_column(String(20))
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON)
    output: Mapped[dict[str, Any]] = mapped_column(JSON)
    output_hash: Mapped[str] = mapped_column(String(64))


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(300))
    county: Mapped[str] = mapped_column(String(80), default="", index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("contracts.id"), nullable=True)
    official_status: Mapped[str] = mapped_column(String(60), default="Not published")
    source_ref: Mapped[str] = mapped_column(String(300), default="")
    data_class: Mapped[str] = mapped_column(String(40), default="officially published")
    contract: Mapped[Contract | None] = relationship()


class Inspection(Base):
    """OFFICIAL inspection finding (staff-entered with a document reference). Never mixed with observations."""
    __tablename__ = "inspections"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    inspected_on: Mapped[str] = mapped_column(String(10))
    finding: Mapped[str] = mapped_column(Text)
    document_ref: Mapped[str] = mapped_column(String(300))
    entered_by: Mapped[int] = mapped_column(ForeignKey("users.id"))


class Observation(Base):
    """CITIZEN / field-contributor observation; public only after moderation."""
    __tablename__ = "observations"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    observed_at: Mapped[datetime] = mapped_column(DateTime)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    reported_status: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text)
    document_ref: Mapped[str] = mapped_column(String(300), default="")
    photo_path: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)  # pending/approved/rejected
    moderator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    moderation_reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    project: Mapped[Project] = relationship()


class SavedSearch(Base):
    __tablename__ = "saved_searches"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    query: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_seen_count: Mapped[int] = mapped_column(Integer, default=0)


class Collection(Base):
    __tablename__ = "collections"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    items: Mapped[list[CollectionItem]] = relationship(cascade="all, delete-orphan")


class CollectionItem(Base):
    __tablename__ = "collection_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    collection_id: Mapped[int] = mapped_column(ForeignKey("collections.id"), index=True)
    item_type: Mapped[str] = mapped_column(String(20))  # tender/contract/supplier/entity/indicator
    item_id: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(Text, default="")
    added_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Correction(Base):
    __tablename__ = "corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    record_type: Mapped[str] = mapped_column(String(20))
    record_id: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(30))  # wrong-value / wrong-link / missing-info / other
    description: Mapped[str] = mapped_column(Text)
    proposed_field: Mapped[str] = mapped_column(String(40), default="")
    proposed_value: Mapped[str] = mapped_column(String(300), default="")
    contact_email: Mapped[str] = mapped_column(String(255), default="")
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)  # open/accepted/rejected
    decision_reason: Mapped[str] = mapped_column(Text, default="")
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class RecordHistory(Base):
    __tablename__ = "record_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    record_type: Mapped[str] = mapped_column(String(20), index=True)
    record_id: Mapped[int] = mapped_column(Integer, index=True)
    field: Mapped[str] = mapped_column(String(40))
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    correction_id: Mapped[int | None] = mapped_column(ForeignKey("corrections.id"), nullable=True)


class ExportLog(Base):
    __tablename__ = "export_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(30))
    fmt: Mapped[str] = mapped_column(String(10))
    query: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    actor_label: Mapped[str] = mapped_column(String(255), default="")
    action: Mapped[str] = mapped_column(String(60), index=True)
    target: Mapped[str] = mapped_column(String(120), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    ip: Mapped[str] = mapped_column(String(64), default="")


class OpportunityAlert(Base):
    __tablename__ = "opportunity_alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    sector: Mapped[str] = mapped_column(String(80), default="")
    county: Mapped[str] = mapped_column(String(80), default="")
    category: Mapped[str] = mapped_column(String(80), default="")
    keywords: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class WatchItem(Base):
    """A tender or procuring entity (buyer/agency) a user follows. Private to its owner."""
    __tablename__ = "watch_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    item_type: Mapped[str] = mapped_column(String(20))  # tender / entity
    item_id: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (UniqueConstraint("user_id", "item_type", "item_id", name="uq_watch_item"),)


Index("ix_tenders_value", Tender.estimate_minor)


class OfficialDocument(Base):
    """Manually imported citation from an official document (e.g. an Auditor-General report). Never auto-linked
    to suppliers; attached by a moderator to a record with page reference."""
    __tablename__ = "official_documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(400))
    url: Mapped[str] = mapped_column(String(600), default="")
    page_ref: Mapped[str] = mapped_column(String(60), default="")
    excerpt: Mapped[str] = mapped_column(Text, default="")
    record_type: Mapped[str] = mapped_column(String(20), default="")
    record_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Report(Base):
    """Source-linked report built from an evidence collection. Frozen snapshot; download only after editorial approval."""
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    collection_id: Mapped[int | None] = mapped_column(ForeignKey("collections.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="draft", index=True)  # draft/in_review/approved/rejected
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSON)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
