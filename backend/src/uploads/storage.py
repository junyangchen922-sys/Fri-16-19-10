"""Validation and normalisation rules for uploaded images.

The rules live here rather than in the views so the path builder, the format
gate and the resize can be exercised directly by unit tests, and so every route
that accepts bytes goes through one implementation.
"""

import hashlib
import io
import uuid
from dataclasses import dataclass

from django.utils import timezone
from PIL import Image, ImageOps

#: Largest upload accepted, in bytes. Django's ``DATA_UPLOAD_MAX_MEMORY_SIZE``
#: deliberately excludes file parts and ``FILE_UPLOAD_MAX_MEMORY_SIZE`` only
#: decides memory versus temporary file, so the cap has to be explicit.
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

#: Largest accepted source dimension, checked before the resize allocates any
#: pixels so a decompression bomb is refused rather than expanded.
MAX_SOURCE_DIMENSION = 8000

#: Long edge of the stored image, comfortably above what the largest card or
#: detail view renders.
MAX_STORED_LONG_EDGE = 1600

#: Per-account caps. Without them one account can fill the server's disk.
MAX_FILES_PER_OWNER = 100
MAX_BYTES_PER_OWNER = 100 * 1024 * 1024

#: Formats worth storing, mapped to the extension and content type recorded in
#: the database. The client's filename and ``Content-Type`` header are both
#: trivially spoofable and are never consulted for this decision.
ALLOWED_FORMATS = {
    "JPEG": ("jpg", "image/jpeg"),
    "PNG": ("png", "image/png"),
    "WEBP": ("webp", "image/webp"),
}

EXTENSION_BY_CONTENT_TYPE = {content_type: extension for extension, content_type in ALLOWED_FORMATS.values()}

ALLOWED_LABEL = "JPEG, PNG or WebP"


class ImageRejected(Exception):
    """The offered bytes are not an image this application will store."""


@dataclass(frozen=True)
class NormalisedImage:
    """The bytes actually written to storage, plus the metadata describing them."""

    content: bytes
    content_type: str
    width: int
    height: int
    byte_size: int
    checksum: str


def media_upload_path(instance, filename):
    """Storage path for one media file, ignoring the client's filename.

    A client-supplied name is untrusted input: it can carry path separators, and
    two sellers who both pick ``IMG_0001.jpg`` would collide. The stored name is
    a fresh uuid and the extension comes from the format Pillow detected, while
    the original name is kept in a column purely for display.
    """

    extension = EXTENSION_BY_CONTENT_TYPE.get(getattr(instance, "content_type", ""), "bin")
    stamped = timezone.now()
    return f"uploads/{stamped:%Y}/{stamped:%m}/{uuid.uuid4().hex}.{extension}"


def checksum_for(raw):
    """sha256 of the bytes exactly as uploaded.

    Digesting the upload rather than the re-encoded result means re-picking the
    same photo is recognised as the same file regardless of how a future Pillow
    release happens to compress it.
    """

    return hashlib.sha256(raw).hexdigest()


def _looks_like_svg(raw):
    """True when the payload opens like an XML or SVG document."""

    head = raw[:512].lstrip().lower()
    return head.startswith(b"<?xml") or head.startswith(b"<svg") or b"<svg" in head


def normalise_image(raw):
    """Check ``raw`` and return the image to store, or raise :class:`ImageRejected`.

    The checks run cheapest first: byte size, then the document sniff, then the
    Pillow decode that settles the real format, then the source dimensions. Only
    after all of that is anything re-encoded.
    """

    if not raw:
        raise ImageRejected("The uploaded file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ImageRejected(f"Images must be {MAX_UPLOAD_BYTES // (1024 * 1024)} MB or smaller.")
    if _looks_like_svg(raw):
        # An SVG can carry script and would be served from the application's own
        # origin, which would hand any seller a stored cross-site scripting hole.
        raise ImageRejected(f"SVG images are not accepted. Upload {ALLOWED_LABEL}.")

    try:
        # Restrict the decoder itself, before parsing/decompressing bytes. A
        # format check after load() would still expose unsupported codecs to
        # attacker-controlled uploads disguised with an allowed extension.
        image = Image.open(io.BytesIO(raw), formats=list(ALLOWED_FORMATS))
    except Exception as exc:  # Pillow raises several unrelated types here.
        raise ImageRejected(f"The uploaded file is not a readable {ALLOWED_LABEL} image.") from exc

    detected = (image.format or "").upper()
    if detected not in ALLOWED_FORMATS:
        raise ImageRejected(f"{detected or 'This'} images are not accepted. Upload {ALLOWED_LABEL}.")

    source_width, source_height = image.size
    if max(source_width, source_height) > MAX_SOURCE_DIMENSION:
        raise ImageRejected(f"Images must be {MAX_SOURCE_DIMENSION}px or smaller on each side.")

    # Check header dimensions before allocating the decoded pixel buffer.
    try:
        image.load()
    except Exception as exc:
        raise ImageRejected(f"The uploaded file is not a readable {ALLOWED_LABEL} image.") from exc

    extension, content_type = ALLOWED_FORMATS[detected]

    # Apply the EXIF orientation before the tag is dropped, otherwise a portrait
    # phone photo would come back on its side.
    image = ImageOps.exif_transpose(image) or image
    image = _to_encodable_mode(image, detected)
    image = _cap_long_edge(image)

    # ``info`` is what carries EXIF, ICC profiles and PNG text chunks through a
    # re-encode. Clearing it is the step that strips the GPS coordinates phone
    # photos routinely embed, which a marketplace has no business republishing
    # next to a student's furniture.
    image.info = {}

    buffer = io.BytesIO()
    image.save(buffer, format=detected, **_encoder_options(detected))
    content = buffer.getvalue()
    return NormalisedImage(
        content=content,
        content_type=content_type,
        width=image.width,
        height=image.height,
        byte_size=len(content),
        checksum=checksum_for(raw),
    )


def _to_encodable_mode(image, detected):
    """Convert colour modes the target encoder cannot write."""

    if detected == "JPEG" and image.mode not in ("RGB", "L"):
        return image.convert("RGB")
    if detected == "WEBP" and image.mode not in ("RGB", "RGBA"):
        return image.convert("RGBA" if "A" in image.getbands() else "RGB")
    return image


def _cap_long_edge(image):
    """Scale the image down so its long edge is at most the stored maximum."""

    longest = max(image.size)
    if longest <= MAX_STORED_LONG_EDGE:
        return image
    scale = MAX_STORED_LONG_EDGE / longest
    width = max(1, round(image.width * scale))
    height = max(1, round(image.height * scale))
    return image.resize((width, height), Image.LANCZOS)


def _encoder_options(detected):
    """Encoder settings per format, tuned for card and detail rendering."""

    if detected == "JPEG":
        return {"quality": 85, "optimize": True, "progressive": True}
    if detected == "PNG":
        return {"optimize": True}
    return {"quality": 85, "method": 4}
