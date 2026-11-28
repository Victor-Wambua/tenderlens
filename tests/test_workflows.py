from __future__ import annotations

from tenderlens import models as m
from tenderlens.indicators.engine import verify_run

from .conftest import csrf_of, post


def make_collection(c, name="Story"):
    r = post(c, "/w/collections", {"name": name})
    return int(r.headers["location"].rsplit("/", 1)[1])


# --------------------------------------------------------- journey: search -> supplier -> indicators -> export (HTTP level)
def test_journey_search_supplier_indicator_export(as_role):
    c = as_role("analyst")
    res = c.get("/w/search?q=lakeside")
    assert res.status_code == 200 and "Lakeside water supply extension" in res.text
    contract = c.get("/contracts/7").text
    assert "Large contract variation" in contract and "Why you see this" in contract and "not an allegation" in contract
    assert "Publisher&#39;s reason" in contract or "Publisher's reason" in contract
    sup = c.get("/suppliers/2?tab=indicators").text
    assert "Maji Bora" in sup and "not evidence of misconduct" in sup
    exp = c.get("/export/tenders.csv?q=lakeside")
    assert exp.status_code == 200 and "Lakeside water supply extension" in exp.text and "undeclared" in exp.text
    assert c.get("/w/exports").text.count("csv") >= 1


# --------------------------------------------------------- saved searches & collections & reports
def test_saved_search_counts_new_matches(as_role, db):
    c = as_role("user")
    r = post(c, "/w/saved", {"name": "Kisumu tenders", "qs": "county=Kisumu&junk=1"})
    assert r.status_code == 303
    s = db.query(m.SavedSearch).one()
    assert s.query == {"county": "Kisumu"} and s.last_seen_count > 0
    page = c.get("/w/saved").text
    assert "Kisumu tenders" in page and "county=Kisumu" in page
    assert post(c, "/w/saved", {"name": "", "qs": ""}).status_code == 303 and db.query(m.SavedSearch).count() == 1
    assert post(c, f"/w/saved/{s.id}/delete").status_code == 303 and db.query(m.SavedSearch).count() == 0


def test_collections_items_notes_and_report_lifecycle(as_role, db):
    a, mod = as_role("analyst"), as_role("moderator")
    cid = make_collection(a)
    empty = post(a, "/w/reports", {"collection_id": cid})
    assert empty.headers["location"] == "/w/reports" and db.query(m.Report).count() == 0
    post(a, "/w/collections/add", {"collection_id": cid, "item_type": "contract", "item_id": 7, "note": "Two variations, no completion record"})
    post(a, "/w/collections/add", {"collection_id": cid, "item_type": "supplier", "item_id": 2})
    post(a, "/w/collections/add", {"collection_id": cid, "item_type": "contract", "item_id": 7})
    assert db.query(m.CollectionItem).count() == 2          # duplicate ignored
    assert post(a, "/w/collections/add", {"collection_id": cid, "item_type": "bogus", "item_id": 1}).status_code == 422
    rid = int(post(a, "/w/reports", {"collection_id": cid, "title": "Lakeside file"}).headers["location"].rsplit("/", 1)[1])
    rep = db.get(m.Report, rid)
    assert rep.status == "draft" and rep.snapshot["items"][0]["indicators"] and "not national totals" in rep.snapshot["coverage_statement"]
    assert rep.snapshot["methodology_version"] == "1.0.0"
    draft = a.get(f"/w/reports/{rid}").text
    assert "Draft - not reviewed" in draft and "Print or save as PDF" not in draft
    assert "Two variations, no completion record" in draft and "not an allegation" in draft and "Licence status" in draft
    post(a, f"/w/reports/{rid}/submit")
    assert db.get(m.Report, rid).status == "in_review"
    assert post(a, f"/w/reports/{rid}/decide", {"decision": "approve", "reason": "fine"}).status_code == 403   # analysts cannot self-approve
    assert post(mod, f"/w/reports/{rid}/decide", {"decision": "approve", "reason": ""}).headers["location"] == "/w/reports"
    assert db.get(m.Report, rid).status == "in_review"      # reason required
    post(mod, f"/w/reports/{rid}/decide", {"decision": "approve", "reason": "Checked sources and wording"})
    assert db.get(m.Report, rid).status == "approved"
    final = a.get(f"/w/reports/{rid}").text
    assert "Print or save as PDF" in final and "Draft - not reviewed" not in final
    # frozen snapshot: later data changes do not alter the approved report
    db.query(m.Contract).filter_by(id=7).update({"title": "CHANGED AFTER APPROVAL"})
    db.commit()
    assert "CHANGED AFTER APPROVAL" not in a.get(f"/w/reports/{rid}").text
    assert db.query(m.AuditLog).filter(m.AuditLog.action == "report.approved").count() == 1


