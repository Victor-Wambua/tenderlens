"""Template environment and shared rendering helpers."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as m
from .bootstrap import reference_date
from .config import settings
from .geo import COUNTY_TILES
from .indicators.definitions import DEFS, DISCLAIMER
from .security import csrf_token, session_user
from .sources import LICENCE_UNDECLARED

BASE = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE / "templates"))


def kes(minor: int | None, compact: bool = False) -> str:
    if minor is None:
        return "Not published"
    v = minor / 100
    if compact:
        for div, suf in ((1e9, "bn"), (1e6, "M"), (1e3, "k")):
            if abs(v) >= div:
                return f"KES {v / div:,.1f}{suf}"
    return f"KES {v:,.0f}"


def val(v: Any, empty: str = "Not published") -> Any:
    return empty if v in (None, "") else v


def abbrevs() -> dict[str, str]:
    used: set[str] = set()
    out: dict[str, str] = {}
    for c in sorted(COUNTY_TILES):
        letters = [ch for ch in c.upper() if ch.isalpha()]
        cand = "".join(letters[:3])
        k = 3
        while cand in used:
            cand = letters[0] + letters[1] + letters[k] if k < len(letters) else cand + "X"
            k += 1
        used.add(cand)
        out[c] = cand
    return out


ABBR = abbrevs()


def heat_class(value: float, vmax: float) -> int:
    if vmax <= 0 or value <= 0:
        return 0
    r = value / vmax
    return 1 if r < 0.25 else 2 if r < 0.5 else 3 if r < 0.75 else 4


def urlencode_dict(d: dict[str, Any], page: int) -> str:
    from urllib.parse import urlencode
    return urlencode({**{k: v for k, v in d.items() if v not in (None, "")}, "page": page})


def days_until(d: str | None) -> int | None:
    from datetime import date as _d
    try:
        return (_d.fromisoformat(d) - reference_date()).days if d else None
    except ValueError:
        return None


templates.env.filters["days_until"] = days_until
templates.env.filters["urlencode_dict"] = urlencode_dict
templates.env.filters["kes"] = kes
templates.env.filters["val"] = val
templates.env.globals.update(DEFS=DEFS, DISCLAIMER=DISCLAIMER, COUNTY_TILES=COUNTY_TILES, ABBR=ABBR, heat_class=heat_class,
                             LICENCE_UNDECLARED=LICENCE_UNDECLARED, enumerate=enumerate, min=min, max=max)


def synthetic_loaded(db: Session) -> bool:
    return bool(db.scalar(select(func.count(m.SourceDataset.id)).where(
        m.SourceDataset.data_class == "synthetic test data", m.SourceDataset.id.in_(select(m.Tender.dataset_id).distinct()))))


VERIFIED_ROLES = {"analyst", "moderator", "admin"}


def indicators_visible(user: m.User | None) -> bool:
    return settings.public_indicators or bool(user and user.role in VERIFIED_ROLES)


def render(request: Request, db: Session, name: str, status: int = 200, **ctx: Any) -> HTMLResponse:
    user = session_user(request, db)
    flash = request.session.pop("flash", None)
    base = {"request": request, "user": user, "csrf_value": csrf_token(request), "flash": flash, "settings": settings,
            "ref": reference_date(), "show_synthetic": settings.synthetic_banner and synthetic_loaded(db),
            "path": request.url.path, "show_ind": indicators_visible(user), "licence_flag": LICENCE_UNDECLARED}
    base.update(ctx)
    return templates.TemplateResponse(request, name, base, status_code=status)


def flash(request: Request, msg: str, kind: str = "ok") -> None:
    request.session["flash"] = {"msg": msg, "kind": kind}


def today() -> date:
    return reference_date()
