"""Runtime configuration, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _flag(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    database_url: str = field(default_factory=lambda: os.environ.get("TL_DATABASE_URL", "sqlite:///./tenderlens.db"))
    secret_key: str = field(default_factory=lambda: os.environ.get("TL_SECRET_KEY", "dev-only-change-me"))
    env: str = field(default_factory=lambda: os.environ.get("TL_ENV", "development"))
    upload_dir: Path = field(default_factory=lambda: Path(os.environ.get("TL_UPLOAD_DIR", "./uploads")))
    cache_dir: Path = field(default_factory=lambda: Path(os.environ.get("TL_CACHE_DIR", "./cache")))
    # Gate for paid-tier / commercial export features. OFF until PPRA confirms reuse rights in writing.
    commercial_exports: bool = field(default_factory=lambda: _flag("TL_COMMERCIAL_EXPORTS", False))
    # Optional raster tile provider for the map. Empty = no third-party requests (default).
    map_tile_url: str = field(default_factory=lambda: os.environ.get("TL_MAP_TILE_URL", ""))
    map_tile_attribution: str = field(default_factory=lambda: os.environ.get("TL_MAP_TILE_ATTRIBUTION", ""))
    max_upload_bytes: int = field(default_factory=lambda: int(os.environ.get("TL_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024))))
    rate_limit_per_minute: int = field(default_factory=lambda: int(os.environ.get("TL_RATE_LIMIT_PER_MIN", "120")))
    login_rate_limit: int = field(default_factory=lambda: int(os.environ.get("TL_LOGIN_RATE_LIMIT", "10")))
    secure_cookies: bool = field(default_factory=lambda: _flag("TL_SECURE_COOKIES", False))
    reference_date: str | None = field(default_factory=lambda: os.environ.get("TL_REFERENCE_DATE") or None)
    # Risk indicators are visible only to verified roles unless this is switched on after legal review.
    public_indicators: bool = field(default_factory=lambda: _flag("TL_PUBLIC_INDICATORS", False))
    synthetic_banner: bool = field(default_factory=lambda: _flag("TL_SYNTHETIC_BANNER", True))
    # Live registry fetching is only ever done by the CLI command; user agent is descriptive.
    user_agent: str = "TenderLens-research-ingest/0.1 (+contact: set TL_CONTACT)"

    @property
    def is_prod_like(self) -> bool:
        return self.env in {"staging", "production"}


settings = Settings()


def assert_safe_config() -> None:
    if settings.is_prod_like and settings.secret_key == "dev-only-change-me":  # noqa: S105  # nosec B105 - sentinel comparison, not a credential
        raise RuntimeError("TL_SECRET_KEY must be set outside development")
