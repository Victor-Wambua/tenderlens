"""axe-core sweep over every reachable screen, for every role, at 375px and 1280px, light and dark (dev-only dependency)."""
from __future__ import annotations

import os

import pytest
from axe_playwright_python.sync_playwright import Axe

from tenderlens import models as m
from tests.e2e.test_journeys import sign_in

pytestmark = pytest.mark.e2e

PUBLIC = ["/", "/tenders", "/tenders/7", "/contracts", "/contracts/7", "/suppliers", "/suppliers/2", "/suppliers/2?tab=indicators", "/entities", "/entities/4",
          "/analytics", "/map", "/projects/1", "/indicators", "/indicators/I3", "/sources", "/opportunities", "/corrections", "/about", "/signin", "/signup",
          "/no-such-page"]
WS = {
    "user": ["/w", "/w/saved", "/w/watchlist", "/w/collections", "/w/alerts", "/w/field", "/account"],
    "analyst": ["/w", "/w/search?q=road", "/w/compare?a=1&b=2", "/w/saved", "/w/watchlist", "/w/collections", "/w/collections/1", "/w/reports", "/w/reports/1",
                "/w/exports", "/w/alerts", "/w/field", "/account", "/suppliers/2?tab=indicators", "/indicators/I3"],
    "contributor": ["/w", "/w/field", "/w/watchlist", "/account"],
    "moderator": ["/w", "/w/corrections", "/w/field", "/w/reports", "/projects/1"],
    "admin": ["/w", "/w/ingestion", "/w/users", "/w/audit", "/w/corrections", "/w/field", "/account"],
}
IMPACTS = {"serious", "critical"}
VIEWS = [(375, 812), (1280, 800)]


def seed(db) -> None:  # type: ignore[no-untyped-def]
    a = db.query(m.User).filter_by(role="analyst").one()
    c = m.Collection(user_id=a.id, name="Evidence")
    db.add(c)
    db.commit()
    db.add(m.CollectionItem(collection_id=c.id, item_type="tender", item_id=7, note="n"))
    db.add(m.Report(user_id=a.id, title="Report", collection_id=c.id, status="draft", snapshot={"title": "Report", "items": [], "generated_at": "2026-11-27"}))
    db.add(m.WatchItem(user_id=a.id, item_type="tender", item_id=7))
    db.add(m.SavedSearch(user_id=a.id, name="Roads", query={"q": "road"}, last_seen_count=0))
    db.add(m.OpportunityAlert(user_id=a.id, sector="Water"))
    db.add(m.Correction(record_type="tender", record_id=7, kind="wrong-value", description="County is wrong.", proposed_field="county", proposed_value="Kisii", contact_email="r@example.test"))
    db.commit()


def report(found: list[str]) -> None:
    out = os.environ.get("AXE_OUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write("\n".join(found) + ("\n" if found else ""))


def sweep(page, base, paths, label, found):  # type: ignore[no-untyped-def]
    axe = Axe()
    for scheme in ("light", "dark"):
        page.emulate_media(color_scheme=scheme)
        for w, h in VIEWS:
            page.set_viewport_size({"width": w, "height": h})
            for p in paths:
                page.goto(base + p)
                page.wait_for_load_state("networkidle")
                for v in axe.run(page).response["violations"]:
                    if v["impact"] in IMPACTS or os.environ.get("AXE_ALL"):
                        found.append(f"{label} {scheme} {w}px {p}: {v['impact']} {v['id']} x{len(v['nodes'])} {v['nodes'][0]['target']}")


def test_axe_public_pages_signed_out(new_page, live, db):
    found: list[str] = []
    sweep(new_page(), live, PUBLIC, "anon", found)
    report(found)
    assert not found, "\n".join(found)


@pytest.mark.parametrize("role", list(WS))
def test_axe_workspace_by_role(new_page, live, db, role):
    seed(db)
    page = new_page()
    sign_in(page, live, role, totp=role in {"analyst", "moderator", "admin"})
    found: list[str] = []
    sweep(page, live, WS[role], role, found)
    report(found)
    assert not found, "\n".join(found)
