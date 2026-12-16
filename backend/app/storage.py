"""Original-file storage and metadata extraction.

Files are stored content-addressed (by SHA-256) and never overwritten.
Extracted metadata (EXIF GPS/time, perceptual hash) is kept separate from
user-entered information, as required by FR-05 provenance rules.
"""
import hashlib
import io
from datetime import datetime
from pathlib import Path

from PIL import ExifTags, Image
from sqlalchemy.orm import Session

from .db import STORAGE_DIR
from .models import Document


def store_file(db: Session, project_id: str, kind: str, filename: str, mime: str, data: bytes, user_id: str) -> Document:
    sha = hashlib.sha256(data).hexdigest()
    ext = Path(filename).suffix.lower()[:10]
    path = STORAGE_DIR / sha[:2] / f"{sha}{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(data)
    doc = Document(project_id=project_id, kind=kind, filename=filename, mime=mime or "application/octet-stream",
                   size=len(data), sha256=sha, storage_path=str(path.relative_to(STORAGE_DIR)), uploaded_by=user_id)
    db.add(doc)
    db.flush()
    return doc


def file_path(doc: Document) -> Path:
    return STORAGE_DIR / doc.storage_path


def is_image(mime: str) -> bool:
    return (mime or "").startswith("image/")


def dhash(data: bytes, size: int = 8) -> str | None:
    """Difference hash: robust to resizing/recompression, so near-duplicates match."""
    try:
        img = Image.open(io.BytesIO(data)).convert("L").resize((size + 1, size), Image.LANCZOS)
    except Exception:
        return None
    px = list(img.getdata())
    bits = 0
    for row in range(size):
        for col in range(size):
            left = px[row * (size + 1) + col]
            right = px[row * (size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return f"{bits:0{size * size // 4}x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def _ratio(v) -> float:
    try:
        return float(v)
    except TypeError:
        return v[0] / v[1]


def exif_metadata(data: bytes) -> dict | None:
    try:
        img = Image.open(io.BytesIO(data))
        raw = img.getexif()
    except Exception:
        return None
    if not raw:
        return None
    out: dict = {}
    tags = {ExifTags.TAGS.get(k, k): v for k, v in raw.items()}
    for key in ("Make", "Model", "DateTime"):
        if key in tags:
            out[key.lower()] = str(tags[key])
    try:
        sub = raw.get_ifd(0x8769)
        if 0x9003 in sub:
            out["datetime_original"] = str(sub[0x9003])
        gps = raw.get_ifd(0x8825)
        if gps and 2 in gps and 4 in gps:
            lat = sum(_ratio(x) / (60 ** i) for i, x in enumerate(gps[2]))
            lng = sum(_ratio(x) / (60 ** i) for i, x in enumerate(gps[4]))
            if gps.get(1) == "S":
                lat = -lat
            if gps.get(3) == "W":
                lng = -lng
            out["gps_lat"], out["gps_lng"] = round(lat, 6), round(lng, 6)
    except Exception:
        pass
    if "datetime_original" in out:
        try:
            out["captured_at"] = datetime.strptime(out["datetime_original"], "%Y:%m:%d %H:%M:%S").isoformat()
        except ValueError:
            pass
    return out or None
