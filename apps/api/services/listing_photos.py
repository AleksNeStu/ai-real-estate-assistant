"""A photo of a listing: taken in as a picture, kept in two sizes, with nothing else in it.

What a phone writes into a picture - the place, the time, the owner - does not
come in: the photo goes to a client who is not told the address.
"""

from __future__ import annotations

import asyncio
import io
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from PIL import Image, ImageOps

MAX_BYTES = 20 * 1024 * 1024
MAX_PIXELS = 50_000_000
LARGE, SMALL = 1920, 480

_FORMATS = ("JPEG", "PNG", "WEBP")
# The colours a phone writes in take half a kilobyte to name. A profile of a
# printer takes a hundred, and says nothing about a picture in RGB.
_LONGEST_PROFILE = 4096

# An open picture takes 150 MB at worst, so they are opened one after another.
_ONE_AT_A_TIME = ThreadPoolExecutor(max_workers=1, thread_name_prefix="photo")


class PhotoError(ValueError):
    """The file is no photo of a listing."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Photo:
    """The two JPEG files that are kept, and the size of the large one."""

    large: bytes
    small: bytes
    width: int
    height: int


def _on_white(image: Image.Image) -> Image.Image:
    """The pixels alone, on white where there are none."""
    if image.mode == "I;16":
        image = image.point(lambda value: value / 256).convert("L")
    seen = image.convert("RGBA") if image.has_transparency_data else image.convert("RGB")
    page = Image.new("RGB", seen.size, (255, 255, 255))
    page.paste(seen, mask=seen if seen.mode == "RGBA" else None)
    return page


def _jpeg(image: Image.Image, quality: int, profile: bytes | None) -> bytes:
    file = io.BytesIO()
    image.save(file, "JPEG", quality=quality, optimize=True, progressive=True, icc_profile=profile)
    return file.getvalue()


def read_photo(data: bytes) -> Photo:
    """Read a JPEG, a PNG or a WebP. Its size is looked at before its pixels are."""
    try:
        with Image.open(io.BytesIO(data), formats=_FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise PhotoError("too_many_pixels")
            profile = image.info.get("icc_profile") if image.mode == "RGB" else None
            # Made small first and turned after: a picture is turned in a copy.
            image.thumbnail((LARGE, LARGE), Image.Resampling.LANCZOS)
            large = _on_white(ImageOps.exif_transpose(image))
    except PhotoError:
        raise
    except Image.DecompressionBombError as exc:
        raise PhotoError("too_many_pixels") from exc
    except Exception as exc:  # noqa: BLE001 - a broken file fails in many places
        raise PhotoError("not_a_photo") from exc
    if profile and len(profile) > _LONGEST_PROFILE:
        profile = None
    small = large.copy()
    small.thumbnail((SMALL, SMALL), Image.Resampling.LANCZOS)
    return Photo(
        large=_jpeg(large, 82, profile),
        small=_jpeg(small, 75, profile),
        width=large.width,
        height=large.height,
    )


async def take_in(data: bytes) -> Photo:
    """Read a photo without stopping the server, and never two at once."""
    return await asyncio.get_running_loop().run_in_executor(_ONE_AT_A_TIME, read_photo, data)
