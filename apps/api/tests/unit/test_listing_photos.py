"""A picture is taken in as a picture and as nothing else."""

import io
import threading
import warnings

import pytest
from PIL import Image

from services import listing_photos
from services.listing_photos import PhotoError, read_photo

RED, BLUE = (220, 20, 20), (20, 20, 220)


def _file(image: Image.Image, form: str = "JPEG", **options) -> bytes:
    file = io.BytesIO()
    image.save(file, form, **options)
    return file.getvalue()


def _half_red(width: int, height: int) -> Image.Image:
    """Red on the left, blue on the right."""
    image = Image.new("RGB", (width, height), BLUE)
    image.paste(RED, (0, 0, width // 2, height))
    return image


def _close(pixel, colour) -> bool:
    return all(abs(a - b) < 40 for a, b in zip(pixel, colour, strict=True))


@pytest.mark.parametrize("form", ["JPEG", "PNG", "WEBP"])
def test_a_large_picture_is_kept_in_two_sizes(form):
    photo = read_photo(_file(_half_red(3000, 2000), form))

    assert (photo.width, photo.height) == (1920, 1280)
    large, small = Image.open(io.BytesIO(photo.large)), Image.open(io.BytesIO(photo.small))
    assert (large.format, large.size) == ("JPEG", (1920, 1280))
    assert (small.format, small.size) == ("JPEG", (480, 320))
    assert _close(small.getpixel((10, 160)), RED) and _close(small.getpixel((470, 160)), BLUE)


def test_a_small_picture_is_not_blown_up():
    photo = read_photo(_file(_half_red(300, 200)))

    assert (photo.width, photo.height) == (300, 200)
    assert Image.open(io.BytesIO(photo.small)).size == (300, 200)


def test_a_picture_taken_sideways_stands_upright():
    exif = Image.Exif()
    exif[0x0112] = 6  # turned a quarter to the right to be looked at

    photo = read_photo(_file(_half_red(2400, 1200), exif=exif))

    assert (photo.width, photo.height) == (960, 1920)
    large = Image.open(io.BytesIO(photo.large))
    assert _close(large.getpixel((480, 20)), RED) and _close(large.getpixel((480, 1900)), BLUE)


def test_where_it_was_taken_and_who_took_it_stay_out():
    exif = Image.Exif()
    exif[0x013B] = "Anna Agentka"
    exif.get_ifd(0x8825)[2] = (50.0, 3.0, 41.0)
    data = _file(_half_red(800, 600), exif=exif, comment=b"Tajna 17")
    assert b"Anna Agentka" in data and b"Tajna 17" in data

    photo = read_photo(data)

    for kept in (photo.large, photo.small):
        assert b"Anna" not in kept and b"Tajna" not in kept and b"Exif" not in kept
        assert not Image.open(io.BytesIO(kept)).getexif()


def test_what_is_see_through_is_white():
    glass = Image.new("RGBA", (100, 100), (0, 0, 0, 0))

    photo = read_photo(_file(glass, "PNG"))

    assert _close(Image.open(io.BytesIO(photo.large)).getpixel((50, 50)), (255, 255, 255))


@pytest.mark.parametrize("mode", ["CMYK", "L", "P", "1", "I;16"])
def test_every_kind_of_picture_becomes_one_a_browser_shows(mode):
    form = "JPEG" if mode in ("CMYK", "L") else "PNG"
    image = Image.new(mode, (64, 64)) if mode == "I;16" else _half_red(64, 64).convert(mode)

    assert Image.open(io.BytesIO(read_photo(_file(image, form)).large)).mode == "RGB"


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"%PDF-1.7",
        b"<svg xmlns='http://www.w3.org/2000/svg'/>",
        _file(_half_red(64, 64), "GIF"),
        _file(_half_red(800, 600))[:2000],
        _file(_half_red(800, 600), "PNG")[:200],
    ],
    ids=["nothing", "pdf", "svg", "gif", "half a jpeg", "half a png"],
)
def test_what_is_no_photo_is_refused(data):
    with pytest.raises(PhotoError) as refused:
        read_photo(data)

    assert refused.value.reason == "not_a_photo"


def test_a_picture_that_would_fill_the_memory_is_refused_before_it_is_opened(monkeypatch):
    bomb = _file(Image.new("1", (20_000, 10_000)), "PNG")
    assert len(bomb) < 100_000

    def never(*_):
        raise AssertionError("it was decoded")

    monkeypatch.setattr(Image.Image, "thumbnail", never)
    with warnings.catch_warnings(), pytest.raises(PhotoError) as refused:
        warnings.simplefilter("error")
        read_photo(bomb)

    assert refused.value.reason == "too_many_pixels"


async def test_two_pictures_are_not_opened_at_once(monkeypatch):
    """Each of them can take 150 MB while it is read, and the smallest server has 512."""
    import asyncio

    inside = threading.Lock()

    def one_only(_data):
        assert inside.acquire(blocking=False), "two at once"
        try:
            threading.Event().wait(0.05)
        finally:
            inside.release()

    monkeypatch.setattr(listing_photos, "read_photo", one_only)

    await asyncio.gather(*(listing_photos.take_in(b"x") for _ in range(4)))
