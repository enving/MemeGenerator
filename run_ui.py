"""Streamlit entry point. The local editor never imports the optional AI stack."""

import hashlib
import importlib.util
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from utils.image import MAX_CAPTION_LENGTH, example_image, open_image, render_meme

load_dotenv()

st.set_page_config(page_title="Meme Generator", layout="wide")
st.markdown(
    """<style>
    .stMainBlockContainer { max-width: 1180px; padding-top: 2.5rem; }
    h1 { letter-spacing: -0.03em; }
    h2, h3 { letter-spacing: -0.02em; }
    [data-testid="stImage"] img { border-radius: 12px; }
    textarea { caret-color: #b53325; }
    [data-testid="stTextArea"] textarea, [data-testid="stTextInput"] input { font-size: 1rem; }
    ::selection { background: #f6d1c8; color: #252522; }
    @media (max-width: 640px) {
      .stMainBlockContainer { padding: 1.5rem 1rem 2rem; }
      h1 { font-size: 2.1rem; }
    }
    </style>""",
    unsafe_allow_html=True,
)


def load_example():
    st.session_state.example = True
    st.session_state.editor = {
        "top_text": "Nur kurz was ändern",
        "bottom_text": "Drei Stunden später",
        "font_size": 48,
        "uppercase": True,
    }
    for key, value in st.session_state.editor.items():
        st.session_state[key] = value


def remember_control(key):
    st.session_state.editor[key] = st.session_state[key]


def ai_unavailable_reason():
    if not all(os.getenv(key) for key in ("OPENAI_API_KEY", "NEON_POSTGRES")):
        return "Die KI-Funktion ist auf diesem Server noch nicht eingerichtet. Mit eigenem Text kannst du sofort loslegen."
    if any(
        importlib.util.find_spec(module) is None
        for module in (
            "openai",
            "instructor",
            "gradio_client",
            "sqlalchemy",
            "pgvector",
            "newspaper",
        )
    ):
        return "Die KI-Erweiterung ist auf diesem Server noch nicht installiert. Der Texteditor steht dir zur Verfügung."
    return None


st.title("Meme Generator")
st.write("Bild hochladen, Pointe schreiben, Meme herunterladen.")
st.caption(
    "Eigener Text bleibt lokal auf diesem Server. Die optionale KI verarbeitet Bild und Artikel über externe Dienste."
)
st.divider()

st.session_state.setdefault(
    "editor",
    {
        "top_text": "",
        "bottom_text": "",
        "font_size": 48,
        "uppercase": True,
    },
)
editor, preview = st.columns([1, 1.15], gap="large")
result = None
source_id = None

