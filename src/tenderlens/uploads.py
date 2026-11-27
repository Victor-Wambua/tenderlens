"""Safe image upload handling: size cap, magic-byte sniffing, decode check, re-encode (drops EXIF/GPS and any appended payload)."""
from __future__ import annotations

import io
import secrets
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .config import settings

MAX_DIM = 8000
ALLOWED = {"JPEG", "PNG"}
Image.MAX_IMAGE_PIXELS = MAX_DIM * MAX_DIM


class UploadError(ValueError):
    pass


def sniff(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    return None


def process_image(data: bytes) -> bytes:
    if not data:
        raise UploadError("Empty file")
    if len(data) > settings.max_upload_bytes:
        raise UploadError("File is too large")
    kind = sniff(data)
    if kind not in ALLOWED:
        raise UploadError("Only JPEG or PNG photos are accepted")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format != kind:
                raise UploadError("File content does not match its type")
            if im.width > MAX_DIM or im.height > MAX_DIM:
                raise UploadError("Image dimensions too large")
            im.load()
            rgb = im.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as e:
        raise UploadError("File is not a valid image") from e
    clean = Image.new("RGB", rgb.size)
    clean.putdata(list(rgb.getdata()))  # fresh pixel buffer: no metadata can be carried over
    out = io.BytesIO()
    clean.save(out, "JPEG", quality=85)
    return out.getvalue()


def save_photo(data: bytes) -> str:
    processed = process_image(data)
    d = Path(settings.upload_dir) / "observations"
    d.mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(16) + ".jpg"
    (d / name).write_bytes(processed)
    return name


def photo_path(name: str) -> Path | None:
    if not name or "/" in name or "\\" in name or ".." in name:
        return None
    p = Path(settings.upload_dir) / "observations" / name
    return p if p.is_file() else None
