"""Prüfungen an den Dateien unter site/."""

import html
import re
import unicodedata
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

import pytest
from PIL import Image

from conftest import SITE, WURZEL, lies, seiten, status

# Attribute, über die der Browser von sich aus etwas lädt oder sendet.
LADE_ATTRIBUTE = {"src", "srcset", "href", "xlink:href", "poster", "data", "action", "formaction", "background"}

# url(...) und @import "..." in CSS
CSS_ADRESSE = re.compile(r"""(?:url\(|@import)\s*["']?\s*([^"')\s;]+)""", re.IGNORECASE)

MAX_ERSTE_LADUNG = 1_000_000

BILDNAMEN = ("hamster-seite", "hamster-garten", "hamster-portrait", "wal-ensemble", "wal-fluke")
BILDFORMATE = ("avif", "webp", "jpg")
MAX_AVIF = {960: 180_000, 1440: 350_000}
BILDENDUNGEN = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".tif", ".tiff", ".heic"}


class Elemente(HTMLParser):
    """Sammelt alle Elemente einer Seite und den Inhalt ihrer <style>-Blöcke."""

    def __init__(self, text: str):
        super().__init__()
        self.elemente: list[tuple[str, dict[str, str]]] = []
        self.css = ""
        self._in_style = False
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.elemente.append((tag, {name: wert or "" for name, wert in attrs}))
        self._in_style = tag == "style"

    def handle_endtag(self, tag):
        self._in_style = False

    def handle_data(self, data):
        if self._in_style:
            self.css += data


def ist_fremd(adresse: str) -> bool:
    return adresse.strip().lower().startswith(("http://", "https://", "//"))


def fremde_in_css(css: str) -> list[str]:
    return [adresse for adresse in CSS_ADRESSE.findall(css) if ist_fremd(adresse)]


def fremde_in_html(text: str) -> list[str]:
    seite = Elemente(text)
    funde = fremde_in_css(seite.css)
    for tag, attribute in seite.elemente:
        for name, wert in attribute.items():
            if name == "style":
                funde += fremde_in_css(wert)
            elif name in LADE_ATTRIBUTE and not (tag == "a" and name == "href"):
                adressen = wert.split(",") if name == "srcset" else [wert]
                funde += [a.strip() for a in adressen if ist_fremd(a)]
    return funde


def test_keine_fremden_quellen():
    assert seiten(), "keine HTML-Seite unter site/"
    funde = []
    for pfad in sorted(SITE.rglob("*.html")):
        funde += [f"{pfad.relative_to(SITE)}: {a}" for a in fremde_in_html(lies(pfad))]
    for pfad in sorted(SITE.rglob("*.css")):
        funde += [f"{pfad.relative_to(SITE)}: {a}" for a in fremde_in_css(lies(pfad))]
    assert not funde, funde


def test_namen_richtig_geschrieben():
    falsch = ("vinzenz", "förster")
    funde = []
    for pfad in sorted(SITE.rglob("*")):
        inhalt = pfad.read_bytes().decode("utf-8", errors="ignore") if pfad.is_file() else ""
        # Auch Dateinamen und Schreibweisen wie F&ouml;rster erfassen.
        text = f"{pfad.relative_to(SITE)}\n{html.unescape(inhalt)}"
        text = unicodedata.normalize("NFC", text).lower()
        funde += [f"{pfad.relative_to(SITE)}: {wort}" for wort in falsch if wort in text]
    assert not funde, funde


def test_status_gueltig():
    assert status() in {"vorschau", "live"}


