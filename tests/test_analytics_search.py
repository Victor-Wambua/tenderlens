from __future__ import annotations

from datetime import date

import pytest

from tenderlens import analytics, models as m, search
from tenderlens.db import SessionLocal

REF = date(2026, 11, 27)


def test_every_analytics_output_carries_coverage(db):
    for fy in (None, "2025/26", "2026/27", "2019/20"):
        out = analytics.compute(db, fy)
        cov = out["coverage"]
        assert cov["statement"] and "not national totals" in cov["statement"]
        assert cov["datasets"] and "tenders_in_scope" in cov and "field_completeness_pct" in cov
        assert "national_total" not in out and "total" not in out


def test_kpis_match_hand_calculation(db):
    out = analytics.compute(db, None)
    # contract originals from the fixture + 2 variations (13.94M + 17.0M = 30.94M KES) on contract 7 => current = original + 30.94M
    assert out["kpis"]["recorded_contract_current_value_minor"] - out["kpis"]["recorded_contract_original_value_minor"] == 3_094_000_000
    assert out["kpis"]["contracts_with_variation"] == 1
    assert out["coverage"]["tenders_in_scope"] == 46 and out["coverage"]["awards_in_scope"] == 34
    assert out["coverage"]["complete_tenders"] == 35 and out["coverage"]["complete_with_award_pct"] == pytest.approx(97.1)
    assert sum(r["tenders"] for r in out["by_county"]) + out["tenders_without_county"] == 46


def test_fy_filter_partitions_awards(db):
    a, b = analytics.compute(db, "2025/26"), analytics.compute(db, "2026/27")
    assert a["coverage"]["awards_in_scope"] + b["coverage"]["awards_in_scope"] <= 34
    assert a["period"] == ["2025-07-01", "2026-06-30"] and analytics.fy_bounds("2025/27") is None and analytics.fy_bounds("x") is None
    assert analytics.fy_options(db) == ["2026/27", "2025/26"]


def test_empty_database_still_discloses_coverage(app_db):
    with SessionLocal() as db:
        for t in (m.Project, m.IndicatorResult, m.IndicatorRun, m.Amendment, m.Contract, m.Award, m.Tender):
            db.query(t).delete()
        db.commit()
        out = analytics.compute(db, None)
        assert out["kpis"]["recorded_award_value_minor"] == 0 and out["coverage"]["statement"]


def test_snapshot_reproduces(db):
    snap = analytics.snapshot(db, "2025/26")
    assert snap.inputs["fy"] == "2025/26" and snap.inputs["version"] == analytics.VERSION
    assert analytics.verify_snapshot(db, snap)
    db.query(m.Award).filter_by(id=1).update({"value_minor": 1})
    db.commit()
    assert not analytics.verify_snapshot(db, snap)


def test_analytics_page_never_shows_value_without_coverage(client):
    html = client.get("/analytics").text
    assert "Coverage limitation" in html and "recorded contract value" in html
    assert "National total" not in html and "total public spending" in html  # only inside the disclaimer sentence
    assert "View as table" in html and 'role="img"' in html


# ---------------------------------------------------------------- search
def run(db, **kw):
    return search.search_tenders(db, search.TenderFilters.from_params(kw), REF)


def titles(res):
    return [t.title for t in res["rows"]]


def test_fulltext_search_matches_title_entity_and_supplier(db):
    assert titles(run(db, q="solar pumps")) == ["Supply of solar water pumps"]
    assert run(db, q="Ziwa Basin")["total"] == db.query(m.Tender).join(m.Entity).filter(m.Entity.name.like("Ziwa Basin%")).count() == 4          # entity name
    assert run(db, q="Kilele")["total"] == db.query(m.Award).join(m.Supplier).filter(m.Supplier.name.like("Kilele%")).count() == 5   # supplier name via awards
    assert run(db, q="ocds-syn001-0007")["total"] == 1    # ocid
    assert run(db, q="nonexistentword")["total"] == 0


@pytest.mark.parametrize("q", ['"', "' OR 1=1 --", "a*", "NEAR(", "title:solar", "(((", "\\", "%", "; DROP TABLE tenders;--"])
def test_search_input_cannot_break_query(db, q):
    res = run(db, q=q)
    assert res["total"] >= 0
    assert db.query(m.Tender).count() == 46


def test_each_filter_narrows_correctly(db):
    total = run(db)["total"]
    assert total == 46
    assert run(db, status="active")["total"] == 11
    assert all(t.county == "Kisumu" for t in run(db, county="Kisumu")["rows"])
    assert 0 < run(db, category="goods", sector="Health")["total"] == db.query(m.Tender).filter_by(category="goods", sector="Health").count()
    assert run(db, method="Restricted tender")["total"] == 1
    eid = db.query(m.Entity).filter_by(name="Highland Rural Roads Directorate").one().id
    assert all(t.entity_id == eid for t in run(db, entity_id=eid)["rows"])
    sid = db.query(m.Supplier).filter_by(name="Kilele Civil Works Ltd").one().id
    assert run(db, supplier_id=sid)["total"] == 5
    assert all(t.published_date >= "2026-10-01" for t in run(db, published_from="2026-10-01")["rows"])
    assert all(t.published_date <= "2025-12-31" for t in run(db, published_to="2025-12-31")["rows"])
    soon = run(db, closing_within="10")
    assert {t.title for t in soon["rows"]} == {"Supply of school desks", "Pipe supply and fittings"}   # closing in 5 and 9 days; solar pumps closes in 12
    assert run(db, closing_within="0")["total"] == 0


def test_value_filter_discloses_excluded_missing_estimates(db):
    res = run(db, value_min="1")
    assert res["total"] == 46 - 7 and res["excluded_no_value"] == 7
    big = run(db, value_min="1000000000")
    assert [t.ocid for t in big["rows"]] == ["ocds-syn001-0030"]
    assert run(db, value_min="10", value_max="5")["total"] == 0


def test_sort_and_pagination(db):
    asc = run(db, sort="value_asc", value_min="1")["rows"]
    vals = [t.estimate_minor for t in asc]
    assert vals == sorted(vals)
    desc = run(db, sort="value_desc")["rows"]
    assert desc[0].ocid == "ocds-syn001-0030"
    p1, p2 = run(db, page="1"), run(db, page="2")
    assert p1["pages"] == 5 and not {t.id for t in p1["rows"]} & {t.id for t in p2["rows"]}
    assert run(db, sort="bogus")["rows"] and search.TenderFilters.from_params({"value_min": "abc", "page": "-4"}).page == 1


def test_tenders_page_filters_in_url_and_no_match_state(client):
    r = client.get("/tenders?county=Kisumu&status=complete")
    assert r.status_code == 200 and "tenders found" in r.text
    r = client.get("/tenders?q=zzzzzz")
    assert "No tenders match these filters" in r.text and "Sources and coverage" in r.text
    assert "were excluded from this value filter" in client.get("/tenders?value_min=1").text
