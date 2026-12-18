from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
FORMAT_TO_MIME = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


class ImageValidationError(ValueError):
    """Raised when an uploaded image fails security or format validation."""


@dataclass(slots=True)
class ValidatedImage:
    """Validated image payload ready for in-memory AI inspection."""

    filename: str
    mime_type: str
    image_format: str
    width: int
    height: int
    size_bytes: int
    data: bytes


def validate_uploaded_image(
    file_storage: FileStorage | None,
    max_bytes: int = 5 * 1024 * 1024,
) -> ValidatedImage:
    """Validate uploaded image extension, size, and binary structure via Pillow."""
    if file_storage is None or not file_storage.filename:
        raise ImageValidationError("Please select a product image to upload.")

    safe_name = secure_filename(file_storage.filename)
    if not safe_name or "." not in safe_name:
        raise ImageValidationError(
            "Invalid file name. Allowed formats: JPG, JPEG, PNG, and WEBP."
        )

    ext = safe_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ImageValidationError(
            f"Unsupported file extension '.{ext}'. Allowed formats: JPG, JPEG, PNG, WEBP."
        )

    raw_bytes = file_storage.read(max_bytes + 1)
    if not raw_bytes:
        raise ImageValidationError("The uploaded file is empty.")

    if len(raw_bytes) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise ImageValidationError(f"Image exceeds the maximum allowed size of {max_mb} MB.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img_meta:
            image_format = (img_meta.format or "").upper()
            width, height = img_meta.size
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError(
            "The uploaded file is not a valid or readable image."
        ) from exc

    if image_format not in FORMAT_TO_MIME:
        raise ImageValidationError(
            f"Detected image format '{image_format or 'unknown'}' is not permitted. "
            "Allowed formats: JPG, JPEG, PNG, WEBP."
        )

    return ValidatedImage(
        filename=safe_name,
        mime_type=FORMAT_TO_MIME[image_format],
        image_format=image_format,
        width=width,
        height=height,
        size_bytes=len(raw_bytes),
        data=raw_bytes,
    )
