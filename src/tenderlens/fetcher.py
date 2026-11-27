"""Guarded fetcher for public registry files. Used ONLY by `tenderlens fetch-registry`; never by the web app or tests (tests inject a mock transport).

Rules enforced here: explicit terms-review acknowledgement, robots.txt check, descriptive User-Agent, minimum interval between
requests, conditional GET with on-disk cache, streaming download with a size cap.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.robotparser
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlparse

import httpx

MAX_BYTES = 2 * 1024 * 1024 * 1024


class FetchRefused(RuntimeError):
    pass


def fetch(url: str, dest_dir: Path, *, terms_reviewed: bool, user_agent: str, min_interval: float = 5.0,
          client: httpx.Client | None = None, sleep: Callable[[float], None] = time.sleep) -> Path:
    if not terms_reviewed:
        raise FetchRefused("Refusing to fetch: the dataset licence is undeclared. Confirm reuse terms with the publisher, then pass --i-have-reviewed-terms.")
    p = urlparse(url)
    if p.scheme != "https" or not p.netloc:
        raise FetchRefused("Only https URLs are accepted")
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=60, headers={"User-Agent": user_agent})
    try:
        robots = urllib.robotparser.RobotFileParser()
        r = client.get(f"{p.scheme}://{p.netloc}/robots.txt", headers={"User-Agent": user_agent})
        if r.status_code == 200:
            robots.parse(r.text.splitlines())
            if not robots.can_fetch(user_agent, url):
                raise FetchRefused("robots.txt disallows this URL for our user agent")
        elif r.status_code >= 500:
            raise FetchRefused(f"robots.txt unavailable (HTTP {r.status_code}); not proceeding")
        sleep(min_interval)
        dest_dir.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(url.encode()).hexdigest()[:16]
        meta_path, data_path = dest_dir / f"{key}.meta.json", dest_dir / f"{key}.data"
        headers = {"User-Agent": user_agent}
        if meta_path.exists() and data_path.exists():
            meta = json.loads(meta_path.read_text())
            if meta.get("etag"):
                headers["If-None-Match"] = meta["etag"]
            if meta.get("last_modified"):
                headers["If-Modified-Since"] = meta["last_modified"]
        with client.stream("GET", url, headers=headers) as resp:
            if resp.status_code == 304:
                return data_path
            if resp.status_code != 200:
                raise FetchRefused(f"Unexpected HTTP {resp.status_code}")
            total = 0
            h = hashlib.sha256()
            tmp = data_path.with_suffix(".part")
            with tmp.open("wb") as f:
                for chunk in resp.iter_bytes():
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise FetchRefused("Download exceeds size cap")
                    h.update(chunk)
                    f.write(chunk)
            tmp.replace(data_path)
            meta_path.write_text(json.dumps({"url": url, "etag": resp.headers.get("etag"), "last_modified": resp.headers.get("last-modified"),
                                             "sha256": h.hexdigest(), "bytes": total}))
        return data_path
    finally:
        if own:
            client.close()
