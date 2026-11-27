"""Registry of data sources and their honest access/licence status (mirrors docs/DATA-SOURCES.md)."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m

LICENCE_UNDECLARED = "undeclared - reuse rights to be confirmed with PPRA"

SOURCES: list[dict[str, Any]] = [
    dict(slug="ppra-ocds-registry", name="PPRA OCDS data via Open Contracting Data Registry (publication 147)",
         url="https://data.open-contracting.org/en/publication/147", data_class="officially published",
         licence_status=LICENCE_UNDECLARED, product_status="adapter (CLI fetch, off by default)",
         access_status="Documented bulk files (gzipped JSON Lines per year). Registry lists known quality issues. Not fetched during the build.",
         notes="Founder/legal must obtain written PPRA confirmation before any commercial use or redistribution."),
    dict(slug="synthetic-ocds", name="Synthetic OCDS-shaped demonstration fixture", url="", data_class="synthetic test data",
         licence_status="not applicable - fictional data authored for this project", product_status="live (fixture)",
         access_status="Local file data/fixtures/synthetic-ocds-releases.jsonl", notes="Every record is fictional."),
    dict(slug="ppip-tenders-go-ke", name="Public Procurement Information Portal (tenders.go.ke)", url="https://tenders.go.ke",
         data_class="officially published", licence_status="no terms or licence text found", product_status="not integrated",
         access_status="Public pages reachable, robots allow; JSON schema behind /ocds unverified. No undocumented endpoints probed.", notes=""),
    dict(slug="egp", name="e-GP (National Treasury) publications", url="", data_class="officially published",
         licence_status="unknown", product_status="not claimed live", access_status="Rollout/OCDS export claimed by sources; not verified.", notes=""),
    dict(slug="oag-reports", name="Office of the Auditor-General audit reports (PDF)", url="https://www.oagkenya.go.ke",
         data_class="officially published", licence_status="public documents; reuse terms not reviewed", product_status="manual import interface",
         access_status="Unstructured PDFs. Citations imported manually with page reference.", notes="Never auto-linked to suppliers."),
    dict(slug="cob-budget", name="Controller of Budget implementation reviews (PDF)", url="", data_class="officially published",
         licence_status="not reviewed", product_status="manual import interface", access_status="PDF only; not verified.", notes=""),
    dict(slug="makueni-county", name="Makueni County open contracting portal", url="https://opencontracting.makueni.go.ke",
         data_class="officially published", licence_status="not reviewed", product_status="not integrated",
         access_status="Reported to offer Excel/OCDS JSON; not verified live.", notes=""),
]


def seed_sources(db: Session) -> None:
    for s in SOURCES:
        row = db.scalar(select(m.SourceDataset).where(m.SourceDataset.slug == s["slug"]))
        if row is None:
            db.add(m.SourceDataset(**s))
    db.commit()
