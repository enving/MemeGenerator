# Meme Generator

Ein Bild hochladen, Text oben und unten ergänzen und das fertige Meme als PNG herunterladen. Die Vorschau aktualisiert sich beim Verlassen eines Textfelds. Über **Beispiel ausprobieren** lässt sich der gesamte Ablauf ohne eigene Datei testen.

Der Texteditor braucht weder einen API-Schlüssel noch eine Datenbank. Bild und Text werden auf dem Rechner verarbeitet, auf dem die App läuft. Die optionale KI-Funktion beschriftet erkannte Bildobjekte anhand eines Nachrichtenartikels und verwendet dafür externe Dienste.

## Lokal starten

Voraussetzung: Python ab 3.10 und [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run streamlit run run_ui.py --server.address 127.0.0.1
```

Die Webseite ist unter **http://localhost:8501** erreichbar.

- PNG, JPG und WebP, bis 10 MB und 16 Megapixel.
- Vorschau und Download verwenden dieselben PNG-Daten in Originalgröße.
- Transparenz bleibt erhalten; Kameraausrichtung wird berücksichtigt, Metadaten werden entfernt.
- Automatischer Zeilenumbruch und Verkleinerung bei langen Texten, bis 280 Zeichen je Feld.
- Texte und Einstellungen bleiben beim Wechsel zwischen Texteditor und KI-Modus erhalten.
- Die Schrift Instrument Sans liegt mit ihrer OFL-Lizenz in `assets/`; deutsche Umlaute funktionieren auch ohne installierte Systemschriften. Nicht alle Schriftsysteme oder Emoji besitzen passende Zeichen in dieser Schrift.

Aktuelle Kontrollbilder: [Desktop](docs/web-desktop.png), [Handyansicht am Ergebnis](docs/web-mobile.png).

## Optionale KI-Funktion

```sh
uv sync --extra ai
cp .env.example .env
```

In der lokalen, ignorierten `.env` werden `OPENAI_API_KEY` und `NEON_POSTGRES` eingetragen. PostgreSQL muss das ursprüngliche Meme-Schema, pgvector und befüllte Meme-Daten enthalten; die Migrationen liegen unter `migrations/`. Die KI-Pipeline nutzt OpenAI, die Meme-Datenbank und den externen OWLv2-Dienst zur Objekterkennung. Verfügbarkeit dieser Dienste und ein nutzbares API-Kontingent sind zusätzlich erforderlich. `NEWS_PROXY_URL` ist optional.

Danach mit `uv run --extra ai streamlit run run_ui.py --server.address 127.0.0.1` starten und **KI aus Artikel** wählen. Das `--extra ai` beim Start erhält die optionalen Abhängigkeiten in der Umgebung. Ohne Konfiguration bleibt der Texteditor nutzbar; die KI-Schaltfläche erklärt ihren Einrichtungsstatus. Fehler bei Artikelabruf oder KI-Diensten werden abgefangen, das letzte erfolgreiche Ergebnis bleibt als solches gekennzeichnet. Ein anderer Bild-Upload zeigt kein KI-Ergebnis des vorherigen Bildes.

Frühere Versionen enthielten feste API- und Proxy-Zugangsdaten. Diese wurden aus den betroffenen aktiven Quelldateien und der alten LMQL-Konfiguration entfernt. Die Git-Historie wurde nicht verändert; zuvor verwendete Zugänge sollten beim Anbieter ersetzt werden. Neue Schlüssel ausschließlich als Umgebungsvariablen oder in der ignorierten `.env` speichern.

## Tests

```sh
uv sync
uv run pytest -q
uv run playwright install chromium
```

Für die Browser-Prüfungen die Webseite wie oben starten und in einem zweiten Terminal ausführen:

```sh
MEME_TEST_URL=http://127.0.0.1:8501 MEME_TEST_ARTIFACTS=.artifacts uv run pytest -q
```

Die Browser-Tests prüfen den echten Upload und PNG-Download, Übereinstimmung mit der Vorschau, beschädigte Dateien, getrennte Sitzungen, Moduswechsel und Ansichten mit 1280, 390 und 320 Pixeln Breite. Kontrollbilder werden optional im angegebenen Artefaktordner gespeichert. Ohne `MEME_TEST_URL` werden nur die Browser-Tests übersprungen. KI-Erfolg und KI-Fehler werden mit einem simulierten Backend geprüft; dies ersetzt keinen echten Durchlauf mit den externen Diensten.

Geprüfter Stand vom 09.11.2026: **40 Tests bestanden**, einschließlich acht Chromium-Browserprüfungen. Auch das Docker-Image wurde gebaut und dieselben Browserprüfungen gegen dessen laufende Webseite ausgeführt. Die Handyansichten sind emulierte Fenstergrößen; echte iOS-/Android-Geräte und Safari wurden nicht geprüft. Echte KI-Anfragen wurden ohne konfigurierte API und befüllte Datenbank nicht ausgeführt.

## Docker

```sh
docker build -t meme-generator .
docker run --rm -p 127.0.0.1:8501:8501 meme-generator
# Mit eingerichteter KI alternativ zusätzlich: --env-file .env
```

Das Image installiert die KI-Erweiterung aus `pyproject.toml` und `uv.lock`. Die alten umfangreichen `requirements*.txt` bleiben als historische Umgebung für die ursprünglichen Daten- und Notebook-Experimente erhalten; sie sind nicht die Installationsquelle für diese Webseite.

## Ursprung

Weiterentwicklung des ursprünglichen [AI-Meme-Generator-Projekts von Coding with Lewis](https://www.youtube.com/watch?v=5GfgrYz9z9A), mit RAG und verschiedenen Modellen. Die damaligen Beispiele sind unter `docs/1.png` und `docs/2.png` erhalten. Der externe Streamlit-Demolink des ursprünglichen Projekts wird durch lokale Änderungen nicht aktualisiert.