# --------------------------------------------------------- corrections workflow
def test_correction_public_submission_validation(as_role, db):
    anon = as_role(None)
    r = anon.post("/corrections", data={"record_type": "tender", "record_id": "1", "kind": "other", "description": "short", "email": "x",
                                        "csrf_token": csrf_of(anon, "/corrections")})
    assert r.status_code == 422 and "at least 10 characters" in r.text
    for rt, rid, field, val, msg in [("tender", "99999", "", "", "Record not found"), ("nonsense", "1", "", "", "Unknown record type"),
                                      ("tender", "1", "estimate_minor", "1", "cannot be corrected")]:
        r = anon.post("/corrections", data={"record_type": rt, "record_id": rid, "kind": "other", "description": "A long enough description",
                                            "email": "a@b.test", "proposed_field": field, "proposed_value": val, "csrf_token": csrf_of(anon, "/corrections")})
        assert r.status_code == 422 and msg in r.text, (rt, msg)
    assert db.query(m.Correction).count() == 0


def test_correction_accept_applies_change_history_audit_and_recomputes(as_role, db):
    anon, mod = as_role(None), as_role("moderator")
    r = anon.post("/corrections", data={"record_type": "tender", "record_id": "7", "kind": "wrong-value", "description": "County is wrong in the source notice",
                                        "email": "a@b.test", "proposed_field": "county", "proposed_value": "Nyeri", "csrf_token": csrf_of(anon, "/corrections")},
                  follow_redirects=False)
    assert r.status_code == 303
    assert "Correction under review (1)" in anon.get("/tenders/7").text
    cid = db.query(m.Correction).one().id
    assert post(mod, f"/w/corrections/{cid}/decide", {"decision": "accept", "reason": ""}).status_code == 303
    assert db.get(m.Correction, cid).status == "open"                  # reason required
    assert post(mod, f"/w/corrections/{cid}/decide", {"decision": "accept", "reason": "Confirmed on the notice", "value": "Kisii"}).status_code == 303
    t = db.get(m.Tender, 7)
    db.refresh(t)
    assert t.county == "Kisii"                                          # moderator override value applied
    h = db.query(m.RecordHistory).one()
    assert (h.record_type, h.field, h.old_value, h.new_value, h.reason, h.correction_id) == ("tender", "county", "Kisumu", "Kisii", "Confirmed on the notice", cid)
    assert db.query(m.AuditLog).filter(m.AuditLog.action == "correction.accepted").count() == 1
    assert "Correction under review" not in anon.get("/tenders/7").text
    assert post(mod, f"/w/corrections/{cid}/decide", {"decision": "reject", "reason": "again"}).status_code == 303
    assert db.get(m.Correction, cid).status == "accepted"               # cannot be decided twice
    cur = db.query(m.IndicatorRun).filter_by(is_current=True).count()
    assert cur == 1


def test_correction_reject_leaves_record_untouched(as_role, db):
    anon, mod = as_role(None), as_role("moderator")
    anon.post("/corrections", data={"record_type": "tender", "record_id": "7", "kind": "wrong-value", "description": "Title should be different please",
                                    "email": "a@b.test", "proposed_field": "title", "proposed_value": "Other", "csrf_token": csrf_of(anon, "/corrections")})
    cid = db.query(m.Correction).one().id
    post(mod, f"/w/corrections/{cid}/decide", {"decision": "reject", "reason": "No supporting evidence"})
    assert db.get(m.Correction, cid).status == "rejected" and db.get(m.Tender, 7).title == "Lakeside water supply extension"
    assert db.query(m.RecordHistory).count() == 0