def test_vorschau_oder_live():
    assert seiten(), "keine HTML-Seite unter site/"
    vorschau = status() == "vorschau"
    for pfad in seiten():
        elemente = Elemente(lies(pfad)).elemente
        noindex = any(
            tag == "meta"
            and a.get("name", "").lower() == "robots"
            and "noindex" in a.get("content", "").lower()
            for tag, a in elemente
        )
        hinweis = any("vorschau" in a.get("class", "").split() for _, a in elemente)
        assert noindex == vorschau, f"{pfad.name}: noindex={noindex} bei STATUS={status()}"
        assert hinweis == vorschau, f"{pfad.name}: .vorschau={hinweis} bei STATUS={status()}"
    if not vorschau:
        offen = [
            str(p.relative_to(SITE))
            for p in SITE.rglob("*")
            if p.suffix in {".html", ".css", ".js", ".txt", ".svg"} and "[[" in lies(p)
        ]
        assert not offen, f"Platzhalter in: {offen}"


def groesse(pfad: Path) -> int:
    """Bytes der Datei; was es noch nicht gibt, zählt 0."""
    return pfad.stat().st_size if pfad.is_file() else 0


def groesstes_avif(src: str) -> Path:
    """Zum src eines Bildes die größte vorhandene AVIF-Fassung; sonst die Datei selbst."""
    pfad = SITE / src.split("?")[0].split("#")[0].lstrip("/")
    name, treffer = re.subn(r"-\d+\.(avif|webp|jpe?g)$", "", pfad.name)
    if not treffer:
        return pfad
    muster = re.compile(re.escape(name) + r"-\d+\.avif")
    fassungen = [p for p in pfad.parent.glob("*.avif") if muster.fullmatch(p.name)]
    # Ohne AVIF zählt das Bild 0, wie jede fehlende Datei.
    return max(fassungen, key=groesse, default=pfad.with_name(f"{name}.avif"))


def test_erste_ladung():
    index = SITE / "index.html"
    dateien = [index, SITE / "css" / "site.css", SITE / "js" / "site.js", SITE / "favicon.svg"]
    dateien += sorted((SITE / "fonts").rglob("*"))
    dateien += [
        groesstes_avif(a.get("src", ""))
        for tag, a in Elemente(lies(index)).elemente
        if tag == "img" and a.get("loading", "").lower() != "lazy"
    ]
    summe = sum(groesse(p) for p in dateien)
    assert summe <= MAX_ERSTE_LADUNG, f"erste Ladung: {summe} Bytes"


def test_bildgroessen_vollstaendig():
    ordner = SITE / "img"
    fehlt = [
        f"{name}-{breite}.{endung}"
        for name in BILDNAMEN
        for breite in (480, 960)
        for endung in BILDFORMATE
        if not (ordner / f"{name}-{breite}.{endung}").is_file()
    ]
    assert not fehlt, f"fehlt: {fehlt}"
    for pfad in sorted(ordner.iterdir()):
        breite = int(pfad.stem.rsplit("-", 1)[1])
        with Image.open(pfad) as bild:
            assert bild.width <= breite, f"{pfad.name}: {bild.width} px breit"
        if pfad.suffix == ".avif" and breite > 480:
            # Schmalere Originale (z. B. 1280 px) fallen unter die 1440er-Grenze.
            grenze = MAX_AVIF[960] if breite <= 960 else MAX_AVIF[1440]
            assert groesse(pfad) <= grenze, f"{pfad.name}: {groesse(pfad)} Bytes"


def test_keine_metadaten_in_bildern():
    bilder = [
        p
        for ordner in (WURZEL / "quellen", SITE / "img")
        for p in sorted(ordner.rglob("*"))
        if p.suffix.lower() in BILDENDUNGEN
    ]
    assert bilder, "keine Bilder unter quellen/ oder site/img/"
    funde = []
    for pfad in bilder:
        with Image.open(pfad) as bild:
            # EXIF (samt GPS), XMP, IPTC, Kommentare und eingebettete Farbprofile.
            reste = [k for k in ("exif", "xmp", "photoshop", "comment", "icc_profile") if bild.info.get(k)]
            if bild.getexif():
                reste.append("EXIF-Einträge")
        roh = pfad.read_bytes()
        reste += [m.decode("ascii", "replace") for m in (b"Exif\0\0", b"http://ns.adobe.com/", b"<x:xmpmeta") if m in roh]
        if reste:
            funde.append(f"{pfad.relative_to(WURZEL)}: {reste}")
    assert not funde, funde


