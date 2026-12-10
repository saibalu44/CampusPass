"""Validate uploaded photos and store bounded JPEG copies without their metadata."""
import base64
import io

from flask import abort
from PIL import Image, ImageOps


def decode_gallery(items):
    if not isinstance(items, list) or len(items) > 4:
        abort(400, "Choose up to four images.")
    photos = []
    for item in items:
        if not isinstance(item, str) or len(item) > 2_796_204:
            abort(400, "Each image must be 2 MiB or smaller.")
        try:
            raw = base64.b64decode(item, validate=True)
            if len(raw) > 2 * 1024 * 1024:
                abort(400, "Each image must be 2 MiB or smaller.")
            with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as original:
                if original.width * original.height > 16_000_000:
                    abort(400, "Choose an image under 16 megapixels.")
                original.load()
                photo = ImageOps.exif_transpose(original).convert("RGB")
                photo.thumbnail((1400, 1400))
                output = io.BytesIO()
                photo.save(output, format="JPEG", quality=82)
                photos.append(output.getvalue())
        except (ValueError, OSError, Image.DecompressionBombError, SyntaxError):
            abort(400, "Choose a readable JPEG, PNG or WebP image.")
    return photos