def test_manual_relink_sets_evidence_and_confidence(as_role, db):
    anon, mod = as_role(None), as_role("moderator")
    award = db.query(m.Award).first()
    other = db.query(m.Supplier).filter(m.Supplier.id != award.supplier_id).first()
    anon.post("/corrections", data={"record_type": "award", "record_id": str(award.id), "kind": "wrong-link", "description": "Notice names a different supplier",
                                    "email": "a@b.test", "proposed_field": "supplier_id", "proposed_value": str(other.id), "csrf_token": csrf_of(anon, "/corrections")})
    cid = db.query(m.Correction).one().id
    post(mod, f"/w/corrections/{cid}/decide", {"decision": "accept", "reason": "Matches the published notice"})
    db.refresh(award)
    assert award.supplier_id == other.id and award.link_method == "manual" and award.link_confidence == "high" and award.link_locked
    assert "Matches the published notice" in award.link_evidence
    assert "manually confirmed" in as_role(None).get(f"/tenders/{award.tender_id}").text


# --------------------------------------------------------- field monitoring
def test_citizen_vs_official_separation_and_moderation(as_role, db):
    from tests.test_security import img_bytes, obs_form
    con, mod = as_role("contributor"), as_role("moderator")
    tok = csrf_of(con, "/w/field")
    con.post("/w/field", data={**obs_form(1), "csrf_token": tok, "text": "Pipes laid but no workers visible"}, files={"photo": ("a.jpg", img_bytes(), "image/jpeg")})
    page = as_role(None).get("/projects/1").text
    assert "Pipes laid" not in page and "No approved citizen observations" in page
    ob = db.query(m.Observation).one()
    assert post(mod, f"/w/field/{ob.id}/decide", {"decision": "reject", "reason": ""}).headers["location"] == "/w/field"
    assert db.get(m.Observation, ob.id).status == "pending"            # reject needs a reason
    post(mod, f"/w/field/{ob.id}/decide", {"decision": "approve", "reason": "Consistent with site visit"})
    pub = as_role(None).get("/projects/1").text
    assert "Pipes laid" in pub and "Citizen observation - not an official finding" in pub
    citizen_block = pub.split('class="evid citizen"')[1]
    official_block = pub.split('class="evid citizen"')[0]
    assert "Pipes laid" in citizen_block and "Pipes laid" not in official_block
    post(mod, "/w/projects/1/inspection", {"inspected_on": "2026-11-10", "finding": "Official finding: pipe trench inspected", "document_ref": "INSP-2026-14"})
    pub = as_role(None).get("/projects/1").text
    off = pub.split('class="evid citizen"')[0]
    assert "Official finding: pipe trench inspected" in off and "INSP-2026-14" in off
    assert "Official finding: pipe trench" not in pub.split('class="evid citizen"')[1]
    bad = post(mod, "/w/projects/1/inspection", {"inspected_on": "2026-11-10", "finding": "Finding with no document reference", "document_ref": ""})
    assert db.query(m.Inspection).count() == 1 and bad.status_code == 303
    for i in db.query(m.Inspection).all():
        assert i.document_ref


def test_non_contributor_sees_role_message(as_role):
    assert "Field contributor role required" in as_role("user").get("/w/field").text


# --------------------------------------------------------- compare / opportunities / alerts / map
def test_compare_suppliers(as_role):
    c = as_role("analyst")
    assert "Choose two different suppliers" in c.get("/w/compare?a=1&b=1").text
    html = c.get("/w/compare?a=1&b=2").text
    assert "Kilele Civil Works Ltd" in html and "Maji Bora" in html and "not evidence of misconduct" in html


def test_opportunities_lists_only_open_tenders_and_never_offers_bidding(client):
    html = client.get("/opportunities").text
    assert "Supply of solar water pumps" in html and "does not submit bids" in html
    assert "Rural road grading lot 1" not in html           # closed / awarded
    narrow = client.get("/opportunities?county=Garissa&closing_within=30").text
    assert "solar water pumps" in narrow and "Irrigation canal" not in narrow


