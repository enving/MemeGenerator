import os

from dotenv import load_dotenv

from scraper.get_news_source import get_news_article, validate_news_url
from utils.image import add_captions_to_image, image_2_b64, image_bytes, open_image

load_dotenv()


def send_to_logs(log, log_area, completed=None):
    log_area.update(label=log)


def create_upload_file(image: bytes, news_url: str, log_area):
    # Validate before importing optional integrations or making external calls.
    validated_image = open_image(image)
    news_url = validate_news_url(news_url)
    if not all(os.getenv(key) for key in ("OPENAI_API_KEY", "NEON_POSTGRES")):
        raise ValueError("Die KI-Funktion ist noch nicht eingerichtet.")

    from data.datafetch import retrieve_relevant_meme
    from utils.llm_queries import (
        create_metaphor_labels,
        detect_objects_in_image,
        different_scenarios,
        get_image_caption_from_llm,
    )

    send_to_logs("Artikel wird gelesen …", log_area)
    news_information = get_news_article(news_url)
    send_to_logs("Bild und Meme-Vorlage werden analysiert …", log_area)
    image_text = image_2_b64(validated_image)
    meme_information = get_image_caption_from_llm(image_text)
    relevant_meme_description = retrieve_relevant_meme(
        meme_information.image_description
    )
    send_to_logs("Pointen werden entwickelt …", log_area)
    scenarios = different_scenarios(
        meme_information, relevant_meme_description, news_information
    )
    send_to_logs("Objekte im Bild werden gesucht …", log_area)
    object_coordinates = detect_objects_in_image(
        image_bytes(validated_image, format="JPEG"),
        meme_information.physical_items_in_image,
    )
    send_to_logs("Beschriftungen werden erstellt …", log_area)
    metaphor_labels = create_metaphor_labels(
        object_coordinates,
        image_text,
        scenarios.funny_scenarios,
        news_information,
        meme_information,
    )
    send_to_logs("Meme wird gerendert …", log_area)
    return add_captions_to_image(metaphor_labels, image_bytes(validated_image))
