"""Print styles, page weight / request count / layout shift on the heaviest pages, and phone layout bounds (incl. the Leaflet map)."""
from __future__ import annotations

import pytest

from tenderlens import models as m
from tests.e2e.test_journeys import sign_in

pytestmark = pytest.mark.e2e

CLS_JS = """() => new Promise(res => { let v = 0;
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) v += e.value; }).observe({type: 'layout-shift', buffered: true});
  setTimeout(() => res(v), 600); })"""


def measure(page, base, path):
    sizes: list[int] = []
    page.on("response", lambda r: sizes.append(int(r.headers.get("content-length", "0") or 0)) if r.url.startswith(base) else None)
    page.goto(base + path)
    page.wait_for_load_state("networkidle")
    cls = page.evaluate(CLS_JS)
    entries = page.evaluate("performance.getEntriesByType('resource').map(e => e.transferSize || e.encodedBodySize || 0)")
    nav = page.evaluate("performance.getEntriesByType('navigation')[0].transferSize || performance.getEntriesByType('navigation')[0].encodedBodySize")
    return {"requests": len(entries) + 1, "bytes": nav + sum(entries), "cls": cls}


# page weight budgets (bytes, uncompressed local server) and layout-shift budget
HEAVIEST = [("/map", 330_000), ("/analytics", 190_000), ("/tenders", 190_000), ("/contracts/7", 190_000)]


@pytest.mark.parametrize("path,budget", HEAVIEST)
def test_heaviest_pages_weight_requests_and_layout_shift(new_page, live, path, budget, capsys):
    page = new_page(375, 812)
    r = measure(page, live, path)
    with capsys.disabled():
        print(f"PERF {path}: {r['requests']} requests, {r['bytes'] / 1024:.0f} KB, CLS {r['cls']:.4f}")
    assert r["bytes"] < budget and r["requests"] <= 10 and r["cls"] < 0.1, r


PRINT_PAGES = ["/tenders/7", "/contracts/7", "/suppliers/2?tab=indicators", "/entities/4", "/analytics", "/projects/1", "/indicators/I3", "/sources", "/about"]


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_print_media_is_white_chromeless_and_keeps_notices(new_page, live, scheme):
    page = new_page()
    page.emulate_media(media="print", color_scheme=scheme)
    for path in PRINT_PAGES:
        page.goto(live + path)
        info = page.evaluate("""() => ({bg: getComputedStyle(document.body).backgroundColor, ink: getComputedStyle(document.body).color,
          head: getComputedStyle(document.querySelector('.masthead')).display, foot: getComputedStyle(document.querySelector('.footer')).display,
          bottom: getComputedStyle(document.querySelector('.bottomnav')).display,
          note: document.querySelector('.print-note') && getComputedStyle(document.querySelector('.print-note')).display,
          over: document.documentElement.scrollWidth > innerWidth + 1,
          cards: [...document.querySelectorAll('.card')].every(c => getComputedStyle(c).backgroundColor === 'rgb(255, 255, 255)')})""")
        assert info["bg"] == "rgb(255, 255, 255)" and info["ink"] == "rgb(0, 0, 0)", (scheme, path, info)
        assert info["head"] == info["foot"] == info["bottom"] == "none" and info["note"] == "block" and info["cards"] and not info["over"], (scheme, path, info)
        assert "not allegations" in page.inner_text(".print-note")


def test_report_prints_cleanly_with_disclaimers(new_page, live, db):
    a = db.query(m.User).filter_by(role="analyst").one()
    db.add(m.Report(user_id=a.id, title="Print me", status="approved", decision_reason="ok",
                    snapshot={"generated_on": "2026-11-27", "methodology_version": "1", "indicator_run_reference_date": "2026-11-27", "disclaimer": "Indicators are not allegations.",
                              "coverage_statement": {"text": "Coverage"}, "items": []}))
    db.commit()
    page = new_page()
    sign_in(page, live, "analyst")
    page.emulate_media(media="print", color_scheme="dark")
    page.goto(live + "/w/reports/1")
    vis = page.evaluate("""() => ({side: getComputedStyle(document.querySelector('.side')).display, btn: [...document.querySelectorAll('.no-print')].every(e => getComputedStyle(e).display === 'none'),
       h1: [...document.querySelectorAll('h1')].filter(h => h.offsetParent !== null).length, bg: getComputedStyle(document.body).backgroundColor})""")
    assert vis == {"side": "none", "btn": True, "h1": 1, "bg": "rgb(255, 255, 255)"}, vis
    assert "not allegations" in page.inner_text("main")


LAYOUT_PAGES = ["/", "/tenders", "/map", "/analytics", "/suppliers", "/sources", "/opportunities", "/signin"]


@pytest.mark.parametrize("path", LAYOUT_PAGES)
def test_phone_layout_has_no_horizontal_overflow_and_map_stays_in_viewport(new_page, live, path):
    page = new_page(375, 812)
    page.goto(live + path)
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
    if path == "/map":
        box = page.evaluate("(() => { const r = document.getElementById('leaflet-map').getBoundingClientRect(); return [r.left, r.right, innerWidth]; })()")
        assert box[0] >= 0 and box[1] <= box[2], box
        beyond = page.evaluate("""() => { const m = document.getElementById('leaflet-map').getBoundingClientRect();
           return [...document.querySelectorAll('#leaflet-map .leaflet-control, #leaflet-map .leaflet-marker-pane *, #leaflet-map path')].filter(e => { const r = e.getBoundingClientRect();
             return r.width > 0 && (r.right > innerWidth + 1 || r.left < -1); }).length; }""")
        assert beyond == 0


def test_phone_menu_reaches_every_section_and_closes_with_escape(new_page, live):
    page = new_page(375, 812)
    page.goto(live + "/")
    page.focus("#more-nav summary")
    page.keyboard.press("Enter")
    links = page.locator("#more-nav nav a").all_inner_texts()
    assert {"Suppliers", "Contracts", "Entities", "Indicators", "Sources and coverage"} <= set(links)
    assert min(page.evaluate("[...document.querySelectorAll('#more-nav nav a')].map(a => a.getBoundingClientRect().height)")) >= 44
    page.keyboard.press("Escape")
    assert not page.evaluate("document.getElementById('more-nav').open") and page.evaluate("document.activeElement.tagName") == "SUMMARY"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