# --- Startseite -------------------------------------------------------------

TITEL = "Goldhamster und Weißer Wal – Irmin David Vincenz"
BESCHREIBUNG = "Zwei Skulpturen von Irmin David Vincenz im Garten am Augustaplatz 5 in Berlin-Lichterfelde."
UEBERSCHRIFT = "Du stehst vor dem Goldhamster."

# Der gesamte sichtbare Text der Seite in Lesereihenfolge: nichts fehlt, nichts kommt hinzu.
SICHTBARER_TEXT = (
    "Zum Inhalt",
    "Vorschau – diese Seite ist noch nicht veröffentlicht.",
    "Irmin David Vincenz",
    "Augustaplatz 5 · Berlin-Lichterfelde",
    UEBERSCHRIFT,
    "Eine Skulptur von Irmin David Vincenz aus Essen. Im Garten dahinter taucht sein Weißer Wal ab.",
    "Goldhamster",
    "Aufrecht, die Vorderpfoten vor der Brust, die Ohren aufgestellt: So steht ein Hamster, wenn er "
    "lauscht. Dieser überragt den Gartenzaun und schaut auf die Straße. Seine Oberfläche ist goldgelb "
    "gefasst, mit dunkleren, wolkigen Stellen.",
    "Der Weiße Wal",
    "Aus dem Rasen ragt eine weiße Schwanzflosse. Ein Stück davor wölbt sich ein weißer Rücken aus dem "
    "Gras. Der Rest des Wals liegt dort, wo man ihn sich denkt.",
    "Der Künstler",
    "Irmin David Vincenz ist Bildhauer und lebt in Essen.",
    "Zur Homepage von Irmin David Vincenz (öffnet in neuem Tab)",
    "Der Ort",
    "Die Skulpturen stehen in einem Privatgarten am Augustaplatz 5, 12203 Berlin-Lichterfelde. "
    "Bitte schau vom Gehweg aus.",
    "Impressum",
    "Datenschutz",
)

# Bilder je Abschnitt; "einstieg" ist der Abschnitt mit der h1.
BILDZUORDNUNG = {
    "einstieg": ["hamster-seite"],
    "goldhamster": ["hamster-garten", "hamster-portrait"],
    "wal": ["wal-ensemble", "wal-fluke"],
}
LEERE_ELEMENTE = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Baum(HTMLParser):
    """Liest eine Seite als Elementbaum ein."""

    def __init__(self, text: str):
        super().__init__()
        self._bauer = ET.TreeBuilder()
        self.feed(text)
        self.close()
        self.wurzel = self._bauer.close()

    def handle_starttag(self, tag, attrs):
        self._bauer.start(tag, {name: wert or "" for name, wert in attrs})
        if tag in LEERE_ELEMENTE:
            self._bauer.end(tag)

    def handle_endtag(self, tag):
        if tag not in LEERE_ELEMENTE:
            self._bauer.end(tag)

    def handle_data(self, data):
        self._bauer.data(data)


def baum(pfad: Path = SITE / "index.html") -> ET.Element:
    return Baum(lies(pfad)).wurzel


def text_von(element: ET.Element) -> str:
    """Text eines Elements mit vereinheitlichten Leerräumen (Entities sind schon aufgelöst)."""
    return " ".join("".join(element.itertext()).split())


def mit_klasse(wurzel: ET.Element, tag: str, klasse: str) -> list[ET.Element]:
    return [e for e in wurzel.iter(tag) if klasse in e.get("class", "").split()]


def test_abschnitte_vorhanden():
    seite = baum()
    assert len(list(seite.iter("h1"))) == 1
    ids = [e.get("id") for e in seite.iter() if e.get("id") in {"goldhamster", "wal", "kuenstler", "ort"}]
    assert ids == ["goldhamster", "wal", "kuenstler", "ort"]