with editor:
    st.subheader("Bild & Text")
    upload = st.file_uploader(
        "Dein Bild",
        type=["png", "jpg", "jpeg", "webp"],
        help="PNG, JPG oder WebP · höchstens 10 MB und 16 Megapixel.",
    )
    if upload is None:
        st.button("Beispiel ausprobieren", on_click=load_example, width="stretch")
    source = (
        upload.getvalue()
        if upload is not None
        else example_image()
        if st.session_state.get("example")
        else None
    )
    image = None
    if source is not None:
        try:
            image = open_image(source)
            source_id = hashlib.sha256(source).hexdigest()
            st.caption(
                f"{image.width} × {image.height} Pixel · {'Eigenes Bild' if upload is not None else 'Beispielbild'}"
            )
        except ValueError as exc:
            st.error(str(exc))

    mode = st.radio("Beschriftung", ["Eigener Text", "KI aus Artikel"], horizontal=True)
    if mode == "Eigener Text":
        settings = st.session_state.editor
        for key, value in settings.items():
            st.session_state.setdefault(key, value)
        for key, label in (("top_text", "Text oben"), ("bottom_text", "Text unten")):
            st.text_area(
                label,
                key=key,
                height=90,
                max_chars=MAX_CAPTION_LENGTH,
                placeholder="Deine Pointe …",
                on_change=remember_control,
                args=(key,),
            )
        with st.expander("Text anpassen"):
            st.slider(
                "Schriftgröße",
                18,
                96,
                key="font_size",
                on_change=remember_control,
                args=("font_size",),
            )
            st.checkbox(
                "GROSSBUCHSTABEN",
                key="uppercase",
                on_change=remember_control,
                args=("uppercase",),
            )
            st.caption("Langer Text wird umgebrochen und bei Bedarf verkleinert.")
        st.caption("Die Vorschau aktualisiert sich, sobald du das Textfeld verlässt.")
        if image is not None:
            try:
                result = render_meme(source, **st.session_state.editor)
            except ValueError as exc:
                st.error(str(exc))
    else:
        unavailable = ai_unavailable_reason()
        if unavailable:
            st.info(unavailable)
        with st.form("ai_form"):
            news_url = st.text_input("Artikel-URL", placeholder="https://…")
            st.caption(
                "Bild und Artikel werden an die KI-Dienste gesendet. Die Erstellung kann etwas dauern."
            )
            submit = st.form_submit_button(
                "KI-Meme erstellen",
                type="primary",
                disabled=bool(unavailable),
                width="stretch",
            )
        if submit:
            if image is None:
                st.error(
                    "Bitte lade zuerst ein gültiges Bild hoch oder wähle das Beispiel."
                )
            else:
                from scraper.get_news_source import validate_news_url

                try:
                    news_url = validate_news_url(news_url)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    with st.status("KI-Meme wird erstellt …", expanded=True) as status:
                        try:
                            from main import create_upload_file

                            path = create_upload_file(source, news_url, status)
                            data = path.read_bytes()
                            open_image(data)
                            st.session_state.ai_result = {
                                "source_id": source_id,
                                "data": data,
                            }
                        except Exception:  # noqa: BLE001 -- integrations raise provider-specific errors; never expose their payloads
                            status.update(
                                label="KI-Meme konnte nicht erstellt werden",
                                state="error",
                            )
                            st.error(
                                "Der Artikel oder ein KI-Dienst ist gerade nicht erreichbar. Prüfe die Artikel-URL und versuche es erneut. Du kannst auch eigenen Text verwenden."
                            )
                        else:
                            # Keep results per session and remove this request's output file.
                            path.unlink(missing_ok=True)
                            status.update(
                                label="Dein KI-Meme ist fertig",
                                state="complete",
                                expanded=False,
                            )
        saved = st.session_state.get("ai_result", {})
        if image is not None and saved.get("source_id") == source_id:
            result = saved["data"]
            st.caption("Zuletzt erfolgreich erstelltes KI-Meme für dieses Bild.")

with preview:
    st.subheader("Dein Meme")
    if result is not None:
        st.image(result, width="stretch")
        has_text = mode == "KI aus Artikel" or any(
            st.session_state.editor[key].strip() for key in ("top_text", "bottom_text")
        )
        name = Path(upload.name).stem if upload is not None else "beispiel"
        name = (
            "".join(char for char in name if char.isalnum() or char in "-_")[:60]
            or "bild"
        )
        st.download_button(
            "PNG herunterladen",
            result,
            file_name=f"meme-{name}.png",
            mime="image/png",
            type="primary",
            disabled=not has_text,
            width="stretch",
            on_click="ignore",
        )
        st.caption("PNG in Originalgröße · Vorschau und Download sind identisch.")
        if not has_text:
            st.info(
                "Schreib etwas in eines der Textfelder, um dein Meme herunterzuladen."
            )
    elif image is not None:
        st.image(image, width="stretch")
        st.info(
            "Dein Bild ist bereit. Erstelle ein KI-Meme oder wechsle zu eigenem Text."
        )
    else:
        with st.container(border=True):
            st.markdown("### Hier entsteht dein Meme")
            st.write(
                "Lade dein Bild hoch oder probiere das Beispiel aus. Danach siehst du hier deine Vorschau."
            )
            st.caption("PNG, JPG und WebP · bis 10 MB")
