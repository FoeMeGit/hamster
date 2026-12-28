"""Gemeinsame Helfer für alle Prüfungen."""

from pathlib import Path

import pytest
from playwright.sync_api import Error, sync_playwright

WURZEL = Path(__file__).resolve().parent.parent
SITE = WURZEL / "site"
ERSATZ_CHROMIUM = Path("/opt/pw-browsers/chromium")


def status() -> str:
    """Inhalt der Datei STATUS ohne umgebende Leerzeichen."""
    return lies(WURZEL / "STATUS").strip()


def seiten() -> list[Path]:
    """Alle HTML-Seiten direkt unter site/."""
    return sorted(SITE.glob("*.html"))


def lies(pfad: Path) -> str:
    """Textdatei als UTF-8 lesen."""
    return pfad.read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def browser():
    """Ein Chromium für den ganzen Testlauf."""
    with sync_playwright() as p:
        try:
            chromium = p.chromium.launch()
        except Error:
            if not ERSATZ_CHROMIUM.exists():
                raise
            chromium = p.chromium.launch(executable_path=str(ERSATZ_CHROMIUM))
        yield chromium
        chromium.close()


@pytest.fixture
def seite(browser):
    """Öffnet eine Seite aus site/ in der gewünschten Fenstergröße.

    Aufruf: seite(breite, hoehe, datei="index.html", **kontext_optionen) -> Page
    Die Optionen gehen an browser.new_context(), z. B. color_scheme="dark".
    """
    kontexte = []

    def oeffne(breite: int, hoehe: int, datei: str = "index.html", **kontext_optionen):
        kontext = browser.new_context(viewport={"width": breite, "height": hoehe}, **kontext_optionen)
        kontexte.append(kontext)
        page = kontext.new_page()
        page.goto((SITE / datei).as_uri())
        page.evaluate("document.fonts.ready.then(() => true)")
        return page

    yield oeffne
    for kontext in kontexte:
        kontext.close()
