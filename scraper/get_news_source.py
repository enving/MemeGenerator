import ipaddress
import os
from urllib.parse import urlsplit


def validate_news_url(url: str) -> str:
    url = url.strip()
    try:
        parts = urlsplit(url)
        if (
            parts.scheme not in {"https", "http"}
            or not parts.hostname
            or parts.username
            or parts.password
        ):
            raise ValueError
        # Do not allow obvious local addresses in a remotely submitted article URL.
        host = parts.hostname.rstrip(".").lower()
        if (
            host == "localhost"
            or host.endswith((".localhost", ".local"))
            or "." not in host
        ):
            raise ValueError
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ValueError
        _ = parts.port  # Validate malformed port numbers too.
    except ValueError as exc:
        raise ValueError(
            "Bitte gib eine vollständige öffentliche Artikel-URL mit https:// oder http:// ein."
        ) from exc
    return url


def get_news_article(url):
    from newspaper import Article
    from newspaper.configuration import Configuration

    url = validate_news_url(url)
    config = Configuration()
    config.request_timeout = 15
    proxy = os.getenv("NEWS_PROXY_URL")
    if proxy:
        config.proxies = {"http": proxy, "https": proxy}
    article = Article(url, config=config)
    article.download()
    article.parse()
    if not article.text.strip():
        raise ValueError(
            "Aus diesem Artikel konnte kein Text gelesen werden. Bitte wähle einen anderen Artikel."
        )
    return article.text
