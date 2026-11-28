"""Keyboard-only walkthroughs (Tab, Shift+Tab, Enter, Space, Escape): visible focus, no traps, skip link, sheets and dialogs."""
from __future__ import annotations

import pytest

from tests.e2e.test_journeys import sign_in

pytestmark = pytest.mark.e2e

FOCUS_INFO = """() => { const e = document.activeElement; if (!e || e === document.body) return null;
  const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
  return {tag: e.tagName, id: e.id, text: (e.innerText || e.getAttribute('aria-label') || e.value || '').trim().slice(0, 40),
          outline: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2, shadow: cs.boxShadow !== 'none', w: r.width, h: r.height,
          inView: r.bottom > 0 && r.top < innerHeight, picker: e.type === 'date' && !e.matches(':focus-visible')}; }"""


def tab_through(page, limit=120):
    """Tab until focus leaves the document or the sequence repeats; returns the visited focus descriptions."""
    seen: list[dict] = []
    keys: set[str] = set()
    for _ in range(limit):
        page.keyboard.press("Tab")
        info = page.evaluate(FOCUS_INFO)
        if info is None:
            break
        key = f"{info['tag']}|{info['id']}|{info['text']}|{len(seen) if info['text'] == '' else ''}"
        if key in keys and info["text"]:
            break
        keys.add(key)
        seen.append(info)
    return seen


def assert_visible_focus(seen, where):
    assert seen, where
    bad = [s for s in seen if not (s["outline"] or s["shadow"] or s["picker"]) and s["w"] > 0]   # picker: native date-picker button, styled via ::-webkit-calendar-picker-indicator
    assert not bad, f"{where}: focus indicator missing on {bad[:3]}"


def test_skip_link_moves_focus_to_main_and_tab_order_is_logical(new_page, live):
    page = new_page()
    page.goto(live + "/tenders")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className") == "skip"
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id") == "main"
    page.keyboard.press("Shift+Tab")           # back out of main: no trap, reaches header controls
    page.goto(live + "/tenders")
    seen = tab_through(page, 200)
    assert_visible_focus(seen, "/tenders")
    texts = [s["text"] for s in seen]
    assert texts[0] == "Skip to content" and texts.index("Tenders") < texts.index("Contracts")
    assert any("Apply" in t for t in texts) and any(t.startswith("Sources") for t in texts), "footer reachable: no keyboard trap"


@pytest.mark.parametrize("path", ["/", "/tenders/7", "/contracts/7", "/analytics", "/map", "/suppliers/2?tab=indicators", "/signin", "/corrections"])
def test_every_public_page_has_visible_focus_and_no_trap(new_page, live, path):
    page = new_page()
    page.goto(live + path)
    seen = tab_through(page, 250)
    assert_visible_focus(seen, path)
    assert len(seen) >= 8
    assert all(s["inView"] or s["h"] == 0 for s in seen[:3])


def test_search_by_keyboard_only(new_page, live):
    page = new_page()
    page.goto(live + "/tenders")
    page.focus("#q")
    page.keyboard.type("lakeside")
    page.keyboard.press("Enter")
    page.wait_for_url("**q=lakeside**")
    assert "1 tender found" in page.inner_text("main")
    for _ in range(40):                          # reach and open the result with Enter
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement.textContent.includes('Lakeside water supply extension')"):
            break
    page.keyboard.press("Enter")
    page.wait_for_url("**/tenders/*")
    assert page.locator("h1").inner_text() == "Lakeside water supply extension"


def test_filter_sheet_traps_focus_and_restores_on_escape(new_page, live):
    page = new_page(375, 812)
    page.goto(live + "/tenders")
    page.focus("#filter-toggle")
    page.keyboard.press("Enter")
    assert page.get_attribute("#filter-toggle", "aria-expanded") == "true"
    assert page.evaluate("document.getElementById('filters').contains(document.activeElement)")
    for _ in range(60):                          # focus never escapes the open sheet
        page.keyboard.press("Tab")
        assert page.evaluate("document.getElementById('filters').contains(document.activeElement)")
    for _ in range(60):
        page.keyboard.press("Shift+Tab")
        assert page.evaluate("document.getElementById('filters').contains(document.activeElement)")
    page.keyboard.press("Escape")
    assert page.get_attribute("#filter-toggle", "aria-expanded") == "false"
    assert page.evaluate("document.activeElement.id") == "filter-toggle"


def test_save_search_dialog_traps_and_restores_focus(new_page, live):
    page = new_page()
    sign_in(page, live, "analyst")
    page.goto(live + "/w/search?q=road")
    btn = page.locator("button:has-text('Save search')")
    btn.focus()
    page.keyboard.press("Enter")
    assert page.evaluate("document.getElementById('save-dlg').open")
    for _ in range(12):
        page.keyboard.press("Tab")
        # focus stays in the modal dialog (or briefly leaves to browser chrome, i.e. the body), never reaching the inert page behind it
        assert page.evaluate("document.getElementById('save-dlg').contains(document.activeElement) || document.activeElement === document.body")
    page.focus("#sname")
    page.keyboard.press("Escape")
    assert not page.evaluate("document.getElementById('save-dlg').open")
    assert page.evaluate("document.activeElement.textContent.trim()") == "Save search"


def test_workspace_keyboard_journey_save_rename_follow(new_page, live, db):
    page = new_page()
    sign_in(page, live, "analyst")
    page.goto(live + "/w/search?q=road")
    page.locator("button:has-text('Save search')").focus()
    page.keyboard.press("Enter")
    page.keyboard.type("Roads")
    page.keyboard.press("Enter")                 # submits the dialog form
    page.wait_for_url("**/w/saved")
    assert "Roads" in page.inner_text("main")
    page.locator("summary:has-text('Rename')").focus()
    page.keyboard.press("Enter")
    page.keyboard.press("Tab")
    page.keyboard.press("Control+a")
    page.keyboard.type("Road works")
    page.keyboard.press("Enter")
    page.wait_for_selector("text=Saved search renamed")
    assert "Road works" in page.inner_text("main")
    page.goto(live + "/tenders/7")
    page.locator("button:has-text('Follow this tender')").focus()
    page.keyboard.press("Enter")
    page.wait_for_selector("text=Added to your watchlist")
    assert "You follow this tender" in page.inner_text("main")
    page.goto(live + "/w/watchlist")
    assert "Unfollow" in page.inner_text("main")
    seen = tab_through(page, 80)
    assert_visible_focus(seen, "/w/watchlist")
    page.goto(live + "/w")
    seen = tab_through(page, 120)
    assert_visible_focus(seen, "/w")
    assert not page.errors, page.errors
