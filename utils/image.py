from __future__ import annotations

import base64
import warnings
from collections.abc import Sequence
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

if TYPE_CHECKING:
    from datatypes.types import FinalMetaphorImageLabel

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 16_000_000
MAX_CAPTION_LENGTH = 280
FONT_PATH = Path(__file__).resolve().parents[1] / "assets" / "InstrumentSans-Bold.ttf"


def open_image(data: bytes) -> Image.Image:
    """Decode a bounded image, apply camera orientation and discard metadata."""
    if not data:
        raise ValueError("Bitte lade zuerst ein Bild hoch.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError(
            "Das Bild ist größer als 10 MB. Bitte wähle eine kleinere Datei."
        )
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as source:
                if source.format not in {"PNG", "JPEG", "WEBP"}:
                    raise ValueError("Bitte verwende ein PNG-, JPG- oder WebP-Bild.")
                if source.width * source.height > MAX_IMAGE_PIXELS:
                    raise ValueError(
                        "Das Bild hat mehr als 16 Megapixel. Bitte verkleinere es."
                    )
                if min(source.size) < 32:
                    raise ValueError(
                        "Das Bild muss mindestens 32 × 32 Pixel groß sein."
                    )
                image = ImageOps.exif_transpose(source).convert("RGBA")
                image.info.clear()
                return image
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError(
            "Die Datei ist kein lesbares Bild. Bitte wähle ein anderes Bild."
        ) from exc
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError(
            "Das Bild ist zu groß. Bitte verkleinere es auf höchstens 16 Megapixel."
        ) from exc


def image_bytes(image: Image.Image, *, format: str = "PNG") -> bytes:
    output = BytesIO()
    if format == "JPEG":
        # Vision requests declare image/jpeg. Flatten alpha on a white background.
        background = Image.new("RGB", image.size, "white")
        background.paste(
            image, mask=image.getchannel("A") if image.mode == "RGBA" else None
        )
        image = background
    image.save(output, format=format)
    return output.getvalue()


def convert_to_base_64_string(image: bytes) -> str:
    return base64.b64encode(image).decode("utf-8")


def image_2_b64(image: Image.Image) -> str:
    return convert_to_base_64_string(image_bytes(image, format="JPEG"))


def _wrap_text(
    text: str, draw: ImageDraw.ImageDraw, font: ImageFont.FreeTypeFont, width: int
) -> str:
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if draw.textlength(candidate, font=font) <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
                line = ""
            # URLs and other unbroken strings also need to fit inside the image.
            for char in word:
                if line and draw.textlength(line + char, font=font) > width:
                    lines.append(line)
                    line = ""
                line += char
        lines.append(line)
    return "\n".join(lines)


def _draw_fitted_text(
    image: Image.Image,
    text: str,
    box: Sequence[int],
    font_size: int,
    *,
    align_y: str = "center",
) -> None:
    draw = ImageDraw.Draw(image)
    x0, y0, x1, y1 = box
    for size in range(font_size, 7, -1):
        font = ImageFont.truetype(str(FONT_PATH), size=size)
        stroke = max(1, size // 18)
        wrapped = _wrap_text(text, draw, font, x1 - x0 - 2 * stroke)
        bounds = draw.multiline_textbbox(
            (0, 0), wrapped, font=font, spacing=4, stroke_width=stroke, align="center"
        )
        width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
        if width <= x1 - x0 and height <= y1 - y0:
            break
    else:
        raise ValueError(
            "Der Text passt nicht in das Bild. Bitte kürze ihn oder wähle ein größeres Bild."
        )
    y = (
        y0
        if align_y == "top"
        else y1 - height
        if align_y == "bottom"
        else y0 + (y1 - y0 - height) / 2
    )
    draw.multiline_text(
        (x0 + (x1 - x0 - width) / 2 - bounds[0], y - bounds[1]),
        wrapped,
        font=font,
        fill="#ffffff",
        stroke_width=stroke,
        stroke_fill="#000000",
        spacing=4,
        align="center",
    )


def render_meme(
    original_image: bytes,
    top_text: str = "",
    bottom_text: str = "",
    *,
    font_size: int = 48,
    uppercase: bool = True,
) -> bytes:
    """Render the preview and the download from the same PNG bytes."""
    if any(len(text) > MAX_CAPTION_LENGTH for text in (top_text, bottom_text)):
        raise ValueError(
            f"Bitte verwende höchstens {MAX_CAPTION_LENGTH} Zeichen je Textfeld."
        )
    if not 8 <= font_size <= 160:
        raise ValueError("Die Schriftgröße muss zwischen 8 und 160 liegen.")
    image = open_image(original_image)
    width, height = image.size
    margin = max(4, round(min(width, height) * 0.04))
    for text, box, alignment in (
        (top_text, (margin, margin, width - margin, height // 2 - margin), "top"),
        (
            bottom_text,
            (margin, height // 2 + margin, width - margin, height - margin),
            "bottom",
        ),
    ):
        text = text.strip()
        if text:
            _draw_fitted_text(
                image,
                text.upper() if uppercase else text,
                box,
                font_size,
                align_y=alignment,
            )
    return image_bytes(image)


def example_image() -> bytes:
    """An original geometric example; no external images or services needed."""
    image = Image.new("RGBA", (720, 480), "#e8e3d9")
    draw = ImageDraw.Draw(image)
    draw.line((360, 120, 360, 360), fill="#b8b1a5", width=2)
    font = ImageFont.truetype(str(FONT_PATH), size=24)
    draw.text((132, 124), "DER PLAN", fill="#38352f", font=font)
    draw.text((472, 124), "DIE REALITÄT", fill="#38352f", font=font)
    for y in (190, 242, 294):
        draw.rounded_rectangle((88, y, 272, y + 30), radius=5, fill="#42816d")
    for x, y, w, color in (
        (432, 190, 180, "#b53325"),
        (460, 212, 110, "#42816d"),
        (420, 238, 155, "#d7aa45"),
        (500, 260, 148, "#b53325"),
        (450, 288, 180, "#42816d"),
        (414, 318, 156, "#d7aa45"),
    ):
        draw.rounded_rectangle((x, y, x + w, y + 30), radius=5, fill=color)
    return image_bytes(image)


def _save_output(image: Image.Image, prefix: str) -> Path:
    directory = Path("outputs")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{prefix}_{uuid4().hex}.png"
    path.write_bytes(image_bytes(image))
    return path


def create_bounding_box_in_image(image: bytes, box_coords: Sequence[int]) -> Path:
    img = open_image(image)
    ImageDraw.Draw(img).rectangle(box_coords, outline="red", width=5)
    return _save_output(img, "boxed")


def add_captions_to_image(
    boxes: list[FinalMetaphorImageLabel], original_image: bytes
) -> Path:
    image = open_image(original_image)
    if not boxes:
        raise ValueError(
            "Im Bild wurden keine beschriftbaren Objekte gefunden. Bitte wähle ein anderes Bild."
        )
    for box in boxes:
        x0, y0, x1, y1 = box.box
        coords = (max(0, x0), max(0, y0), min(image.width, x1), min(image.height, y1))
        if coords[2] - coords[0] < 8 or coords[3] - coords[1] < 8:
            raise ValueError(
                "Die erkannten Textbereiche sind zu klein oder liegen außerhalb des Bildes."
            )
        _draw_fitted_text(image, box.label, coords, 24)
    return _save_output(image, "meme")