def test_abschnitte_beschriftet():
    abschnitte = list(baum().iter("section"))
    assert len(abschnitte) == 5
    for abschnitt in abschnitte:
        ziel = abschnitt.get("aria-labelledby")
        koepfe = [e for e in abschnitt.iter() if e.tag in {"h1", "h2"} and e.get("id") == ziel]
        assert ziel and len(koepfe) == 1, abschnitt.attrib


def test_sprunglink():
    seite = baum()
    erster = next(seite.find("body").iter("a"))
    assert text_von(erster) == "Zum Inhalt"
    assert erster.get("href") == "#" + next(seite.iter("main")).get("id", "")


def test_bilder_haben_alt_und_masse():
    bilder = list(baum().iter("img"))
    assert len(bilder) == 5
    for bild in bilder:
        assert bild.get("alt", "").strip(), bild.attrib
        with Image.open(SITE / bild.get("src")) as datei:
            breite, hoehe = int(bild.get("width")), int(bild.get("height"))
            assert abs(breite / hoehe - datei.width / datei.height) < 0.01, bild.attrib
    bevorzugt = [b for b in bilder if b.get("fetchpriority") == "high"]
    assert len(bevorzugt) == 1 and bevorzugt[0].get("loading") != "lazy"
    assert all(b.get("loading") == "lazy" for b in bilder if b is not bevorzugt[0])


def test_bildzuordnung_und_formate():
    abschnitte = {s.get("id", "einstieg"): s for s in baum().iter("section")}
    for abschnitt_id, namen in BILDZUORDNUNG.items():
        links = mit_klasse(abschnitte[abschnitt_id], "a", "bild")
        assert len(links) == len(namen), abschnitt_id
        for link, name in zip(links, namen):
            breiten = sorted(int(p.stem.rsplit("-", 1)[1]) for p in (SITE / "img").glob(f"{name}-*.jpg"))
            assert link.get("href") == f"img/{name}-{breiten[-1]}.jpg"
            teile = list(link.find("picture"))
            assert [(t.tag, t.get("type")) for t in teile] == [
                ("source", "image/avif"), ("source", "image/webp"), ("img", None)]
            for teil, endung in zip(teile, BILDFORMATE):
                assert teil.get("srcset") == ", ".join(f"img/{name}-{b}.{endung} {b}w" for b in breiten)
                assert teil.get("sizes"), name
            assert teile[-1].get("src") in {f"img/{name}-{b}.jpg" for b in breiten}


def test_bildstreifen():
    seite = baum()
    streifen = mit_klasse(seite, "div", "streifen")
    assert [len(mit_klasse(s, "a", "bild")) for s in streifen] == [2, 2]
    for abschnitt in seite.iter("section"):
        erwartet = 1 if abschnitt.get("id") in {"goldhamster", "wal"} else 0
        assert len(mit_klasse(abschnitt, "div", "streifen")) == erwartet


def test_kuenstler_link():
    knoepfe = mit_klasse(baum(), "a", "knopf")
    assert len(knoepfe) == 1
    knopf = knoepfe[0]
    assert knopf.get("href") == "http://www.irmin-vincenz.de/"
    assert knopf.get("target") == "_blank"
    assert "noopener" in knopf.get("rel", "").split()
    hinweise = mit_klasse(knopf, "span", "hinweis")
    assert [text_von(h) for h in hinweise] == ["(öffnet in neuem Tab)"]


def test_rechtslinks_auf_jeder_seite():
    for pfad in seiten():
        ziele = {a.get("href", "").lstrip("/") for f in baum(pfad).iter("footer") for a in f.iter("a")}
        assert {"impressum.html", "datenschutz.html"} <= ziele, pfad.name


def test_wortlaut():
    seite = baum()
    assert text_von(next(seite.iter("title"))) == TITEL
    beschreibungen = [m.get("content") for m in seite.iter("meta") if m.get("name") == "description"]
    assert beschreibungen == [BESCHREIBUNG]
    assert text_von(next(seite.iter("h1"))) == UEBERSCHRIFT
    # Der Vorschau-Hinweis steht nur auf der Seite, solange STATUS "vorschau" ist.
    erwartet = [t for t in SICHTBARER_TEXT if status() == "vorschau" or not t.startswith("Vorschau –")]
    assert text_von(seite.find("body")) == " ".join(erwartet)


