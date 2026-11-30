from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:  # pragma: no cover - optional dependency
    pillow_heif = None

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/heic", "image/heif"}
MAX_PHOTO_BYTES = 15 * 1024 * 1024
MAX_PHOTOS = 20
MAX_LONG_SIDE = 1600
JPEG_QUALITY = 80


class ImageValidationError(ValueError):
    pass


def process_diagnostic_photo(data: bytes, content_type: str) -> bytes:
    if len(data) > MAX_PHOTO_BYTES:
        raise ImageValidationError("La imagen supera el tamaño máximo permitido")
    if content_type.lower() not in ALLOWED_IMAGE_TYPES:
        raise ImageValidationError("Tipo de imagen no permitido")

    try:
        image = Image.open(BytesIO(data))
        image = ImageOps.exif_transpose(image)
    except Exception as exc:  # pragma: no cover - depends on codecs
        raise ImageValidationError("No se pudo procesar la imagen") from exc

    image = image.convert("RGB")
    image.thumbnail((MAX_LONG_SIDE, MAX_LONG_SIDE))
    out = BytesIO()
    image.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return out.getvalue()


def save_photo_bytes(base_dir: Path, report_id: int, position: int, data: bytes) -> str:
    report_dir = base_dir / "diagnostics" / str(report_id)
    report_dir.mkdir(parents=True, exist_ok=True)
    path = report_dir / f"{position:02d}.jpg"
    path.write_bytes(data)
    return str(path)
