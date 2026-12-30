"""Upload file type, size, magic-byte, and path-traversal validation."""
from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import Path
from typing import Tuple

from app.core.exceptions import ValidationAppError

ALLOWED_DATA_EXTENSIONS = {".csv", ".xlsx"}
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_XLSX_UNCOMPRESSED_BYTES = 250 * 1024 * 1024  # Zip-bomb protection (250 MB)


def validate_data_upload(filename: str, content: bytes, max_mb: int = 50) -> Tuple[str, str]:
    """Validate CSV/XLSX upload extension, size, and structural signature."""
    if not filename:
        raise ValidationAppError("Missing upload filename.")
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_DATA_EXTENSIONS:
        raise ValidationAppError(
            "Unsupported file type. Please upload a .csv or .xlsx file.",
            details={"allowed": sorted(ALLOWED_DATA_EXTENSIONS)},
        )
    if not content:
        raise ValidationAppError("Uploaded file is empty.")
    max_bytes = max_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise ValidationAppError(f"File exceeds the maximum allowed size of {max_mb} MB.")

    if ext == ".xlsx":
        if not content.startswith(b"PK\x03\x04"):
            raise ValidationAppError("Invalid XLSX file header. The file may be corrupted or renamed.")
        try:
            with zipfile.ZipFile(BytesIO(content)) as zf:
                total_uncompressed = sum(info.file_size for info in zf.infolist())
                if total_uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                    raise ValidationAppError("XLSX archive expands beyond safe processing limits.")
                names = zf.namelist()
                if "[Content_Types].xml" not in names:
                    raise ValidationAppError("Invalid Excel workbook structure.")
        except zipfile.BadZipFile:
            raise ValidationAppError("Corrupted XLSX archive.")
    else:
        # Reject obvious binary uploads disguised as .csv
        if b"\x00" in content[:4096]:
            raise ValidationAppError("Binary content detected in CSV upload.")

    return ext, Path(filename).name


def validate_logo_upload(filename: str, content: bytes, max_mb: int = 5) -> str:
    """Validate uploaded company logo for Report Studio."""
    if not filename:
        raise ValidationAppError("Missing logo filename.")
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationAppError("Logo must be a PNG, JPG, or WEBP image.")
    if not content or len(content) > max_mb * 1024 * 1024:
        raise ValidationAppError(f"Logo must be non-empty and under {max_mb} MB.")
    signatures = {
        ".png": b"\x89PNG\r\n\x1a\n",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
    }
    if ext in signatures and not content.startswith(signatures[ext]):
        raise ValidationAppError("Image file signature does not match its extension.")
    if ext == ".webp" and not (content[:4] == b"RIFF" and content[8:12] == b"WEBP"):
        raise ValidationAppError("Invalid WEBP image file.")
    return ext


def safe_resolve_within(base_dir: Path, target_path: Path) -> Path:
    """Ensure target_path resolves strictly inside base_dir (prevents path traversal)."""
    base_resolved = base_dir.resolve()
    target_resolved = target_path.resolve()
    try:
        target_resolved.relative_to(base_resolved)
    except ValueError:
        raise ValidationAppError("Invalid file path reference.")
    return target_resolved
