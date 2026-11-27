"""Read OCDS releases from release packages (.json), JSON Lines (.jsonl) or gzip of either."""
from __future__ import annotations

import gzip
import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_hash(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _open(path: Path):  # type: ignore[no-untyped-def]
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("r", encoding="utf-8")


def iter_releases(path: Path) -> Iterator[tuple[Any, str | None]]:
    """Yield (release_or_error_marker, parse_error). Malformed lines are reported, never silently dropped."""
    name = path.name.replace(".gz", "")
    with _open(path) as f:
        if name.endswith(".jsonl") or name.endswith(".ndjson"):
            for n, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as e:
                    yield None, f"line {n}: invalid JSON ({e.msg})"
                    continue
                if isinstance(obj, dict) and isinstance(obj.get("releases"), list):  # a package per line
                    for r in obj["releases"]:
                        yield r, None
                else:
                    yield obj, None
        else:
            try:
                obj = json.load(f)
            except json.JSONDecodeError as e:
                yield None, f"invalid JSON ({e.msg})"
                return
            if isinstance(obj, dict) and isinstance(obj.get("releases"), list):
                yield from ((r, None) for r in obj["releases"])
            elif isinstance(obj, list):
                yield from ((r, None) for r in obj)
            else:
                yield None, "file is neither a release package nor a list of releases"
