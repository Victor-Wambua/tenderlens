"""Signed-in workspace: evidence, saved searches, compare, reports, moderation, ingestion, admin."""
from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import analytics, corrections, reports, search
from .. import models as m
from ..db import get_db
from ..indicators.engine import run_indicators
from ..models import ROLES, now
from ..ocds.ingest import ingest_file
from ..security import audit, csrf_protect, limiter, require
from ..uploads import UploadError, save_photo
from ..web import flash, render, today
from .public import current_run, ind_counts

router = APIRouter(prefix="/w", dependencies=[Depends(csrf_protect)])
User = m.User


def back(request: Request, default: str = "/w") -> RedirectResponse:
    ref = request.headers.get("referer", "")
    host = request.url.netloc
    if ref and ref.split("//", 1)[-1].startswith(host):
        return RedirectResponse(ref, 303)
    return RedirectResponse(default, 303)


@router.get("", response_class=HTMLResponse)
def overview(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    uid = user.id
    ctx: dict[str, Any] = {
        "n_saved": db.scalar(select(func.count(m.SavedSearch.id)).where(m.SavedSearch.user_id == uid)),
        "n_cols": db.scalar(select(func.count(m.Collection.id)).where(m.Collection.user_id == uid)),
        "n_alerts": db.scalar(select(func.count(m.OpportunityAlert.id)).where(m.OpportunityAlert.user_id == uid)),
        "saved": list(db.scalars(select(m.SavedSearch).where(m.SavedSearch.user_id == uid).order_by(m.SavedSearch.id.desc()).limit(5))),
        "counts": ind_counts(db), "cov": analytics.coverage_cached(db),
        "q_corr": db.scalar(select(func.count(m.Correction.id)).where(m.Correction.status == "open")) if user.role in {"moderator", "admin"} else None,
        "q_obs": db.scalar(select(func.count(m.Observation.id)).where(m.Observation.status == "pending")) if user.role in {"moderator", "admin"} else None,
        "last_run": db.scalar(select(m.IngestRun).order_by(m.IngestRun.id.desc()).limit(1)) if user.role == "admin" else None,
    }
    return render(request, db, "w_overview.html", **ctx)


@router.get("/search", response_class=HTMLResponse)
def adv_search(request: Request, db: Session = Depends(get_db), user: User = Depends(require("analyst_tools"))):
    f = search.TenderFilters.from_params(request.query_params)
    res = search.search_tenders(db, f, today())
    return render(request, db, "tenders.html", f=f, res=res, facets=search.facets(db), entities=list(db.scalars(select(m.Entity).order_by(m.Entity.name))),
                  workspace=True, qs=f.as_query(), cov=analytics.coverage_cached(db), collections=list(db.scalars(select(m.Collection).where(m.Collection.user_id == user.id))))


@router.get("/compare", response_class=HTMLResponse)
def compare(request: Request, db: Session = Depends(get_db), user: User = Depends(require("analyst_tools")), a: int = 0, b: int = 0):
    sups = list(db.scalars(select(m.Supplier).order_by(m.Supplier.name)))
    cols: list[dict[str, Any]] = []
    err = ""
    if a and b and a == b:
        err = "Choose two different suppliers."
    elif a and b:
        for sid in (a, b):
            s = db.get(m.Supplier, sid)
            if not s:
                continue
            aw = list(db.scalars(select(m.Award).where(m.Award.supplier_id == sid)))
            ents = {x.tender.entity.name for x in aw if x.tender.entity}
            dates = sorted(x.awarded_date for x in aw if x.awarded_date)
            cols.append({"s": s, "n": len(aw), "value": sum(x.value_minor or 0 for x in aw), "n_val": sum(1 for x in aw if x.value_minor is not None),
                         "entities": len(ents), "first": dates[0] if dates else None, "last": dates[-1] if dates else None,
                         "n_ind": len(list(db.scalars(select(m.IndicatorResult.id).where(m.IndicatorResult.subject_type == "supplier", m.IndicatorResult.subject_id == sid))))})
    return render(request, db, "w_compare.html", sups=sups, cols=cols, a=a, b=b, err=err)


# ---- saved searches
@router.get("/saved", response_class=HTMLResponse)
def saved(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    rows = list(db.scalars(select(m.SavedSearch).where(m.SavedSearch.user_id == user.id).order_by(m.SavedSearch.id.desc())))
    out = []
    for s in rows:
        f = search.TenderFilters.from_params(s.query)
        total = search.search_tenders(db, f, today(), page_size=1)["total"]
        out.append({"s": s, "total": total, "new": max(0, total - s.last_seen_count), "qs": "&".join(f"{k}={v}" for k, v in f.as_query().items())})
    return render(request, db, "w_saved.html", rows=out)


@router.post("/saved")
def saved_create(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in")), name: str = Form(""),
                 qs: str = Form("")):
    from urllib.parse import parse_qsl
    params = dict(parse_qsl(qs.lstrip("?"), keep_blank_values=False))
    name = name.strip()[:120]
    if not name:
        flash(request, "Give the saved search a name.", "bad")
        return back(request)
    f = search.TenderFilters.from_params(params)
    total = search.search_tenders(db, f, today(), page_size=1)["total"]
    db.add(m.SavedSearch(user_id=user.id, name=name, query=f.as_query(), last_seen_count=total))
    db.commit()
    flash(request, "Search saved.")
    return RedirectResponse("/w/saved", 303)


@router.post("/saved/{sid}/delete")
def saved_delete(sid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    s = db.get(m.SavedSearch, sid)
    if not s or s.user_id != user.id:
        raise HTTPException(404)
    db.delete(s)
    db.commit()
    flash(request, "Saved search deleted.")
    return RedirectResponse("/w/saved", 303)


@router.post("/saved/{sid}/rename")
def saved_rename(sid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in")), name: str = Form("")):
    s = db.get(m.SavedSearch, sid)
    if not s or s.user_id != user.id:
        raise HTTPException(404)
    name = name.strip()[:120]
    if not name:
        flash(request, "Give the saved search a name.", "bad")
        return RedirectResponse("/w/saved", 303)
    old, s.name = s.name, name
    db.commit()
    audit(db, request, user, "saved_search.rename", f"saved_search:{sid}", f"{old[:60]} -> {name[:60]}")
    flash(request, "Saved search renamed.")
    return RedirectResponse("/w/saved", 303)


@router.post("/saved/{sid}/seen")
def saved_seen(sid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    s = db.get(m.SavedSearch, sid)
    if not s or s.user_id != user.id:
        raise HTTPException(404)
    s.last_seen_count = search.search_tenders(db, search.TenderFilters.from_params(s.query), today(), page_size=1)["total"]
    db.commit()
    audit(db, request, user, "saved_search.seen", f"saved_search:{sid}", f"seen_count={s.last_seen_count}")
    flash(request, "Marked as seen. New matches will count from now.")
    return RedirectResponse("/w/saved", 303)


# ---- watchlist (tenders and procuring entities; owner-only)
WATCH_TYPES: dict[str, Any] = {"tender": m.Tender, "entity": m.Entity}


@router.get("/watchlist", response_class=HTMLResponse)
def watchlist(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    rows = list(db.scalars(select(m.WatchItem).where(m.WatchItem.user_id == user.id).order_by(m.WatchItem.id.desc())))
    out = []
    for w in rows:
        rec = db.get(WATCH_TYPES[w.item_type], w.item_id) if w.item_type in WATCH_TYPES else None
        if rec is None:
            out.append({"w": w, "gone": True})
        elif w.item_type == "tender":
            out.append({"w": w, "kind": "Tender", "name": rec.title, "url": f"/tenders/{rec.id}", "status": rec.status or "status not published",
                        "note": f"Closes {rec.closing_date}" if rec.closing_date else "Closing date not published"})
        else:
            n = db.scalar(select(func.count(m.Tender.id)).where(m.Tender.entity_id == rec.id)) or 0
            out.append({"w": w, "kind": "Buyer / agency", "name": rec.name, "url": f"/entities/{rec.id}", "status": "",
                        "note": f"{n} tender record{'' if n == 1 else 's'}"})
    return render(request, db, "w_watchlist.html", rows=out)


@router.post("/watchlist")
def watch_add(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in")), item_type: str = Form(""), item_id: int = Form(0)):
    if item_type not in WATCH_TYPES or item_id <= 0 or db.get(WATCH_TYPES[item_type], item_id) is None:
        raise HTTPException(422, "Bad item")
    exists = db.scalar(select(m.WatchItem.id).where(m.WatchItem.user_id == user.id, m.WatchItem.item_type == item_type, m.WatchItem.item_id == item_id))
    if not exists:
        db.add(m.WatchItem(user_id=user.id, item_type=item_type, item_id=item_id))
        db.commit()
        audit(db, request, user, "watchlist.add", f"{item_type}:{item_id}")
    flash(request, "Added to your watchlist.")
    return back(request, "/w/watchlist")


@router.post("/watchlist/{wid}/remove")
def watch_remove(wid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    w = db.get(m.WatchItem, wid)
    if not w or w.user_id != user.id:
        raise HTTPException(404)
    target = f"{w.item_type}:{w.item_id}"
    db.delete(w)
    db.commit()
    audit(db, request, user, "watchlist.remove", target)
    flash(request, "Removed from your watchlist.")
    return RedirectResponse("/w/watchlist", 303)


# ---- evidence collections
@router.get("/collections", response_class=HTMLResponse)
def collections_list(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    cols = list(db.scalars(select(m.Collection).where(m.Collection.user_id == user.id).order_by(m.Collection.id.desc())))
    return render(request, db, "w_collections.html", cols=cols)


@router.post("/collections")
def collection_create(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in")), name: str = Form("")):
    name = name.strip()[:160]
    if not name:
        flash(request, "Name the collection.", "bad")
        return back(request, "/w/collections")
    c = m.Collection(user_id=user.id, name=name)
    db.add(c)
    db.commit()
    return RedirectResponse(f"/w/collections/{c.id}", 303)


def own_collection(db: Session, cid: int, user: User) -> m.Collection:
    c = db.get(m.Collection, cid)
    if not c or c.user_id != user.id:
        raise HTTPException(404)
    return c


@router.get("/collections/{cid}", response_class=HTMLResponse)
def collection_detail(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    c = own_collection(db, cid, user)
    items = [(it, reports.resolve_item(db, it)) for it in c.items]
    return render(request, db, "w_collection.html", c=c, items=items, reps=list(db.scalars(select(m.Report).where(m.Report.collection_id == cid))))


@router.post("/collections/add")
def collection_add(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in")), collection_id: int = Form(0),
                   item_type: str = Form(""), item_id: int = Form(0), note: str = Form("")):
    c = own_collection(db, collection_id, user)
    if item_type not in reports.ITEM_TYPES or item_id <= 0:
        raise HTTPException(422, "Bad item")
    if not any(i.item_type == item_type and i.item_id == item_id for i in c.items):
        db.add(m.CollectionItem(collection_id=c.id, item_type=item_type, item_id=item_id, note=note.strip()[:1000]))
        db.commit()
    flash(request, f"Added to '{c.name}'.")
    return back(request)


@router.post("/collections/{cid}/items/{iid}/remove")
def collection_remove(cid: int, iid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    c = own_collection(db, cid, user)
    it = db.get(m.CollectionItem, iid)
    if not it or it.collection_id != c.id:
        raise HTTPException(404)
    db.delete(it)
    db.commit()
    return RedirectResponse(f"/w/collections/{cid}", 303)


@router.post("/collections/{cid}/delete")
def collection_delete(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    c = own_collection(db, cid, user)
    db.delete(c)
    db.commit()
    return RedirectResponse("/w/collections", 303)


# ---- reports
@router.get("/reports", response_class=HTMLResponse)
def reports_list(request: Request, db: Session = Depends(get_db), user: User = Depends(require("analyst_tools"))):
    rows = list(db.scalars(select(m.Report).where(m.Report.user_id == user.id).order_by(m.Report.id.desc())))
    cols = list(db.scalars(select(m.Collection).where(m.Collection.user_id == user.id)))
    review = list(db.scalars(select(m.Report).where(m.Report.status == "in_review"))) if user.role in {"moderator", "admin"} else []
    return render(request, db, "w_reports.html", rows=rows, cols=cols, review=review)


@router.post("/reports")
def report_create(request: Request, db: Session = Depends(get_db), user: User = Depends(require("analyst_tools")), collection_id: int = Form(0),
                  title: str = Form("")):
    c = own_collection(db, collection_id, user)
    if not c.items:
        flash(request, "Add at least one item to the collection first.", "bad")
        return RedirectResponse("/w/reports", 303)
    r = m.Report(user_id=user.id, title=(title.strip() or c.name)[:200], collection_id=c.id, snapshot=reports.build_snapshot(db, c))
    db.add(r)
    db.commit()
    audit(db, request, user, "report.created", str(r.id))
    return RedirectResponse(f"/w/reports/{r.id}", 303)


@router.get("/reports/{rid}", response_class=HTMLResponse)
def report_view(rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("analyst_tools"))):
    r = db.get(m.Report, rid)
    if not r or (r.user_id != user.id and user.role not in {"moderator", "admin"}):
        raise HTTPException(404)
    return render(request, db, "w_report_view.html", r=r, s=r.snapshot)


@router.post("/reports/{rid}/submit")
def report_submit(rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("analyst_tools"))):
    r = db.get(m.Report, rid)
    if not r or r.user_id != user.id or r.status not in {"draft", "rejected"}:
        raise HTTPException(404)
    r.status = "in_review"
    db.commit()
    audit(db, request, user, "report.submitted", str(rid))
    return RedirectResponse(f"/w/reports/{rid}", 303)


@router.post("/reports/{rid}/decide")
def report_decide(rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("moderate")), decision: str = Form(""),
                  reason: str = Form("")):
    r = db.get(m.Report, rid)
    if not r or r.status != "in_review" or decision not in {"approve", "reject"} or len(reason.strip()) < 5:
        flash(request, "A decision and a reason are required.", "bad")
        return back(request, "/w/reports")
    r.status, r.decided_by, r.decision_reason = ("approved" if decision == "approve" else "rejected"), user.id, reason.strip()
    db.commit()
    audit(db, request, user, f"report.{r.status}", str(rid), reason)
    return RedirectResponse("/w/reports", 303)


# ---- exports log, alerts
@router.get("/exports", response_class=HTMLResponse)
def exports_page(request: Request, db: Session = Depends(get_db), user: User = Depends(require("analyst_tools"))):
    logs = list(db.scalars(select(m.ExportLog).where(m.ExportLog.user_id == user.id).order_by(m.ExportLog.id.desc()).limit(50)))
    return render(request, db, "w_exports.html", logs=logs)


@router.get("/alerts", response_class=HTMLResponse)
def alerts(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    rows = list(db.scalars(select(m.OpportunityAlert).where(m.OpportunityAlert.user_id == user.id).order_by(m.OpportunityAlert.id.desc())))
    return render(request, db, "w_alerts.html", rows=rows, facets=search.facets(db))


@router.post("/alerts")
def alert_create(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in")), sector: str = Form(""),
                 county: str = Form(""), category: str = Form(""), keywords: str = Form("")):
    if not (sector or county or category or keywords.strip()):
        flash(request, "Choose at least one criterion for the alert.", "bad")
        return back(request, "/w/alerts")
    db.add(m.OpportunityAlert(user_id=user.id, sector=sector[:80], county=county[:80], category=category[:80], keywords=keywords.strip()[:200]))
    db.commit()
    flash(request, "Alert saved. Email delivery is not configured in this build; matches are listed on the Opportunities page.")
    return RedirectResponse("/w/alerts", 303)


@router.post("/alerts/{aid}/delete")
def alert_delete(aid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    a = db.get(m.OpportunityAlert, aid)
    if not a or a.user_id != user.id:
        raise HTTPException(404)
    db.delete(a)
    db.commit()
    flash(request, "Alert deleted.")
    return RedirectResponse("/w/alerts", 303)


# ---- corrections queue
@router.get("/corrections", response_class=HTMLResponse)
def corr_queue(request: Request, db: Session = Depends(get_db), user: User = Depends(require("moderate")), status: str = "open"):
    rows = list(db.scalars(select(m.Correction).where(m.Correction.status == status).order_by(m.Correction.id)))
    hist = list(db.scalars(select(m.RecordHistory).order_by(m.RecordHistory.id.desc()).limit(20)))
    return render(request, db, "w_corrections.html", rows=rows, cstatus=status, hist=hist)


@router.post("/corrections/{cid}/decide")
def corr_decide(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("moderate")), decision: str = Form(""),
                reason: str = Form(""), value: str = Form("")):
    c = db.get(m.Correction, cid)
    if not c:
        raise HTTPException(404)
    try:
        corrections.decide(db, c, user, decision == "accept", reason, value if value.strip() else None)
    except corrections.CorrectionError as e:
        flash(request, str(e), "bad")
        return RedirectResponse("/w/corrections", 303)
    audit(db, request, user, f"correction.{c.status}", str(cid), reason)
    if c.status == "accepted":
        search.rebuild_fts(db)
        run_indicators(db, today())
    flash(request, f"Correction #{cid} {c.status}. Change history recorded.")
    return RedirectResponse("/w/corrections", 303)


# ---- field submissions
@router.get("/field", response_class=HTMLResponse)
def field(request: Request, db: Session = Depends(get_db), user: User = Depends(require("signed_in"))):
    mod = user.role in {"moderator", "admin"}
    pending = list(db.scalars(select(m.Observation).where(m.Observation.status == "pending").order_by(m.Observation.id))) if mod else []
    mine = list(db.scalars(select(m.Observation).where(m.Observation.user_id == user.id).order_by(m.Observation.id.desc())))
    projects = list(db.scalars(select(m.Project).order_by(m.Project.name)))
    return render(request, db, "w_field.html", pending=pending, mine=mine, projects=projects, mod=mod, errors=[], form={})


@router.post("/field", response_class=HTMLResponse)
async def field_submit(request: Request, db: Session = Depends(get_db), user: User = Depends(require("observe")), project_id: int = Form(0),
                       observed_at: str = Form(""), reported_status: str = Form(""), text: str = Form(""), document_ref: str = Form(""),
                       lat: str = Form(""), lon: str = Form(""), consent: str = Form(""), photo: UploadFile | None = File(None)):
    if not limiter.allow(f"obs:{user.id}", 10, 86400):
        raise HTTPException(429, "Daily submission limit reached")
    errs: list[str] = []
    proj = db.get(m.Project, project_id)
    if not proj:
        errs.append("Choose a project")
    try:
        when = datetime.fromisoformat(observed_at)
        if when > now():
            errs.append("Observation time cannot be in the future")
    except ValueError:
        when = now()
        errs.append("Enter the date and time you observed the site")
    if reported_status not in {"not started", "ongoing", "stalled", "complete", "other"}:
        errs.append("Choose a reported status")
    if len(text.strip()) < 10 or len(text) > 2000:
        errs.append("Describe what you saw (10 to 2000 characters)")
    if not consent:
        errs.append("Confirm you took the photo yourself and avoided identifiable faces and number plates")
    la = lo = None
    try:
        if lat.strip() or lon.strip():
            la, lo = float(lat), float(lon)
            if not (-5 <= la <= 5.5 and 33 <= lo <= 42.5):
                errs.append("Coordinates must be within Kenya's bounding box")
    except ValueError:
        errs.append("Coordinates must be numbers")
    name = ""
    if photo is not None and photo.filename:
        data = await photo.read(5 * 1024 * 1024 + 1)
        try:
            name = save_photo(data)
        except UploadError as e:
            errs.append(str(e))
    if errs:
        mine = list(db.scalars(select(m.Observation).where(m.Observation.user_id == user.id)))
        projects = list(db.scalars(select(m.Project).order_by(m.Project.name)))
        return render(request, db, "w_field.html", status=422, pending=[], mine=mine, projects=projects, mod=user.role in {"moderator", "admin"},
                      errors=errs, form=dict(project_id=project_id, observed_at=observed_at, reported_status=reported_status, text=text,
                                             document_ref=document_ref, lat=lat, lon=lon))
    ob = m.Observation(project_id=project_id, user_id=user.id, observed_at=when, lat=la, lon=lo, reported_status=reported_status, text=text.strip(),
                       document_ref=document_ref.strip()[:300], photo_path=name)
    db.add(ob)
    db.commit()
    audit(db, request, user, "observation.submitted", str(ob.id))
    flash(request, "Submitted for review. It appears publicly only after a moderator approves it, labelled as a citizen observation.")
    return RedirectResponse("/w/field", 303)


@router.post("/field/{oid}/decide")
def field_decide(oid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("moderate")), decision: str = Form(""),
                 reason: str = Form("")):
    ob = db.get(m.Observation, oid)
    if not ob or ob.status != "pending" or decision not in {"approve", "reject"}:
        raise HTTPException(404)
    if decision == "reject" and len(reason.strip()) < 5:
        flash(request, "A reason is required to reject.", "bad")
        return RedirectResponse("/w/field", 303)
    ob.status = "approved" if decision == "approve" else "rejected"
    ob.moderator_id, ob.moderation_reason = user.id, reason.strip()
    db.commit()
    audit(db, request, user, f"observation.{ob.status}", str(oid), reason)
    flash(request, f"Observation {ob.status}.")
    return RedirectResponse("/w/field", 303)


@router.post("/projects/{pid}/inspection")
def add_inspection(pid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("moderate")),
                   inspected_on: str = Form(""), finding: str = Form(""), document_ref: str = Form("")):
    if not db.get(m.Project, pid) or len(finding.strip()) < 10 or not document_ref.strip():
        flash(request, "An official inspection needs a finding and a document reference.", "bad")
        return back(request)
    try:
        datetime.fromisoformat(inspected_on)
    except ValueError:
        flash(request, "Enter the inspection date.", "bad")
        return back(request)
    db.add(m.Inspection(project_id=pid, inspected_on=inspected_on, finding=finding.strip()[:2000], document_ref=document_ref.strip()[:300], entered_by=user.id))
    db.commit()
    audit(db, request, user, "inspection.added", str(pid), document_ref)
    return RedirectResponse(f"/projects/{pid}", 303)


# ---- admin
@router.get("/ingestion", response_class=HTMLResponse)
def ingestion(request: Request, db: Session = Depends(get_db), user: User = Depends(require("ingest"))):
    runs = list(db.scalars(select(m.IngestRun).order_by(m.IngestRun.id.desc()).limit(30)))
    ds = list(db.scalars(select(m.SourceDataset).order_by(m.SourceDataset.id)))
    issues = list(db.execute(select(m.QualityIssue.code, m.QualityIssue.severity, func.count()).group_by(m.QualityIssue.code, m.QualityIssue.severity)))
    return render(request, db, "w_ingestion.html", runs=runs, datasets=ds, issues=issues)


@router.post("/ingestion")
async def ingestion_upload(request: Request, db: Session = Depends(get_db), user: User = Depends(require("ingest")), dataset_id: int = Form(0),
                           source_url: str = Form(""), ack_licence: str = Form(""), file: UploadFile = File(...)):
    ds = db.get(m.SourceDataset, dataset_id)
    name = (file.filename or "").lower()
    if not ds or not name.endswith((".json", ".jsonl", ".ndjson", ".gz")):
        flash(request, "Choose a dataset and an OCDS .json, .jsonl or .gz file.", "bad")
        return RedirectResponse("/w/ingestion", 303)
    if "undeclared" in ds.licence_status and not ack_licence:
        flash(request, "This dataset's licence is undeclared. Tick the acknowledgement that reuse rights are unconfirmed.", "bad")
        return RedirectResponse("/w/ingestion", 303)
    data = await file.read(60 * 1024 * 1024 + 1)
    if len(data) > 60 * 1024 * 1024:
        flash(request, "File exceeds the 60 MB upload limit; use the CLI for large files.", "bad")
        return RedirectResponse("/w/ingestion", 303)
    suffix = ".jsonl.gz" if name.endswith(".gz") and ".jsonl" in name else Path(name).suffix
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / ("upload" + suffix)
        p.write_bytes(data)
        run = ingest_file(db, p, ds, source_url=source_url[:600], retrieved_at=now())
    if run.status == "succeeded":
        run_indicators(db, today())
    audit(db, request, user, "ingest.run", str(run.id), f"{run.status} {run.counts}")
    flash(request, f"Run #{run.id} {run.status}. " + ("Existing data untouched." if run.status == "failed" else f"{run.counts.get('releases_new', 0)} new releases."),
          "ok" if run.status == "succeeded" else "bad")
    return RedirectResponse("/w/ingestion", 303)


@router.post("/indicators/recompute")
def recompute(request: Request, db: Session = Depends(get_db), user: User = Depends(require("ingest"))):
    run = run_indicators(db, today())
    audit(db, request, user, "indicators.recompute", str(run.id))
    flash(request, f"Indicators recomputed (run #{run.id}, {run.result_count} results).")
    return RedirectResponse("/w/ingestion", 303)


@router.get("/users", response_class=HTMLResponse)
def users(request: Request, db: Session = Depends(get_db), user: User = Depends(require("admin"))):
    return render(request, db, "w_users.html", rows=list(db.scalars(select(m.User).order_by(m.User.id))), roles=ROLES)


@router.post("/users/{uid}/role")
def user_role(uid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("admin")), role: str = Form("")):
    target = db.get(m.User, uid)
    if not target or role not in ROLES:
        raise HTTPException(404)
    if target.role == "admin" and role != "admin" and (db.scalar(select(func.count(m.User.id)).where(m.User.role == "admin", m.User.is_active.is_(True))) or 0) <= 1:
        flash(request, "The last administrator cannot be demoted.", "bad")
        return RedirectResponse("/w/users", 303)
    old, target.role = target.role, role
    if role in {"analyst", "moderator", "admin"} and not target.totp_enabled:
        pass  # forced MFA enrolment happens at next sign-in
    db.commit()
    audit(db, request, user, "user.role_changed", target.email, f"{old} -> {role}")
    flash(request, f"{target.email} is now {role}. Privileged roles must enrol in two-step verification at next sign-in.")
    return RedirectResponse("/w/users", 303)


@router.post("/users/{uid}/active")
def user_active(uid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("admin")), active: str = Form("")):
    target = db.get(m.User, uid)
    if not target:
        raise HTTPException(404)
    if target.id == user.id:
        flash(request, "You cannot deactivate yourself.", "bad")
        return RedirectResponse("/w/users", 303)
    target.is_active = active == "1"
    db.commit()
    audit(db, request, user, "user.active_changed", target.email, str(target.is_active))
    return RedirectResponse("/w/users", 303)


@router.get("/audit", response_class=HTMLResponse)
def audit_log(request: Request, db: Session = Depends(get_db), user: User = Depends(require("admin"))):
    rows = list(db.scalars(select(m.AuditLog).order_by(m.AuditLog.id.desc()).limit(200)))
    return render(request, db, "w_audit.html", rows=rows)


__all__ = ["router", "current_run", "analytics"]
