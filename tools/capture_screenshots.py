"""Capture real-app screenshots (synthetic demo data) into docs/screenshots. Run: uv run python tools/capture_screenshots.py"""
from __future__ import annotations

import os
import tempfile
import threading
import time
from pathlib import Path

os.environ["TL_REFERENCE_DATE"] = "2026-11-27"
os.environ["TL_SECRET_KEY"] = "screenshot-secret"

import pyotp  # noqa: E402
import uvicorn  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from tenderlens import models as m  # noqa: E402
from tenderlens.config import settings  # noqa: E402
from tenderlens.db import SessionLocal, rebind  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
EXE = Path.home() / "Library/Caches/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-mac-arm64/chrome-headless-shell"
SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
PW = "correct-horse-battery"
settings.reference_date = "2026-11-27"
settings.rate_limit_per_minute = 100000

tmp = Path(tempfile.mkdtemp())
rebind(f"sqlite:///{tmp / 's.db'}")
from tenderlens.bootstrap import init_db, load_demo  # noqa: E402
from tenderlens.security import encrypt, hash_password  # noqa: E402

init_db()
with SessionLocal() as db:
    load_demo(db)
    for r in ("admin", "analyst", "moderator"):
        db.add(m.User(email=f"{r}@example.test", name=f"Demo {r.title()}", role=r, password_hash=hash_password(PW), totp_secret=encrypt(SECRET), totp_enabled=True))
    db.commit()
    mod = db.query(m.User).filter_by(role="moderator").one()
    db.add(m.Correction(record_type="tender", record_id=7, kind="wrong-value", description="County on the notice is Kisii, not Kisumu.", proposed_field="county",
                        proposed_value="Kisii", contact_email="reader@example.test"))
    db.add(m.Observation(project_id=1, user_id=mod.id, observed_at=m.now(), reported_status="ongoing", text="Pipes stacked at the site, no crew present on the day.", status="pending"))
    db.commit()

from tenderlens.app import app  # noqa: E402

srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=4322, log_level="warning"))
threading.Thread(target=srv.run, daemon=True).start()
time.sleep(1.5)
BASE = "http://127.0.0.1:4322"

PUBLIC = [("home", "/"), ("tenders", "/tenders"), ("tender", "/tenders/7"), ("contract", "/contracts/7"), ("supplier", "/suppliers/2?tab=indicators"),
          ("entity", "/entities/4"), ("analytics", "/analytics"), ("map", "/map"), ("project", "/projects/1"), ("indicators", "/indicators"),
          ("indicator-i3", "/indicators/I3"), ("sources", "/sources"), ("opportunities", "/opportunities"), ("corrections", "/corrections"), ("signin", "/signin")]
WS = [("ws-overview", "/w"), ("ws-search", "/w/search?q=road"), ("ws-collections", "/w/collections"), ("ws-corrections", "/w/corrections"), ("ws-field", "/w/field"),
      ("ws-ingestion", "/w/ingestion"), ("ws-users", "/w/users"), ("ws-audit", "/w/audit"),
      ("verified-contract", "/contracts/7"), ("verified-supplier-indicators", "/suppliers/2?tab=indicators"), ("verified-indicator-i3", "/indicators/I3")]

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=str(EXE))

    def shoot(ctx, name, path, suffix):
        pg = ctx.new_page()
        pg.goto(BASE + path)
        pg.wait_for_load_state("networkidle")
        pg.screenshot(path=str(OUT / f"{name}-{suffix}.png"), full_page=False)
        pg.close()

    OUT.mkdir(parents=True, exist_ok=True)
    for scheme in ("light", "dark"):
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, color_scheme=scheme)
        for name, path in PUBLIC:
            if scheme == "dark" and name not in {"home", "contract", "analytics", "supplier"}:
                continue
            shoot(ctx, name, path, f"desktop-{scheme}")
        if scheme == "light":
            pg = ctx.new_page()
            pg.goto(BASE + "/signin")
            pg.fill("#email", "admin@example.test")
            pg.fill("#password", PW)
            pg.click("button:has-text('Continue')")
            pg.fill("#code", pyotp.TOTP(SECRET).now())
            pg.click("button:has-text('Verify')")
            pg.wait_for_url("**/w")
            pg.close()
            for name, path in WS:
                shoot(ctx, name, path, "desktop-light")
        ctx.close()
    mctx = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="light", device_scale_factor=2)
    for name, path in [("home", "/"), ("tenders", "/tenders"), ("contract", "/contracts/7"), ("analytics", "/analytics"), ("map", "/map"), ("supplier", "/suppliers/1")]:
        shoot(mctx, name, path, "mobile-light")
    b.close()
srv.should_exit = True
print(len(list(OUT.glob("*.png"))), "screenshots in", OUT)
