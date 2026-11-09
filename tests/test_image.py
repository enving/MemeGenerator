from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image, ImageChops, ImageFont

from utils.image import (
    FONT_PATH,
    MAX_UPLOAD_BYTES,
    add_captions_to_image,
    example_image,
    image_bytes,
    open_image,
    render_meme,
)


def test_german_characters_have_real_glyphs():
    font = ImageFont.truetype(str(FONT_PATH), 48)
    missing_glyph = bytes(font.getmask("\u0378"))
    for character in "ÄÖÜäöüß":
        assert bytes(font.getmask(character)) != missing_glyph


@pytest.fixture
def transparent_png():
    return image_bytes(Image.new("RGBA", (400, 300), (30, 90, 140, 0)))


def test_transparent_png_and_labels_are_downloadable(
    transparent_png, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    data = render_meme(transparent_png, "Ändern & prüfen", "Grüße aus Köln")
    result = Image.open(BytesIO(data))
    assert result.format == "PNG"
    assert result.mode == "RGBA"
    assert result.size == (400, 300)
    assert result.getpixel((200, 150))[3] == 0
    assert result.getchannel("A").getextrema() == (0, 255)
    path = add_captions_to_image(
        [SimpleNamespace(box=[10, 10, 390, 110], label="Ändern & prüfen")],
        transparent_png,
    )
    assert Image.open(path).format == "PNG"


def test_parallel_generations_do_not_overwrite_each_other(
    transparent_png, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)

    def generate(label):
        return add_captions_to_image(
            [SimpleNamespace(box=[10, 10, 390, 110], label=label)],
            transparent_png,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(generate, ["ERSTES MEME", "ZWEITES MEME"]))
    assert first != second
    assert first.read_bytes() != second.read_bytes()
    assert first.exists() and second.exists()


@pytest.mark.parametrize(
    "caption", ["X" * 280, "Wort " * 50, "Grüße\nÄÖÜ ß & <script> 😊"]
)
def test_long_and_special_text_stays_inside_image(caption):
    source = image_bytes(Image.new("RGBA", (720, 480), (0, 0, 0, 0)))
    result = open_image(render_meme(source, caption, caption, font_size=96))
    bounds = result.getchannel("A").getbbox()
    assert bounds is not None
    assert bounds[0] >= 15 and bounds[1] >= 15
    assert bounds[2] <= 705 and bounds[3] <= 465
    # Neither caption runs through the middle of the image.
    assert result.getchannel("A").crop((0, 222, 720, 258)).getbbox() is None


def test_exif_rotation_and_metadata_are_handled():
    image = Image.new("RGB", (120, 80), "orange")
    exif = Image.Exif()
    exif[274] = 6
    exif[315] = "Test Author"
    data = BytesIO()
    image.save(data, format="JPEG", exif=exif)
    result = Image.open(BytesIO(render_meme(data.getvalue())))
    assert result.size == (80, 120)
    assert not result.getexif()


@pytest.mark.parametrize(
    "data,message",
    [
        (b"", "zuerst ein Bild"),
        (b"not really an image", "kein lesbares Bild"),
        (b"x" * (MAX_UPLOAD_BYTES + 1), "10 MB"),
        (image_bytes(Image.new("RGB", (20, 20))), "mindestens 32"),
        (image_bytes(Image.new("RGB", (64, 64)), format="GIF"), "PNG-, JPG- oder WebP"),
    ],
)
def test_invalid_uploads_are_rejected(data, message):
    with pytest.raises(ValueError, match=message):
        open_image(data)


def test_pixel_limit_is_checked_before_decoding():
    oversized = image_bytes(Image.new("1", (4001, 4000)))
    with pytest.raises(ValueError, match="16 Megapixel"):
        open_image(oversized)


@pytest.mark.parametrize("box", [[100, 100, 10, 10], [-50, -50, -1, -1], [2, 2, 3, 3]])
def test_invalid_detection_boxes_show_error(box, transparent_png):
    with pytest.raises(ValueError, match="Textbereiche"):
        add_captions_to_image(
            [SimpleNamespace(box=box, label="Hallo")], transparent_png
        )


def test_no_detected_objects_is_not_reported_as_success(transparent_png):
    with pytest.raises(ValueError, match="keine beschriftbaren Objekte"):
        add_captions_to_image([], transparent_png)


def test_empty_caption_preserves_image_and_caption_limit_is_enforced():
    source = example_image()
    assert (
        ImageChops.difference(
            open_image(source), open_image(render_meme(source))
        ).getbbox()
        is None
    )
    with pytest.raises(ValueError, match="280 Zeichen"):
        render_meme(source, "x" * 281)
