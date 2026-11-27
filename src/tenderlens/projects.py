"""Seed publicly documented projects (SYNTHETIC) linked to synthetic contracts."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m

SEED = [
    ("Lakeside water supply extension", "Kisumu", -0.0917, 34.7680, "ocds-syn001-0007", "Under implementation"),
    ("Rural road grading lot 3", "Nyeri", -0.4167, 36.9500, "ocds-syn001-0003", "Complete"),
    ("Ward footbridge construction", "Kilifi", -3.6300, 39.8500, "ocds-syn001-0012", "Complete"),
    ("Borehole rehabilitation Ziwa North", "Kisumu", -0.1000, 34.7500, "ocds-syn001-0008", "Complete"),
    ("Regional solar mini-grid framework", "Garissa", -0.4532, 39.6460, "ocds-syn001-0030", "Under implementation"),
]


def seed_projects(db: Session) -> None:
    if db.scalar(select(m.Project.id).limit(1)):
        return
    for name, county, lat, lon, ocid, status in SEED:
        ct = db.scalar(select(m.Contract).join(m.Tender, m.Tender.id == m.Contract.tender_id).where(m.Tender.ocid == ocid))
        db.add(m.Project(name=name, county=county, lat=lat, lon=lon, contract_id=ct.id if ct else None, official_status=status,
                         source_ref=f"synthetic fixture {ocid}", data_class="synthetic test data"))
    db.commit()
