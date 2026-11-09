"""Real browser checks. Set MEME_TEST_URL to an already running local app."""

import os
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import expect, sync_playwright

from utils.image import image_bytes

URL = os.getenv("MEME_TEST_URL")
pytestmark = [
    pytest.mark.browser,
    pytest.mark.skipif(not URL, reason="MEME_TEST_URL fehlt"),
]


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    context = browser.new_context(
        viewport={"width": 1280, "height": 900}, accept_downloads=True
    )
    context.set_default_timeout(8000)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(URL)
    expect(
        page.get_by_role("heading", name="Meme Generator", exact=True)
    ).to_be_visible()
    yield page
    assert not errors, errors
    assert page.locator('[data-testid="stException"]').count() == 0
    context.close()


def example(page):
    page.get_by_role("button", name="Beispiel ausprobieren").click()
    expect(page.get_by_label("Text oben", exact=True)).to_have_value(
        "Nur kurz was ändern"
    )
    expect(page.get_by_role("button", name="PNG herunterladen")).to_be_enabled()
    expect(page.locator('[data-testid="stImage"] img')).to_be_visible()


def edit_top(page, text):
    image = page.locator('[data-testid="stImage"] img')
    previous = image.get_attribute("src")
    page.get_by_label("Text oben", exact=True).fill(text)
    page.get_by_label("Text oben", exact=True).press("Tab")
    expect(image).not_to_have_attribute("src", previous)


@pytest.mark.parametrize("width,height", [(1280, 900), (390, 844), (320, 568)])
def test_desktop_and_mobile_example_download(page, tmp_path, width, height):
    page.set_viewport_size({"width": width, "height": height})
    example(page)
    edit_top(page, "Nur kurz die Webseite testen")
    image = page.locator('[data-testid="stImage"] img')
    # Every rendered control and the preview must stay inside the viewport.
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    box = image.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= width + 1
    image_response = page.request.get(image.get_attribute("src"))
    assert image_response.ok
    with page.expect_download() as download_info:
        page.get_by_role("button", name="PNG herunterladen").click()
    download = download_info.value
    path = tmp_path / download.suggested_filename
    download.save_as(path)
    assert path.read_bytes() == image_response.body()
    result = Image.open(path)
    assert result.format == "PNG" and result.size == (720, 480)
    expect(page.get_by_label("Text oben", exact=True)).to_have_value(
        "Nur kurz die Webseite testen"
    )
    artifacts = os.getenv("MEME_TEST_ARTIFACTS")
    if artifacts and width in (1280, 390):
        directory = Path(artifacts)
        directory.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(directory / f"web-{width}.png"), full_page=True)


@pytest.mark.parametrize(
    "format,mime,extension",
    [
        ("PNG", "image/png", "png"),
        ("JPEG", "image/jpeg", "jpg"),
        ("WEBP", "image/webp", "webp"),
    ],
)
def test_image_upload_export_and_removal(page, tmp_path, format, mime, extension):
    source = Image.new(
        "RGBA" if format == "PNG" else "RGB",
        (640, 360),
        (40, 100, 150, 0) if format == "PNG" else "steelblue",
    )
    page.locator("input[type=file]").set_input_files(
        {
            "name": f"upload.{extension}",
            "mimeType": mime,
            "buffer": image_bytes(source, format=format),
        }
    )
    expect(page.get_by_text("640 × 360 Pixel · Eigenes Bild")).to_be_visible()
    expect(page.get_by_role("button", name="PNG herunterladen")).to_be_disabled()
    edit_top(page, "Grüße aus dem Browser")
    expect(page.get_by_role("button", name="PNG herunterladen")).to_be_enabled()
    with page.expect_download() as download_info:
        page.get_by_role("button", name="PNG herunterladen").click()
    path = tmp_path / "result.png"
    download_info.value.save_as(path)
    result = Image.open(path)
    assert result.size == (640, 360) and result.format == "PNG"
    if format == "PNG":
        assert result.getpixel((320, 180))[3] == 0
    page.get_by_role("button", name=f"Remove upload.{extension}", exact=True).click()
    expect(page.get_by_role("heading", name="Hier entsteht dein Meme")).to_be_visible()
    expect(page.get_by_role("button", name="PNG herunterladen")).to_have_count(0)


def test_corrupt_image_recovery_and_mode_switch(page):
    page.locator("input[type=file]").set_input_files(
        {"name": "broken.png", "mimeType": "image/png", "buffer": b"not an image"}
    )
    expect(
        page.get_by_text(
            "Die Datei ist kein lesbares Bild. Bitte wähle ein anderes Bild."
        )
    ).to_be_visible()
    expect(page.get_by_role("button", name="PNG herunterladen")).to_have_count(0)
    page.get_by_role("button", name="Remove broken.png", exact=True).click()
    example(page)
    edit_top(page, "Dieser Text bleibt erhalten")
    # Native radio inputs are visually hidden by Streamlit; click their labels.
    page.get_by_text("KI aus Artikel", exact=True).click()
    expect(page.get_by_role("button", name="KI-Meme erstellen")).to_be_disabled()
    page.get_by_text("Eigener Text", exact=True).click()
    expect(page.get_by_label("Text oben", exact=True)).to_have_value(
        "Dieser Text bleibt erhalten"
    )
    expect(page.get_by_role("button", name="PNG herunterladen")).to_be_enabled()


def test_sessions_keep_separate_memes(page, browser):
    example(page)
    edit_top(page, "ERSTE SITZUNG")
    first_url = page.locator('[data-testid="stImage"] img').get_attribute("src")
    first_data = page.request.get(first_url).body()
    context = browser.new_context()
    try:
        second = context.new_page()
        second.goto(URL)
        example(second)
        edit_top(second, "ZWEITE SITZUNG")
        second_url = second.locator('[data-testid="stImage"] img').get_attribute("src")
        assert first_data != second.request.get(second_url).body()
        assert page.request.get(first_url).body() == first_data
        expect(page.get_by_label("Text oben", exact=True)).to_have_value(
            "ERSTE SITZUNG"
        )
    finally:
        context.close()
