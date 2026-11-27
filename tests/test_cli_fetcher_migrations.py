from __future__ import annotations

import gzip
import json
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from tenderlens.fetcher import FetchRefused, fetch

FIX = Path(__file__).resolve().parents[1] / "data" / "fixtures"
UA = "TestAgent/1.0"
URL = "https://data.example.org/files/all.jsonl.gz"


def transport(routes: dict[str, tuple[int, bytes, dict[str, str]]], calls: list[tuple[str, dict[str, str]]]):
    def handler(req: httpx.Request) -> httpx.Response:
        calls.append((req.url.path, dict(req.headers)))
        status, body, headers = routes.get(req.url.path, (404, b"", {}))
        return httpx.Response(status, content=body, headers=headers)
    return httpx.MockTransport(handler)


def client_for(routes, calls):
    return httpx.Client(transport=transport(routes, calls), headers={"User-Agent": UA})


def test_fetch_refuses_without_terms_ack(tmp_path):
    with pytest.raises(FetchRefused, match="licence is undeclared"):
        fetch(URL, tmp_path, terms_reviewed=False, user_agent=UA, sleep=lambda s: None)


def test_fetch_requires_https(tmp_path):
    with pytest.raises(FetchRefused, match="https"):
        fetch("http://data.example.org/x", tmp_path, terms_reviewed=True, user_agent=UA, sleep=lambda s: None)


def test_fetch_respects_robots_disallow(tmp_path):
    calls: list = []
    routes = {"/robots.txt": (200, b"User-agent: *\nDisallow: /files/\n", {}), "/files/all.jsonl.gz": (200, b"data", {})}
    with pytest.raises(FetchRefused, match="robots.txt disallows"):
        fetch(URL, tmp_path, terms_reviewed=True, user_agent=UA, client=client_for(routes, calls), sleep=lambda s: None)
    assert [c[0] for c in calls] == ["/robots.txt"]       # the file itself was never requested


def test_fetch_downloads_rate_limits_and_uses_conditional_get(tmp_path):
    calls: list = []
    sleeps: list[float] = []
    body = b"hello-data"
    routes = {"/robots.txt": (404, b"", {}), "/files/all.jsonl.gz": (200, body, {"etag": '"abc"', "last-modified": "Mon, 03 Nov 2026 00:00:00 GMT"})}
    p = fetch(URL, tmp_path, terms_reviewed=True, user_agent=UA, min_interval=7, client=client_for(routes, calls), sleep=sleeps.append)
    assert p.read_bytes() == body and sleeps == [7]
    meta = json.loads(next(tmp_path.glob("*.meta.json")).read_text())
    assert meta["etag"] == '"abc"' and meta["bytes"] == len(body) and len(meta["sha256"]) == 64
    assert calls[1][1]["user-agent"] == UA
    calls2: list = []
    routes2 = {"/robots.txt": (404, b"", {}), "/files/all.jsonl.gz": (304, b"", {})}
    p2 = fetch(URL, tmp_path, terms_reviewed=True, user_agent=UA, client=client_for(routes2, calls2), sleep=lambda s: None)
    assert p2 == p and p2.read_bytes() == body
    assert calls2[1][1]["if-none-match"] == '"abc"' and "if-modified-since" in calls2[1][1]


def test_fetch_handles_server_errors(tmp_path):
    for routes, msg in [({"/robots.txt": (503, b"", {})}, "robots.txt unavailable"), ({"/robots.txt": (404, b"", {}), "/files/all.jsonl.gz": (500, b"", {})}, "HTTP 500")]:
        with pytest.raises(FetchRefused, match=msg):
            fetch(URL, tmp_path, terms_reviewed=True, user_agent=UA, client=client_for(routes, []), sleep=lambda s: None)


def test_fetch_size_cap(tmp_path, monkeypatch):
    import tenderlens.fetcher as f
    monkeypatch.setattr(f, "MAX_BYTES", 5)
    routes = {"/robots.txt": (404, b"", {}), "/files/all.jsonl.gz": (200, b"0123456789", {})}
    with pytest.raises(FetchRefused, match="size cap"):
        fetch(URL, tmp_path, terms_reviewed=True, user_agent=UA, client=client_for(routes, []), sleep=lambda s: None)
    assert not list(tmp_path.glob("*.data"))


