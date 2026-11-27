from __future__ import annotations

import os
import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pyotp
import pytest
from sqlalchemy.orm import Session

os.environ.setdefault("TL_REFERENCE_DATE", "2026-11-27")
os.environ["TL_SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["TL_RATE_LIMIT_PER_MIN"] = "100000"

from fastapi.testclient import TestClient  # noqa: E402

from tenderlens import models as m  # noqa: E402
from tenderlens.config import settings  # noqa: E402
from tenderlens.db import Base, SessionLocal, make_engine, rebind  # noqa: E402
from tenderlens.security import encrypt, hash_password, limiter  # noqa: E402

settings.reference_date = "2026-11-27"
settings.rate_limit_per_minute = 100000

FIXTURES = Path(__file__).resolve().parents[1] / "data" / "fixtures"
PASSWORD = "correct-horse-battery"
TOTP_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
ROLES = ["user", "analyst", "contributor", "moderator", "admin"]


@pytest.fixture(scope="session")
def template_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("tpl")
    path = d / "template.db"
    url = f"sqlite:///{path}"
    rebind(url)
    Base.metadata.create_all(make_engine(url))
    from tenderlens.bootstrap import load_demo
    with SessionLocal() as db:
        load_demo(db)
        for r in ROLES:
            u = m.User(email=f"{r}@example.test", name=f"Test {r}", role=r, password_hash=hash_password(PASSWORD))
            if r in {"analyst", "moderator", "admin"}:
                u.totp_secret, u.totp_enabled = encrypt(TOTP_SECRET), True
            db.add(u)
        db.commit()
    return path


@pytest.fixture()
def app_db(template_db: Path, tmp_path: Path) -> Iterator[str]:
    p = tmp_path / "t.db"
    shutil.copy(template_db, p)
    url = f"sqlite:///{p}"
    rebind(url)
    limiter.reset()
    settings.upload_dir = tmp_path / "uploads"
    settings.commercial_exports = False
    yield url


class FreshSession(Session):
    """Test session that never serves stale identity-map rows after the app (another session) committed."""

    def get(self, *a: Any, **k: Any) -> Any:
        self.expire_all()
        return super().get(*a, **k)

    def query(self, *a: Any, **k: Any) -> Any:
        self.expire_all()
        return super().query(*a, **k)


@pytest.fixture()
def db(app_db: str) -> Iterator[Any]:
    from tenderlens import db as dbm
    with FreshSession(bind=dbm.engine, expire_on_commit=False) as s:
        yield s


@pytest.fixture()
def client(app_db: str) -> TestClient:
    from tenderlens.app import app
    return TestClient(app)


def csrf_of(client: TestClient, path: str = "/signin") -> str:
    html = client.get(path).text
    mt = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert mt, f"no csrf token on {path}"
    return mt.group(1)


def login(client: TestClient, role: str, totp: bool | None = None) -> TestClient:
    tok = csrf_of(client, "/signin")
    r = client.post("/signin", data={"email": f"{role}@example.test", "password": PASSWORD, "csrf_token": tok}, follow_redirects=False)
    assert r.status_code == 303, r.text
    if r.headers["location"] == "/signin/verify":
        tok = csrf_of(client, "/signin/verify")
        r = client.post("/signin/verify", data={"code": pyotp.TOTP(TOTP_SECRET).now(), "csrf_token": tok}, follow_redirects=False)
        assert r.status_code == 303, r.text
    return client


def post(client: TestClient, path: str, data: dict[str, Any] | None = None, page: str | None = None, **kw: Any) -> Any:
    tok = csrf_of(client, page or "/signin")
    d = dict(data or {})
    d["csrf_token"] = tok
    return client.post(path, data=d, follow_redirects=False, **kw)


@pytest.fixture()
def as_role(app_db: str) -> Any:
    from tenderlens.app import app

    def make(role: str | None) -> TestClient:
        c = TestClient(app)
        if role:
            login(c, role)
        return c
    return make
