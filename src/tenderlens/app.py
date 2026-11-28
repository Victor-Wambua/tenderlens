from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from .config import assert_safe_config, settings
from .db import SessionLocal
from .routers import api, auth, public, workspace
from .security import Forbidden, NeedLogin, limiter, security_headers
from .web import render

BASE = Path(__file__).parent


def create_app() -> FastAPI:
    assert_safe_config()
    app = FastAPI(title="TenderLens API", version="0.1.0", description="Public procurement intelligence. Indicators are for further investigation, not allegations.",
                  docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")

    @app.middleware("http")
    async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        ip = request.client.host if request.client else "unknown"
        if not request.url.path.startswith("/static") and not limiter.allow(f"ip:{ip}", settings.rate_limit_per_minute):
            if request.url.path.startswith(("/api/", "/export/")):
                return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429, headers={"Retry-After": "60"})
            with SessionLocal() as db:
                limited = render(request, db, "error.html", status=429, code=429, title="Too many requests",
                                 msg="You have made a lot of requests in a short time. Wait about a minute, then try again.")
            limited.headers["Retry-After"] = "60"
            return limited
        resp = await call_next(request)
        for k, v in security_headers().items():
            resp.headers.setdefault(k, v)
        if request.url.path.startswith(("/w", "/account", "/signin")):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, session_cookie="tl_session", max_age=8 * 3600,
                       same_site="lax", https_only=settings.secure_cookies)
    app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")

    @app.exception_handler(NeedLogin)
    async def need_login(request: Request, exc: NeedLogin) -> Response:
        from urllib.parse import quote
        return RedirectResponse(f"/signin?next={quote(exc.next_url)}", 303)

    @app.exception_handler(Forbidden)
    async def forbidden(request: Request, exc: Forbidden) -> Response:
        with SessionLocal() as db:
            return render(request, db, "error.html", status=403, code=403, title="You do not have access to this page",
                          msg="Your role does not include this area. Ask an administrator if you need it.")

    @app.exception_handler(StarletteHTTPException)
    async def http_exc(request: Request, exc: StarletteHTTPException) -> Response:
        if request.url.path.startswith("/api/") or (request.url.path.startswith("/export/") and exc.status_code in {401, 403, 429}):
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        titles = {404: "Page not found", 403: "Request refused", 429: "Too many requests", 422: "We could not process that request"}
        with SessionLocal() as db:
            return render(request, db, "error.html", status=exc.status_code, code=exc.status_code,
                          title=titles.get(exc.status_code, "Something went wrong"), msg=str(exc.detail) if exc.status_code != 404 else "That record or page does not exist.")

    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, exc: RequestValidationError) -> Response:
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": "Invalid request"}, status_code=422)
        with SessionLocal() as db:
            return render(request, db, "error.html", status=422, code=422, title="We could not process that request", msg="Check the form and try again.")

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> Response:
        import logging
        logging.getLogger("tenderlens").exception("unhandled error")
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": "Internal error"}, status_code=500)
        try:
            with SessionLocal() as db:
                return render(request, db, "error.html", status=500, code=500, title="Something went wrong on our side",
                              msg="The error was logged. Your data was not changed by this page. Try again in a moment, or go back to the home page.")
        except Exception:
            return HTMLResponse("<h1>Something went wrong</h1><p>The error was logged. Please try again.</p>", status_code=500)

    for r in (public.router, auth.router, workspace.router, api.router):
        app.include_router(r)
    return app


app = create_app()
__all__ = ["app", "create_app", "HTTPException"]
