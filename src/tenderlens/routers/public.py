"""Public, read-only pages: discovery, contracts, profiles, analytics, map, methodology, sources, corrections."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import analytics, corrections, search
from .. import models as m
from ..db import get_db
from ..exports import indicator_results
from ..indicators.definitions import DEFS
from ..security import csrf_protect, limiter, session_user
from ..uploads import photo_path
from ..web import flash, render, today

router = APIRouter(dependencies=[Depends(csrf_protect)])


def current_run(db: Session) -> m.IndicatorRun | None:
    return db.scalar(select(m.IndicatorRun).where(m.IndicatorRun.is_current.is_(True)))


def ind_counts(db: Session) -> dict[str, int]:
    run = current_run(db)
    if not run:
        return {}
    return {k: n for k, n in db.execute(select(m.IndicatorResult.indicator, func.count()).where(m.IndicatorResult.run_id == run.id)
                                        .group_by(m.IndicatorResult.indicator).order_by(m.IndicatorResult.indicator))}


def contract_view(db: Session, c: m.Contract) -> dict[str, Any]:
    var = sum(a.value_change_minor or 0 for a in c.amendments if a.kind == "variation")
    cur = None if c.value_minor is None else c.value_minor + var
    pct = None if not c.value_minor else var / c.value_minor * 100
    inds = indicator_results(db, "contract", c.id)
    return {"c": c, "current": cur, "var": var, "pct": pct, "n_ind": len(inds), "inds": inds}


@router.get("/healthz")
def healthz(db: Session = Depends(get_db)) -> dict[str, Any]:
    db.execute(select(1))
    return {"status": "ok", "database": "ok"}


@router.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    ref = today().isoformat()
    closing = list(db.scalars(select(m.Tender).where(m.Tender.status == "active", m.Tender.closing_date >= ref)
                              .order_by(m.Tender.closing_date).limit(5)))
    stats = {"tenders": db.scalar(select(func.count(m.Tender.id))), "contracts": db.scalar(select(func.count(m.Contract.id))),
             "suppliers": db.scalar(select(func.count(m.Supplier.id))), "entities": db.scalar(select(func.count(m.Entity.id)))}
    cov = analytics.coverage_cached(db)
    return render(request, db, "home.html", stats=stats, closing=closing, cov=cov, counts=ind_counts(db))


@router.get("/tenders", response_class=HTMLResponse)
def tenders(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    f = search.TenderFilters.from_params(request.query_params)
    res = search.search_tenders(db, f, today())
    return render(request, db, "tenders.html", f=f, res=res, facets=search.facets(db), entities=list(db.scalars(select(m.Entity).order_by(m.Entity.name))),
                  workspace=False, qs=f.as_query(), cov=analytics.coverage_cached(db))


@router.get("/tenders/{tid}", response_class=HTMLResponse)
def tender(tid: int, request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    t = db.get(m.Tender, tid)
    if not t:
        raise HTTPException(404)
    raw = db.get(m.RawRelease, t.raw_release_id) if t.raw_release_id else None
    contracts = list(db.scalars(select(m.Contract).where(m.Contract.tender_id == t.id)))
    return render(request, db, "tender.html", t=t, raw=raw, contracts=contracts, open_corr=corrections.open_count(db, "tender", t.id),
                  collections=_collections(request, db), days_left=_days_left(t), watch=_watch(request, db, "tender", t.id))


def _watch(request: Request, db: Session, item_type: str, item_id: int) -> m.WatchItem | None:
    u = session_user(request, db)
    if not u:
        return None
    return db.scalar(select(m.WatchItem).where(m.WatchItem.user_id == u.id, m.WatchItem.item_type == item_type, m.WatchItem.item_id == item_id))


def _days_left(t: m.Tender) -> int | None:
    from datetime import date
    if t.closing_date and t.status == "active":
        return (date.fromisoformat(t.closing_date) - today()).days
    return None


def _collections(request: Request, db: Session) -> list[m.Collection]:
    u = session_user(request, db)
    return list(db.scalars(select(m.Collection).where(m.Collection.user_id == u.id).order_by(m.Collection.name))) if u else []


@router.get("/contracts", response_class=HTMLResponse)
def contracts(request: Request, db: Session = Depends(get_db), q: str = "", page: int = 1) -> HTMLResponse:
    stmt = select(m.Contract).join(m.Tender, m.Tender.id == m.Contract.tender_id)
    if q.strip():
        stmt = stmt.where(m.Tender.title.ilike(f"%{q.strip()[:100]}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    page = max(1, page)
    rows = list(db.scalars(stmt.order_by(m.Contract.id).limit(15).offset((page - 1) * 15)))
    return render(request, db, "contracts.html", rows=[contract_view(db, c) for c in rows], total=total, page=page, pages=max(1, -(-total // 15)), q=q)


@router.get("/contracts/{cid}", response_class=HTMLResponse)
def contract(cid: int, request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    c = db.get(m.Contract, cid)
    if not c:
        raise HTTPException(404)
    raw = db.get(m.RawRelease, c.tender.raw_release_id) if c.tender.raw_release_id else None
    return render(request, db, "contract.html", v=contract_view(db, c), t=c.tender, raw=raw, run=current_run(db), today=today().isoformat(),
                  open_corr=corrections.open_count(db, "award", c.award_id) + corrections.open_count(db, "tender", c.tender_id),
                  collections=_collections(request, db))


@router.get("/suppliers", response_class=HTMLResponse)
def suppliers(request: Request, db: Session = Depends(get_db), q: str = "") -> HTMLResponse:
    stmt = select(m.Supplier, func.count(m.Award.id), func.coalesce(func.sum(m.Award.value_minor), 0)).outerjoin(m.Award, m.Award.supplier_id == m.Supplier.id)
    if q.strip():
        stmt = stmt.where(m.Supplier.name.ilike(f"%{q.strip()[:100]}%"))
    rows = db.execute(stmt.group_by(m.Supplier.id).order_by(m.Supplier.name).limit(100)).all()
    return render(request, db, "suppliers.html", rows=rows, q=q)


@router.get("/suppliers/{sid}", response_class=HTMLResponse)
def supplier(sid: int, request: Request, db: Session = Depends(get_db), tab: str = "overview") -> HTMLResponse:
    s = db.get(m.Supplier, sid)
    if not s:
        raise HTTPException(404)
    awards = list(db.scalars(select(m.Award).where(m.Award.supplier_id == sid).order_by(m.Award.awarded_date.desc())))
    contracts_ = [contract_view(db, c) for c in db.scalars(select(m.Contract).join(m.Award, m.Award.id == m.Contract.award_id)
                                                           .where(m.Award.supplier_id == sid).order_by(m.Contract.id))]
    by_entity: dict[int, dict[str, Any]] = {}
    for a in awards:
        e = a.tender.entity
        if e:
            d = by_entity.setdefault(e.id, {"e": e, "n": 0, "value": 0})
            d["n"] += 1
            d["value"] += a.value_minor or 0
    sup_inds = indicator_results(db, "supplier", sid)
    ent_names = {e.id: e.name for e in db.scalars(select(m.Entity))}
    datasets = list(db.scalars(select(m.SourceDataset).where(m.SourceDataset.id.in_(select(m.Tender.dataset_id).join(m.Award, m.Award.tender_id == m.Tender.id)
                                                                                 .where(m.Award.supplier_id == sid)))))
    tab = tab if tab in {"overview", "contracts", "entities", "indicators", "sources"} else "overview"
    return render(request, db, "supplier.html", s=s, awards=awards, contracts=contracts_, by_entity=list(by_entity.values()), sup_inds=sup_inds,
                  ent_names=ent_names, datasets=datasets, tab=tab, total=sum(a.value_minor or 0 for a in awards),
                  run=current_run(db), collections=_collections(request, db), open_corr=corrections.open_count(db, "supplier", sid))


@router.get("/entities", response_class=HTMLResponse)
def entities(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    rows = db.execute(select(m.Entity, func.count(m.Tender.id)).outerjoin(m.Tender, m.Tender.entity_id == m.Entity.id)
                      .group_by(m.Entity.id).order_by(m.Entity.name)).all()
    return render(request, db, "entities.html", rows=rows)


@router.get("/entities/{eid}", response_class=HTMLResponse)
def entity(eid: int, request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    e = db.get(m.Entity, eid)
    if not e:
        raise HTTPException(404)
    from ..indicators.engine import entity_completeness, load_snapshot
    passed, appl, n = entity_completeness(load_snapshot(db)).get(eid, (0, 0, 0))
    by_sup = db.execute(select(m.Supplier.id, m.Supplier.name, func.count(m.Award.id), func.coalesce(func.sum(m.Award.value_minor), 0))
                        .join(m.Award, m.Award.supplier_id == m.Supplier.id).join(m.Tender, m.Tender.id == m.Award.tender_id)
                        .where(m.Tender.entity_id == eid).group_by(m.Supplier.id).order_by(func.sum(m.Award.value_minor).desc())).all()
    run = current_run(db)
    inds = indicator_results(db, "entity", eid)
    pair = []
    if run:
        pair = [r for r in db.scalars(select(m.IndicatorResult).where(m.IndicatorResult.run_id == run.id, m.IndicatorResult.indicator == "I2"))
                if r.inputs.get("entity_id") == eid]
    tenders_ = list(db.scalars(select(m.Tender).where(m.Tender.entity_id == eid).order_by(m.Tender.published_date.desc()).limit(25)))
    sup_names = {s.id: s.name for s in db.scalars(select(m.Supplier))}
    return render(request, db, "entity.html", e=e, completeness=(round(100 * passed / appl, 1) if appl else None), n=n, by_sup=by_sup,
                  inds=inds, pair=pair, tenders=tenders_, sup_names=sup_names, run=run, watch=_watch(request, db, "entity", eid))


@router.get("/analytics", response_class=HTMLResponse)
def analytics_page(request: Request, db: Session = Depends(get_db), fy: str = "", compare: str = "", metric: str = "tenders") -> HTMLResponse:
    fy_ok = fy if analytics.fy_bounds(fy) else ""
    cmp_ok = compare if analytics.fy_bounds(compare) else ""
    a = analytics.compute(db, fy_ok or None)
    b = analytics.compute(db, cmp_ok) if cmp_ok else None
    metric = metric if metric in {"tenders", "coverage"} else "tenders"
    return render(request, db, "analytics.html", a=a, b=b, fy=fy_ok, compare=cmp_ok, fys=analytics.fy_options(db), metric=metric)


@router.get("/map", response_class=HTMLResponse)
def project_map(request: Request, db: Session = Depends(get_db), county: str = "") -> HTMLResponse:
    stmt = select(m.Project).order_by(m.Project.name)
    if county:
        stmt = stmt.where(m.Project.county == county)
    projects = list(db.scalars(stmt))
    obs = {pid: n for pid, n in db.execute(select(m.Observation.project_id, func.count()).where(m.Observation.status == "approved").group_by(m.Observation.project_id))}
    insp = {pid: n for pid, n in db.execute(select(m.Inspection.project_id, func.count()).group_by(m.Inspection.project_id))}
    per_county = {c: n for c, n in db.execute(select(m.Project.county, func.count()).group_by(m.Project.county))}
    import json
    points = [{"lat": p.lat, "lon": p.lon, "name": p.name, "status": p.official_status, "url": f"/projects/{p.id}"} for p in projects]
    return render(request, db, "map.html", projects=projects, obs=obs, insp=insp, per_county=per_county, county=county,
                  points_json=json.dumps(points))


@router.get("/projects/{pid}", response_class=HTMLResponse)
def project(pid: int, request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    p = db.get(m.Project, pid)
    if not p:
        raise HTTPException(404)
    insp = list(db.scalars(select(m.Inspection).where(m.Inspection.project_id == pid).order_by(m.Inspection.inspected_on.desc())))
    obs = list(db.scalars(select(m.Observation).where(m.Observation.project_id == pid, m.Observation.status == "approved").order_by(m.Observation.observed_at.desc())))
    return render(request, db, "project.html", p=p, insp=insp, obs=obs)


@router.get("/media/observations/{name}")
def media(name: str, request: Request, db: Session = Depends(get_db)) -> FileResponse:
    path = photo_path(name)
    ob = db.scalar(select(m.Observation).where(m.Observation.photo_path == name))
    if path is None or ob is None:
        raise HTTPException(404)
    user = session_user(request, db)
    if ob.status != "approved" and not (user and (user.id == ob.user_id or user.role in {"moderator", "admin"})):
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff", "Content-Disposition": "inline"})


@router.get("/indicators", response_class=HTMLResponse)
def indicators(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    from ..indicators.engine import load_config
    return render(request, db, "indicators.html", counts=ind_counts(db), run=current_run(db), cfg=load_config())


@router.get("/indicators/{iid}", response_class=HTMLResponse)
def indicator(iid: str, request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    if iid not in DEFS:
        raise HTTPException(404)
    from ..indicators.engine import load_config
    run = current_run(db)
    rows = list(db.scalars(select(m.IndicatorResult).where(m.IndicatorResult.run_id == run.id, m.IndicatorResult.indicator == iid)
                           .order_by(m.IndicatorResult.subject_id))) if run else []
    names = {"supplier": {s.id: s.name for s in db.scalars(select(m.Supplier))}, "entity": {e.id: e.name for e in db.scalars(select(m.Entity))}}
    return render(request, db, "indicator.html", iid=iid, d=DEFS[iid], rows=rows, run=run, cfg=load_config().get(iid, {}), names=names)


@router.get("/sources", response_class=HTMLResponse)
def sources(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    ds = list(db.scalars(select(m.SourceDataset).order_by(m.SourceDataset.id)))
    issues = list(db.execute(select(m.QualityIssue.code, m.QualityIssue.severity, func.count()).group_by(m.QualityIssue.code, m.QualityIssue.severity)
                             .order_by(m.QualityIssue.code)))
    return render(request, db, "sources.html", datasets=ds, issues=issues, cov=analytics.compute(db, None)["coverage"])


@router.get("/opportunities", response_class=HTMLResponse)
def opportunities(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    f = search.TenderFilters.from_params(request.query_params)
    f.status = "active"
    f.sort = "closing"
    f.closing_within = f.closing_within if f.closing_within is not None else 60
    res = search.search_tenders(db, f, today(), page_size=20)
    return render(request, db, "opportunities.html", f=f, res=res, facets=search.facets(db))


@router.get("/corrections", response_class=HTMLResponse)
def corrections_form(request: Request, db: Session = Depends(get_db), record_type: str = "tender", record_id: str = "") -> HTMLResponse:
    return render(request, db, "corrections.html", record_type=record_type, record_id=record_id, kinds=corrections.KINDS, errors=[], form={},
                  editable=corrections.EDITABLE)


@router.post("/corrections", response_class=HTMLResponse)
def corrections_submit(request: Request, db: Session = Depends(get_db), record_type: str = Form(""), record_id: str = Form(""),
                       kind: str = Form(""), description: str = Form(""), proposed_field: str = Form(""), proposed_value: str = Form(""),
                       email: str = Form("")):
    ip = request.client.host if request.client else "x"
    if not limiter.allow(f"corr:{ip}", 10, 3600):
        raise HTTPException(429, "Too many submissions")
    user = session_user(request, db)
    try:
        c = corrections.submit(db, record_type, int(record_id) if record_id.isdigit() else -1, kind, description, proposed_field, proposed_value,
                               email, user)
    except corrections.CorrectionError as e:
        return render(request, db, "corrections.html", status=422, record_type=record_type, record_id=record_id, kinds=corrections.KINDS,
                      errors=[str(e)], form=dict(kind=kind, description=description, proposed_field=proposed_field, proposed_value=proposed_value,
                                                 email=email), editable=corrections.EDITABLE)
    flash(request, f"Thank you. Correction #{c.id} was received and will be reviewed by an editor. The record shows 'correction under review' meanwhile.")
    return RedirectResponse("/corrections", 303)


@router.get("/about", response_class=HTMLResponse)
def about(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return render(request, db, "about.html")