def test_fotolinks_sagen_was_passiert():
    links = mit_klasse(baum(), "a", "bild")
    assert len(links) == 5
    for link in links:
        assert link.get("aria-label") == f"Foto vergrößern: {next(link.iter('img')).get('alt')}"


def test_skript_ohne_netz_und_speicher():
    text = lies(SITE / "js" / "site.js")
    verboten = ("http://", "https://", "localStorage", "sessionStorage", "document.cookie",
                "fetch(", "XMLHttpRequest", "sendBeacon")
    funde = [wort for wort in verboten if wort in text]
    assert not funde, funde


# --- Rechtsseiten, Fehlerseite, robots.txt ----------------------------------


def test_impressum_angaben():
    text = text_von(baum(SITE / "impressum.html").find("body"))
    for angabe in (
        "Angaben gemäß § 5 DDG",
        "Andreas Foerster",
        "Augustaplatz 5",
        "12203 Berlin",
        "Kontakt: E-Mail",
        "Verantwortlich für den Inhalt nach § 18 Abs. 2 MStV: Andreas Foerster, Anschrift wie oben",
        "Skulpturen: © Irmin David Vincenz. Fotografien: © Andreas Foerster.",
    ):
        assert angabe in text, angabe


def test_datenschutz_nennt_hoster():
    # Weiche Trennstellen (&shy;) zählen nicht zum Wortlaut.
    text = text_von(baum(SITE / "datenschutz.html").find("body")).replace("\u00ad", "")
    for angabe in (
        "GitHub, Inc.",
        "88 Colin P. Kelly Jr. Street",
        "San Francisco, CA 94107, USA",
        "IP-Adresse",
        "Art. 6 Abs. 1 lit. f",
        "Berliner Beauftragten für Datenschutz und Informationsfreiheit",
    ):
        assert angabe in text, angabe


def test_datenschutz_pflichtangaben():
    seite = baum(SITE / "datenschutz.html")
    text = text_von(seite.find("body")).replace("\u00ad", "")
    for angabe in (
        # keine Cookies, kein Speichern
        "setzt selbst keine Cookies und speichert nichts auf deinem Gerät",
        # Zweck und berechtigtes Interesse
        "zuverlässig und sicher auszuliefern und Angriffe abzuwehren",
        # Drittland
        "in den USA",
        "EU-US Data Privacy Framework",
        "Angemessenheitsbeschluss",
        "Standardvertragsklauseln",
        "GitHub Privacy Statement (docs.github.com)",
        # Speicherdauer
        "speichert selbst keine Zugriffsdaten",
        "Wie lange GitHub Server-Protokolle aufbewahrt, legt GitHub fest",
        # Widerspruchsrecht
        "aus Gründen, die sich aus der besonderen Situation",
        "Art. 21 DSGVO",
        # E-Mail
        "nur zur Beantwortung der Anfrage",
        "gelöscht, sobald die Angelegenheit erledigt ist",
        "Google Ireland Limited, Gordon House, Barrow Street, Dublin 4, Irland",
    ):
        assert angabe in text, angabe
    abschnitte = [text_von(h).replace("\u00ad", "") for h in seite.iter("h2")]
    assert {"Widerspruchsrecht", "Kontakt per E-Mail"} <= set(abschnitte), abschnitte


@pytest.mark.parametrize(
    "name, ueberschrift", [("impressum.html", "Impressum"), ("datenschutz.html", "Datenschutz")]
)
def test_rechtsseite_aufbau(name, ueberschrift):
    seite = baum(SITE / name)
    assert seite.get("lang") == "de"
    assert len(list(seite.iter("h1"))) == 1
    assert text_von(next(seite.iter("h1"))).replace("\u00ad", "") == ueberschrift
    assert text_von(next(seite.iter("title"))) == f"{ueberschrift} – Goldhamster und Weißer Wal"
    kopf = next(seite.iter("header"))
    assert [a.get("href") for a in kopf.iter("a")] == ["index.html"]
    assert "spalte" in next(seite.iter("main")).get("class", "").split()


