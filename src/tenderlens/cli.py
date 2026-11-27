"""Command line: schema, demo data, ingestion, guarded registry fetch, indicators, users, document import."""
from __future__ import annotations

import csv
import shutil
from datetime import date
from pathlib import Path

import typer
from sqlalchemy import select

from . import analytics
from . import models as m
from .bootstrap import init_db, load_demo, reference_date
from .config import settings
from .db import SessionLocal, rebind
from .fetcher import FetchRefused, fetch
from .indicators.engine import run_indicators, verify_run
from .ocds.ingest import ingest_file
from .security import hash_password, password_problems
from .sources import seed_sources

app = typer.Typer(help="TenderLens administration", no_args_is_help=True)


@app.callback()
def main(db: str = typer.Option("", "--db", help="Database URL override")) -> None:
    if db:
        rebind(db)


@app.command("init-db")
def init_db_cmd() -> None:
    """Create tables and seed the source registry (use Alembic migrations in staging/production)."""
    init_db()
    with SessionLocal() as s:
        seed_sources(s)
    typer.echo("Schema created and sources seeded.")


@app.command("seed-demo")
def seed_demo() -> None:
    """Load the SYNTHETIC demonstration dataset and compute indicators."""
    init_db()
    with SessionLocal() as s:
        run = load_demo(s)
    typer.echo(f"Demo load {run.status}: {run.counts}")


@app.command()
def ingest(path: Path, dataset: str = typer.Option(..., help="Source dataset slug"), source_url: str = "") -> None:
    """Ingest an OCDS release package / JSON Lines file (idempotent)."""
    init_db()
    with SessionLocal() as s:
        seed_sources(s)
        ds = s.scalar(select(m.SourceDataset).where(m.SourceDataset.slug == dataset))
        if ds is None:
            raise typer.BadParameter(f"Unknown dataset slug {dataset!r}")
        run = ingest_file(s, path, ds, source_url=source_url)
        typer.echo(f"Run #{run.id} {run.status}: {run.counts} {run.error}")
        if run.status == "succeeded":
            r = run_indicators(s, reference_date())
            typer.echo(f"Indicators run #{r.id}: {r.result_count} results")


@app.command("fetch-registry")
def fetch_registry(url: str = typer.Option(..., help="Direct https URL of a file listed on the registry page"),
                   i_have_reviewed_terms: bool = typer.Option(False, "--i-have-reviewed-terms"),
                   min_interval: float = typer.Option(5.0, help="Seconds between requests"),
                   dest: Path = typer.Option(None)) -> None:
    """Fetch a public registry file (robots-aware, rate-limited, cached). Does NOT ingest; run `ingest` afterwards."""
    try:
        p = fetch(url, dest or settings.cache_dir, terms_reviewed=i_have_reviewed_terms, user_agent=settings.user_agent, min_interval=min_interval)
    except FetchRefused as e:
        typer.echo(f"Refused: {e}", err=True)
        raise typer.Exit(2) from e
    typer.echo(f"Saved to {p}. Next: tenderlens ingest {p} --dataset ppra-ocds-registry --source-url {url}")


@app.command()
def indicators(verify: bool = False) -> None:
    """Recompute indicators; --verify recomputes the current run from its stored config and checks the hash."""
    with SessionLocal() as s:
        if verify:
            run = s.scalar(select(m.IndicatorRun).where(m.IndicatorRun.is_current.is_(True)))
            if not run:
                raise typer.Exit(1)
            ok, msg = verify_run(s, run)
            typer.echo(msg)
            raise typer.Exit(0 if ok else 1)
        r = run_indicators(s, reference_date())
        typer.echo(f"Run #{r.id}: {r.result_count} results, result hash {r.result_hash[:16]}")


@app.command("quality-report")
def quality_report() -> None:
    """Print the data-quality and coverage report."""
    with SessionLocal() as s:
        cov = analytics.compute(s, None)["coverage"]
        typer.echo(cov["statement"])
        for code, n in cov["quality_issue_counts"].items():
            typer.echo(f"  {code}: {n}")


@app.command("create-user")
def create_user(email: str, name: str, role: str = "user", password: str = typer.Option(..., prompt=True, hide_input=True)) -> None:
    """Create a user (privileged roles must enrol in TOTP at first sign-in)."""
    if role not in m.ROLES:
        raise typer.BadParameter("unknown role")
    if (p := password_problems(password)):
        raise typer.BadParameter(p)
    init_db()
    with SessionLocal() as s:
        s.add(m.User(email=email.strip().lower(), name=name, role=role, password_hash=hash_password(password)))
        s.commit()
    typer.echo("User created.")


@app.command("import-documents")
def import_documents(csv_path: Path) -> None:
    """Manual-import interface for official-document citations (e.g. Auditor-General reports).
    Columns: source,title,url,page_ref,excerpt,record_type,record_id. Never auto-linked to suppliers."""
    n = 0
    with SessionLocal() as s, csv_path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("record_type") == "supplier":
                typer.echo("Skipping supplier-linked row: documents are not auto-linked to suppliers", err=True)
                continue
            s.add(m.OfficialDocument(source=row["source"], title=row["title"], url=row.get("url", ""), page_ref=row.get("page_ref", ""),
                                     excerpt=row.get("excerpt", ""), record_type=row.get("record_type", ""),
                                     record_id=int(row["record_id"]) if row.get("record_id") else None))
            n += 1
        s.commit()
    typer.echo(f"Imported {n} citations.")


@app.command()
def backup(dest: Path) -> None:
    """Copy the SQLite database file (see docs/DEPLOYMENT.md for Postgres)."""
    url = settings.database_url
    if not url.startswith("sqlite:///"):
        raise typer.BadParameter("backup command supports SQLite only; use pg_dump for Postgres")
    shutil.copy2(url.removeprefix("sqlite:///"), dest)
    typer.echo(f"Copied to {dest}")


_ = date
