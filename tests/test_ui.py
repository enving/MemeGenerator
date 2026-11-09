import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

from scraper.get_news_source import validate_news_url
from utils.image import example_image

APP = str(Path(__file__).resolve().parents[1] / "run_ui.py")


@pytest.fixture
def app(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("NEON_POSTGRES", raising=False)
    return AppTest.from_file(APP, default_timeout=15).run()


def test_start_and_example_work_without_ai(app):
    assert not app.exception
    assert not app.error
    assert "Hier entsteht" in app.markdown[-1].value or any(
        "Hier entsteht" in item.value for item in app.markdown
    )
    app.button[0].click().run()
    assert not app.exception
    assert not app.warning
    assert app.text_area[0].value == "Nur kurz was ändern"
    assert app.get("image")


def test_text_and_settings_survive_mode_changes(app):
    app.button[0].click().run()
    app.text_area[0].set_value("Mein Text bleibt erhalten").run()
    app.slider[0].set_value(66).run()
    app.checkbox[0].uncheck().run()
    app.radio[0].set_value("KI aus Artikel").run()
    assert app.button[-1].disabled
    assert any("noch nicht eingerichtet" in info.value for info in app.info)
    app.radio[0].set_value("Eigener Text").run()
    assert app.text_area[0].value == "Mein Text bleibt erhalten"
    assert app.slider[0].value == 66
    assert not app.checkbox[0].value
    assert not app.exception
    assert not app.warning


@pytest.mark.parametrize(
    "url",
    [
        "",
        "ein Artikel",
        "file:///etc/passwd",
        "http://localhost/a",
        "http://127.0.0.1",
        "https://user:pass@example.org/a",
        "https://example.org:abc/a",
        "http://192.168.1.1/a",
    ],
)
def test_invalid_article_url_is_rejected(url):
    with pytest.raises(ValueError, match="Artikel-URL"):
        validate_news_url(url)


def test_valid_article_url_is_trimmed():
    assert (
        validate_news_url("  https://example.org/news?x=1  ")
        == "https://example.org/news?x=1"
    )


@pytest.fixture
def fake_ai(app, monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder")
    monkeypatch.setenv("NEON_POSTGRES", "test-placeholder")
    original = importlib.util.find_spec
    modules = {
        "openai",
        "instructor",
        "gradio_client",
        "sqlalchemy",
        "pgvector",
        "newspaper",
    }
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *args: (
            SimpleNamespace() if name in modules else original(name, *args)
        ),
    )
    output = tmp_path / "generated.png"

    def generate(*args):
        output.write_bytes(example_image())
        return output

    backend = SimpleNamespace(create_upload_file=generate)
    monkeypatch.setitem(sys.modules, "main", backend)
    app.button[0].click().run()
    app.radio[0].set_value("KI aus Artikel").run()
    return app, backend, output


def test_ai_success_persists_and_cleans_up_output(fake_ai):
    app, _, output = fake_ai
    app.text_input[0].set_value("https://example.org/news")
    app.button[-1].click().run()
    assert not app.exception
    assert not app.error
    assert app.session_state["ai_result"]["data"] == example_image()
    assert not output.exists()
    app.run()
    assert app.session_state["ai_result"]["data"] == example_image()


def test_ai_error_is_recoverable_and_does_not_expose_details(fake_ai):
    app, backend, _ = fake_ai

    def failure(*args):
        raise RuntimeError("sensitive-backend-details")

    backend.create_upload_file = failure
    app.text_input[0].set_value("https://example.org/news")
    app.button[-1].click().run()
    assert not app.exception
    assert len(app.error) == 1
    assert "versuche es erneut" in app.error[0].value
    assert "sensitive" not in app.error[0].value
    app.radio[0].set_value("Eigener Text").run()
    assert not app.exception
    assert app.get("image")


def test_invalid_url_never_calls_backend(fake_ai):
    app, backend, _ = fake_ai

    def unexpected(*args):
        pytest.fail("Invalid URL reached the AI backend")

    backend.create_upload_file = unexpected
    app.text_input[0].set_value("kein Link")
    app.button[-1].click().run()
    assert not app.exception
    assert "Artikel-URL" in app.error[0].value