def test_fehlerseite():                           # deckt Review Focus 5
    seite = Elemente(lies(SITE / "404.html"))
    assert any(tag == "style" for tag, _ in seite.elemente)
    assert not any(tag == "link" and "stylesheet" in a.get("rel", "") for tag, a in seite.elemente)
    assert any(tag == "a" and a.get("href") == "/" for tag, a in seite.elemente)
    text = text_von(baum(SITE / "404.html").find("body"))
    assert "Hier steht nichts." in text
    assert "Die Skulpturen findest du auf der Startseite." in text


@pytest.mark.parametrize("name", ["impressum.html", "datenschutz.html", "404.html"])
def test_kopflink_nennt_sein_ziel(name):
    links = list(next(baum(SITE / name).iter("header")).iter("a"))
    # Der sichtbare Text steht am Anfang des zugänglichen Namens (WCAG 2.5.3).
    assert [(text_von(a), a.get("aria-label")) for a in links] == [
        ("Irmin David Vincenz", "Irmin David Vincenz – zur Startseite")]


@pytest.mark.parametrize("name", ["index.html", "impressum.html", "datenschutz.html"])
def test_inhalt_nimmt_den_fokus_an(name):
    haupt = next(baum(SITE / name).iter("main"))
    assert (haupt.get("id"), haupt.get("tabindex")) == ("inhalt", "-1")


def test_kopfdaten_auf_jeder_seite():
    for pfad in seiten():
        elemente = Elemente(lies(pfad)).elemente
        ansicht = [a.get("content", "") for tag, a in elemente if a.get("name") == "viewport"]
        assert len(ansicht) == 1 and "viewport-fit=cover" in ansicht[0], pfad.name
        assert "user-scalable" not in ansicht[0] and "maximum-scale" not in ansicht[0], pfad.name
        # Die Fehlerseite erscheint unter beliebigen Adressen und verzichtet auf ein Symbol.
        symbole = [a.get("href") for tag, a in elemente if tag == "link" and a.get("rel") == "icon"]
        assert symbole == ([] if pfad.name == "404.html" else ["favicon.svg"]), pfad.name


def test_keine_kommentare_in_den_seiten():
    assert not [p.name for p in seiten() if "<!--" in lies(p)]


def test_robots_passt_zum_status():
    zeilen = [z.strip() for z in lies(SITE / "robots.txt").splitlines()]
    assert "User-agent: *" in zeilen
    assert ("Disallow: /" in zeilen) == (status() == "vorschau")


def verweise(pfad: Path) -> list[str]:
    """Alle href-, src- und srcset-Adressen einer Seite."""
    adressen = []
    for _, attribute in Elemente(lies(pfad)).elemente:
        adressen += [attribute[n] for n in ("href", "src") if n in attribute]
        adressen += [k.split()[0] for k in attribute.get("srcset", "").split(",") if k.strip()]
    return adressen


@pytest.mark.parametrize("name", ["index.html", "impressum.html", "datenschutz.html", "404.html"])
def test_interne_verweise_existieren(name):
    fehlt = []
    for adresse in verweise(SITE / name):
        if adresse.startswith("mailto:") or ist_fremd(adresse):
            continue
        datei, _, anker = adresse.partition("#")
        # Ein reiner #anker zeigt auf die eigene Seite.
        if not datei:
            datei = name
        # Die Fehlerseite erscheint unter beliebigen Adressen: Sie verweist nur absolut.
        elif name == "404.html":
            assert datei.startswith("/"), adresse
            datei = datei.lstrip("/") or "index.html"
        ziel = SITE / datei
        if not ziel.is_file():
            fehlt.append(adresse)
        elif anker and not any(a.get("id") == anker for _, a in Elemente(lies(ziel)).elemente):
            fehlt.append(adresse)
    assert not fehlt, fehlt