def test_alerts_validation(as_role, db):
    c = as_role("user")
    assert post(c, "/w/alerts", {}).status_code == 303 and db.query(m.OpportunityAlert).count() == 0
    post(c, "/w/alerts", {"sector": "Water", "keywords": "pipes"})
    assert db.query(m.OpportunityAlert).count() == 1 and "Email delivery is not configured" in c.get("/w/alerts").text
    aid = db.query(m.OpportunityAlert).one().id
    other = as_role("analyst")
    assert post(other, f"/w/alerts/{aid}/delete").status_code == 404 and db.query(m.OpportunityAlert).count() == 1
    assert post(c, f"/w/alerts/{aid}/delete").status_code == 303 and db.query(m.OpportunityAlert).count() == 0
    assert "No alerts yet" in c.get("/w/alerts").text


def test_saved_search_rename_and_mark_seen(as_role, db):
    c = as_role("user")
    post(c, "/w/saved", {"name": "Roads", "qs": "q=road"})
    s = db.query(m.SavedSearch).one()
    sid = s.id
    s.last_seen_count = 0
    db.commit()
    assert "Mark as seen" in c.get("/w/saved").text
    other = as_role("analyst")
    assert post(other, f"/w/saved/{sid}/rename", {"name": "x"}).status_code == 404
    assert post(other, f"/w/saved/{sid}/seen").status_code == 404
    assert db.query(m.SavedSearch).one().name == "Roads" and db.query(m.SavedSearch).one().last_seen_count == 0
    assert post(c, f"/w/saved/{sid}/rename", {"name": "   "}).status_code == 303 and db.query(m.SavedSearch).one().name == "Roads"
    assert post(c, f"/w/saved/{sid}/rename", {"name": "Road works"}).status_code == 303 and db.query(m.SavedSearch).one().name == "Road works"
    assert post(c, f"/w/saved/{sid}/seen").status_code == 303
    row = db.query(m.SavedSearch).one()
    assert row.last_seen_count > 0
    acts = [a.action for a in db.query(m.AuditLog).all()]
    assert "saved_search.rename" in acts and "saved_search.seen" in acts


def test_watchlist_is_owner_only_audited_and_idempotent(as_role, db):
    a, b = as_role("user"), as_role("analyst")
    assert post(a, "/w/watchlist", {"item_type": "tender", "item_id": "1"}).status_code == 303
    assert post(a, "/w/watchlist", {"item_type": "tender", "item_id": "1"}).status_code == 303   # idempotent
    assert post(a, "/w/watchlist", {"item_type": "entity", "item_id": "1"}).status_code == 303
    assert db.query(m.WatchItem).count() == 2
    assert post(a, "/w/watchlist", {"item_type": "supplier", "item_id": "1"}).status_code == 422
    assert post(a, "/w/watchlist", {"item_type": "tender", "item_id": "99999"}).status_code == 422
    # tenant isolation: another user sees nothing and cannot remove it
    assert "Nothing followed yet" in b.get("/w/watchlist").text
    wid = db.query(m.WatchItem).first().id
    assert post(b, f"/w/watchlist/{wid}/remove").status_code == 404 and db.query(m.WatchItem).count() == 2
    assert "Unfollow" not in b.get("/w/watchlist").text and "Unfollow" in a.get("/w/watchlist").text
    assert post(a, f"/w/watchlist/{wid}/remove").status_code == 303 and db.query(m.WatchItem).count() == 1
    acts = [x.action for x in db.query(m.AuditLog).all()]
    assert acts.count("watchlist.add") == 2 and "watchlist.remove" in acts
    assert "You follow this buyer" in a.get("/entities/1").text and "Follow this tender" in a.get("/tenders/1").text   # tender 1 was unfollowed above
    assert "Follow this buyer" in b.get("/entities/1").text and "You follow this buyer" not in b.get("/entities/1").text


def test_watchlist_follow_buttons_hidden_when_signed_out(client):
    assert "Follow this tender" not in client.get("/tenders/1").text and "Follow this buyer" not in client.get("/entities/1").text