# ---------------------------------------------------------------- CLI
runner = CliRunner()


def cli(db_url, *args, **kw):
    from tenderlens.cli import app
    return runner.invoke(app, ["--db", db_url, *args], **kw)


def test_cli_seed_ingest_verify_and_quality(tmp_path):
    url = f"sqlite:///{tmp_path / 'c.db'}"
    r = cli(url, "seed-demo")
    assert r.exit_code == 0 and "succeeded" in r.output and "'tenders_created': 46" in r.output
    r = cli(url, "indicators", "--verify")
    assert r.exit_code == 0 and "matches" in r.output
    r = cli(url, "quality-report")
    assert r.exit_code == 0 and "OUTLIER_VALUE: 1" in r.output and "not national totals" in r.output
    gz = tmp_path / "again.jsonl.gz"
    gz.write_bytes(gzip.compress((FIX / "synthetic-ocds-releases.jsonl").read_bytes()))
    r = cli(url, "ingest", str(gz), "--dataset", "synthetic-ocds")
    assert r.exit_code == 0 and "'releases_new': 0" in r.output and "'releases_unchanged': 116" in r.output
    assert cli(url, "ingest", str(gz), "--dataset", "nope").exit_code != 0


def test_cli_fetch_registry_refuses_without_ack(tmp_path):
    r = cli(f"sqlite:///{tmp_path / 'x.db'}", "fetch-registry", "--url", URL)
    assert r.exit_code == 2 and "Refused" in r.output


def test_cli_create_user_and_import_documents(tmp_path):
    url = f"sqlite:///{tmp_path / 'u.db'}"
    assert cli(url, "create-user", "a@b.test", "Ann", "--role", "moderator", "--password", "a-long-enough-pass").exit_code == 0
    assert cli(url, "create-user", "c@d.test", "Cy", "--role", "root", "--password", "a-long-enough-pass").exit_code != 0
    assert cli(url, "create-user", "e@f.test", "Ed", "--password", "short").exit_code != 0
    csvp = tmp_path / "d.csv"
    csvp.write_text("source,title,url,page_ref,excerpt,record_type,record_id\nOAG,Report A,https://x.invalid/a.pdf,p.12,Quoted finding,tender,1\nOAG,Report B,,p.3,x,supplier,2\n")
    r = cli(url, "import-documents", str(csvp))
    assert r.exit_code == 0 and "Imported 1 citations" in r.output
    from tenderlens import models as m
    from tenderlens.db import SessionLocal
    with SessionLocal() as s:
        assert s.query(m.OfficialDocument).count() == 1 and s.query(m.User).count() == 1


def test_cli_backup_sqlite(tmp_path, monkeypatch):
    from tenderlens.config import settings
    url = f"sqlite:///{tmp_path / 'b.db'}"
    cli(url, "init-db")
    monkeypatch.setattr(settings, "database_url", url)
    r = cli(url, "backup", str(tmp_path / "copy.db"))
    assert r.exit_code == 0 and (tmp_path / "copy.db").exists()
    monkeypatch.setattr(settings, "database_url", "postgresql://x/y")
    assert cli(url, "backup", str(tmp_path / "c2.db")).exit_code != 0


# ---------------------------------------------------------------- migrations
def test_alembic_head_matches_models(tmp_path):
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.config import Config
    from alembic.migration import MigrationContext
    from sqlalchemy import create_engine

    from tenderlens.db import Base
    root = Path(__file__).resolve().parents[1]
    url = f"sqlite:///{tmp_path / 'mig.db'}"
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    eng = create_engine(url)
    with eng.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == [], diff
    command.downgrade(cfg, "base")


def test_production_like_config_requires_secret(monkeypatch):
    from tenderlens.config import assert_safe_config, settings
    monkeypatch.setattr(settings, "env", "production")
    monkeypatch.setattr(settings, "secret_key", "dev-only-change-me")
    with pytest.raises(RuntimeError):
        assert_safe_config()
