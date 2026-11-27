"""Browser journeys against the real app and a real (copied) database. Chromium via Playwright."""
from __future__ import annotations

import io

import pyotp
import pytest
from PIL import Image

from tenderlens import models as m
from tests.conftest import PASSWORD, TOTP_SECRET

pytestmark = pytest.mark.e2e


def sign_in(page, base, role, totp=True):
    page.goto(base + "/signin")
    page.fill("#email", f"{role}@example.test")
    page.fill("#password", PASSWORD)
    page.click("button:has-text('Continue')")
    if totp:
        page.wait_for_url("**/signin/verify")
        page.fill("#code", pyotp.TOTP(TOTP_SECRET).now())
        page.click("button:has-text('Verify')")
    page.wait_for_url("**/w**")


def test_journey_search_tender_supplier_indicators_export(new_page, live, db):
    page = new_page()
    sign_in(page, live, "analyst")
    page.goto(live + "/w/search")
    page.fill("#q", "lakeside")
    page.click("button:has-text('Apply')")
    assert page.locator("text=1 tender found").is_visible()
    page.click("a:has-text('Lakeside water supply extension')")
    assert page.locator("h1").inner_text() == "Lakeside water supply extension"
    page.click("a:has-text('View contract history')")
    assert page.locator("h3:has-text('Large contract variation')").is_visible()
    why = page.locator("#I3-contract-7 summary")
    why.click()
    assert page.locator("#I3-contract-7").get_by_text("Recorded variations increase the contract value").is_visible()
    assert page.locator("#I3-contract-7").get_by_text("not an allegation").first.is_visible()
    page.click("a:has-text('Maji Bora Engineering Ltd')")
    page.click(".tabs a:has-text('Indicators')")
    assert "not evidence of misconduct" in page.inner_text("main")
    page.goto(live + "/w/collections")
    page.fill("#n", "Lakeside evidence")
    page.click("button:has-text('Create')")
    page.goto(live + "/contracts/7")
    page.fill("#note", "Two variations")
    page.click("button:has-text('Add to collection')")
    assert "Added to" in page.inner_text("body")
    page.goto(live + "/w/search?q=lakeside")
    with page.expect_download() as dl:
        page.click("a:has-text('Export CSV')")
    body = open(dl.value.path(), encoding="utf-8").read()
    assert "Lakeside water supply extension" in body and "licence_status" in body and "undeclared" in body.splitlines()[1]
    assert not page.errors, page.errors


def photo_file(tmp_path):
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (30, 120, 90)).save(buf, "JPEG")
    p = tmp_path / "site.jpg"
    p.write_bytes(buf.getvalue())
    return str(p)


def test_journey_citizen_observation_and_moderation(new_page, live, db, tmp_path):
    con = new_page()
    sign_in(con, live, "contributor", totp=False)
    con.goto(live + "/w/field")
    con.select_option("#p", label="Lakeside water supply extension (Kisumu)")
    con.fill("#oa", "2026-11-20T10:30")
    con.select_option("#rs", "stalled")
    con.fill("#tx", "No workers on site and the trench is open.")
    con.set_input_files("#ph", photo_file(tmp_path))
    con.check("input[name=consent]")
    con.click("button:has-text('Submit for review')")
    assert "Submitted for review" in con.inner_text("body")
    anon = new_page()
    anon.goto(live + "/projects/1")
    assert "No workers on site" not in anon.inner_text("main")
    mod = new_page()
    sign_in(mod, live, "moderator")
    mod.goto(live + "/w/field")
    assert "No workers on site" in mod.inner_text("main")
    mod.fill("input[name=reason]", "Matches site visit")
    mod.click("button:has-text('Decide')")
    assert "Observation approved" in mod.inner_text("body")
    anon.goto(live + "/projects/1")
    text = anon.inner_text("main")
    assert "No workers on site" in text and "Citizen observation - not an official finding" in text
    anon.wait_for_load_state("networkidle")
    assert anon.evaluate("document.querySelector('img.photo').naturalWidth") == 64
    off = anon.locator(".evid.official")
    assert off.count() == 2 and "No workers on site" not in off.nth(0).inner_text() + off.nth(1).inner_text()
    assert db.query(m.Observation).one().status == "approved"
    assert not anon.errors, anon.errors


def test_journey_corrections(new_page, live, db):
    anon = new_page()
    anon.goto(live + "/tenders/7")
    anon.click("a:has-text('Report an error in this record')")
    anon.select_option("#kind", "wrong-value")
    anon.fill("#desc", "The county on the notice is Kisii, not Kisumu.")
    anon.select_option("#pf", "tender: county")
    anon.fill("#pv", "Kisii")
    anon.fill("#em", "reader@example.test")
    anon.click("button:has-text('Submit correction')")
    assert "Correction #1 was received" in anon.inner_text("body")
    anon.goto(live + "/tenders/7")
    assert "Correction under review" in anon.inner_text("main")
    mod = new_page()
    sign_in(mod, live, "moderator")
    mod.goto(live + "/w/corrections")
    assert "The county on the notice is Kisii" in mod.inner_text("main")
    mod.click("button:has-text('Decide')")      # reason is required: browser validation blocks submit
    assert mod.locator("input[name=reason]:invalid").count() == 1
    mod.fill("input[name=reason]", "Confirmed against the published notice")
    mod.click("button:has-text('Decide')")
    assert "Correction #1 accepted" in mod.inner_text("body")
    anon.goto(live + "/tenders/7")
    body = anon.inner_text("main")
    assert "Kisii" in body and "Correction under review" not in body
    assert "Confirmed against the published notice" in mod.inner_text("main")
    assert not anon.errors and not mod.errors


def test_keyboard_skip_link_theme_toggle_and_no_console_errors(new_page, live):
    page = new_page()
    page.goto(live + "/")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className") == "skip"
    page.keyboard.press("Enter")
    page.click("#theme-btn")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") in {"dark", "light"}
    for path in ("/tenders", "/contracts/7", "/analytics", "/map", "/indicators", "/sources", "/suppliers/1"):
        page.goto(live + path)
        page.wait_for_load_state("networkidle")
    assert not page.errors, page.errors


@pytest.mark.parametrize("path", ["/", "/tenders", "/contracts/7", "/suppliers/1", "/analytics", "/map", "/indicators", "/sources", "/opportunities"])
def test_mobile_layout_has_no_horizontal_scroll(new_page, live, path):
    page = new_page(390, 844)
    page.goto(live + path)
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), path
    assert page.locator(".bottomnav").is_visible()
    assert not page.errors, page.errors