def test_map_page_has_no_third_party_requests_by_default(client):
    html = client.get("/map").text
    assert 'data-tile=""' in html and "http://" not in html.replace("http://www.w3.org", "") and "https://" not in html
    assert "No base map tiles" in html


# --------------------------------------------------------- admin
def test_last_admin_cannot_be_demoted_and_roles_are_audited(as_role, db):
    admin = as_role("admin")
    aid = db.query(m.User).filter_by(role="admin").one().id
    post(admin, f"/w/users/{aid}/role", {"role": "user"})
    assert db.get(m.User, aid).role == "admin"
    uid = db.query(m.User).filter_by(role="user").one().id
    post(admin, f"/w/users/{uid}/role", {"role": "analyst"})
    assert db.get(m.User, uid).role == "analyst"
    assert db.query(m.AuditLog).filter(m.AuditLog.action == "user.role_changed").count() == 1
    assert post(admin, f"/w/users/{aid}/active", {"active": "0"}).status_code == 303 and db.get(m.User, aid).is_active
    assert post(admin, f"/w/users/{uid}/role", {"role": "root"}).status_code == 404


def test_audit_log_page_lists_events(as_role):
    admin = as_role("admin")
    html = admin.get("/w/audit").text
    assert "login.ok" in html


def test_ingestion_page_upload_flow_and_licence_gate(as_role, db, tmp_path):
    admin = as_role("admin")
    ppra = db.query(m.SourceDataset).filter_by(slug="ppra-ocds-registry").one()
    synth = db.query(m.SourceDataset).filter_by(slug="synthetic-ocds").one()
    data = (tmp_path / "x.jsonl")
    data.write_text('{"ocid":"ocds-up-1","id":"r1","date":"2026-01-01T00:00:00Z","tag":["tender"],"buyer":{"name":"Up Buyer"},"tender":{"id":"t","title":"Uploaded tender","status":"active"}}\n')
    tok = csrf_of(admin, "/w/ingestion")
    r = admin.post("/w/ingestion", data={"dataset_id": ppra.id, "csrf_token": tok}, files={"file": ("x.jsonl", data.read_bytes())}, follow_redirects=False)
    assert r.status_code == 303 and db.query(m.IngestRun).count() == 1       # blocked: licence acknowledgement missing
    r = admin.post("/w/ingestion", data={"dataset_id": synth.id, "csrf_token": tok, "source_url": "https://example.invalid/x"},
                   files={"file": ("x.jsonl", data.read_bytes())}, follow_redirects=False)
    assert r.status_code == 303 and db.query(m.Tender).filter_by(ocid="ocds-up-1").count() == 1
    r = admin.post("/w/ingestion", data={"dataset_id": synth.id, "csrf_token": tok}, files={"file": ("x.exe", b"MZ")}, follow_redirects=False)
    assert db.query(m.IngestRun).count() == 2
    assert "Live fetching is not done from this page" in admin.get("/w/ingestion").text
    assert "#2" in admin.get("/w/ingestion").text


def test_indicator_verify_after_recompute_via_admin(as_role, db):
    post(as_role("admin"), "/w/indicators/recompute")
    run = db.query(m.IndicatorRun).filter_by(is_current=True).one()
    ok, _ = verify_run(db, run)
    assert ok and db.query(m.IndicatorRun).count() == 2


# --------------------------------------------------------- public content rules
def test_public_pages_carry_required_labels(client):
    home = client.get("/").text
    assert "Synthetic demonstration data" in home and "licence status: undeclared" in home and "Coverage limitation" in home
    c = client.get("/contracts/7").text
    assert "Not published" in c and "Indicators exist for verified users" in c and "Methodology v1.0.0" not in c
    s = client.get("/sources").text
    assert "Licence status: undeclared" in s and "EMPTY_AWARDS" in s and "not the share of all Kenyan" in s
    assert "never submits bids" in " ".join(client.get("/").text.split())
    t = client.get("/tenders/9").text
    assert "does not submit bids" in t
    sup = client.get("/suppliers/1").text
    assert "not evidence of misconduct" in sup


