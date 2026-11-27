"""Create schema, seed source registry, load the synthetic demonstration dataset."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import db as dbm
from . import models as m
from .config import settings
from .db import Base
from .indicators.engine import run_indicators
from .ocds.ingest import get_dataset, ingest_file
from .sources import seed_sources

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "data" / "fixtures"
DEMO_REF_DATE = date(2026, 11, 27)


def reference_date() -> date:
    return date.fromisoformat(settings.reference_date) if settings.reference_date else date.today()


def init_db() -> None:
    Base.metadata.create_all(dbm.engine)


def load_demo(db: Session) -> m.IngestRun:
    from .projects import seed_projects
    seed_sources(db)
    ds = db.scalar(select(m.SourceDataset).where(m.SourceDataset.slug == "synthetic-ocds"))
    if ds is None:
        raise RuntimeError("synthetic dataset missing from source registry")
    run = ingest_file(db, FIXTURE_DIR / "synthetic-ocds-releases.jsonl", ds, source_url="file://data/fixtures/synthetic-ocds-releases.jsonl")
    run_indicators(db, reference_date() if settings.reference_date else DEMO_REF_DATE)
    seed_projects(db)
    return run


__all__ = ["init_db", "load_demo", "get_dataset"]