def test_every_indicator_has_methodology_page_with_all_fields(client):
    from tenderlens.indicators.definitions import DEFS
    for k, d in DEFS.items():
        html = client.get(f"/indicators/{k}").text
        for field in ("Rule", "Threshold", "Confidence", "Limits", "Configured values"):
            assert field in html, (k, field)
        assert d["name"] in html and "not an allegation" in html


def test_entity_page_shows_completeness_and_i7(as_role):
    html = as_role("analyst").get("/entities/4").text            # Bandari ward: sparse records
    assert "Publication completeness" in html and "60.0%" in html and "Incomplete entity reporting" in html


def test_api_documents_and_openapi(client):
    spec = client.get("/api/openapi.json").json()
    assert "/api/v1/tenders" in spec["paths"] and "/api/v1/analytics" in spec["paths"] and client.get("/api/docs").status_code == 200
    anon = client.get("/api/v1/contracts/7").json()["contract"]
    assert anon["indicators"] == [] and anon["indicators_visible"] is False
    from tests.conftest import login
    login(client, "analyst")
    j = client.get("/api/v1/contracts/7").json()
    assert j["meta"]["disclaimer"] and {i["id"] for i in j["contract"]["indicators"]} == {"I3", "I6", "I8"}
    assert all(i["statement"].endswith("not an allegation.") and i["supporting"] for i in j["contract"]["indicators"])
    assert client.get("/api/v1/tenders/9999").status_code == 404 and client.get("/api/v1/tenders/9999").json()["detail"] == "Not found"
    assert client.get("/api/v1/analytics?fy=2025/26").json()["analytics"]["coverage"]["statement"]
    assert client.get("/api/v1/sources").json()["sources"][0]["licence_status"].startswith("undeclared")


INDICATOR_PAGES = ["/contracts/7", "/suppliers/2?tab=indicators", "/entities/4", "/indicators/I3", "/indicators", "/contracts", "/suppliers/2", "/w"]
MARKERS = ["Large contract variation", "Why you see this", "Incomplete entity reporting", "Current instances", "Currently shown", "Repeated time extensions"]


def test_indicators_hidden_from_anonymous_and_unverified_users(as_role):
    for role in (None, "user", "contributor"):
        c = as_role(role)
        for p in INDICATOR_PAGES:
            r = c.get(p)
            if r.status_code != 200:
                continue
            for mk in MARKERS:
                if p.startswith("/indicators") and mk in {"Large contract variation", "Repeated time extensions", "Incomplete entity reporting"}:
                    continue   # indicator names are public methodology
                assert mk not in r.text, (role, p, mk)
        assert "Indicators exist for verified users" in c.get("/contracts/7").text
        assert "Indicators exist for verified users" in c.get("/suppliers/2?tab=indicators").text
        assert "Indicators exist for verified users" in c.get("/entities/4").text
        assert "Instances are shown to verified users" in c.get("/indicators/I3").text
        j = c.get("/api/v1/contracts/7").json()["contract"]
        assert j["indicators"] == [] and "verified accounts" in j["indicators_note"]
        # underlying records and coverage stay public
        page = c.get("/contracts/7").text
        assert "Publisher&#39;s reason" in page or "Publisher's reason" in page
        assert "Coverage limitation" in c.get("/analytics").text
    # methodology stays public
    assert "Rule" in as_role(None).get("/indicators/I3").text


def test_indicators_visible_to_verified_roles(as_role):
    for role in ("analyst", "moderator", "admin"):
        c = as_role(role)
        assert "Large contract variation" in c.get("/contracts/7").text
        assert "Current instances" in c.get("/indicators/I3").text
        assert c.get("/api/v1/contracts/7").json()["contract"]["indicators_visible"] is True


def test_public_indicators_flag_opens_them(client):
    from tenderlens.config import settings
    settings.public_indicators = True
    try:
        assert "Large contract variation" in client.get("/contracts/7").text
        assert {i["id"] for i in client.get("/api/v1/contracts/7").json()["contract"]["indicators"]} == {"I3", "I6", "I8"}
    finally:
        settings.public_indicators = False
