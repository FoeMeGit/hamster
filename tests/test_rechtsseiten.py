"""Impressum, Datenschutz und Fehlerseite im Browser: Breite, Abstände, Tippflächen, Farben."""

import pytest

from test_browser import (ABGESCHNITTEN, FARBVARIABLE, GROSSE_SCHRIFT, MIN_KONTRAST, PASST_IN_DIE_BREITE,
                          TEXTFARBEN, kontrast)

RECHTSSEITEN = ["impressum.html", "datenschutz.html"]
SEITEN = [*RECHTSSEITEN, "404.html"]


@pytest.mark.parametrize("datei", SEITEN)
@pytest.mark.parametrize("breite", [320, 390])
def test_kein_seitliches_scrollen(seite, datei, breite):
    assert seite(breite, 844, datei).evaluate(PASST_IN_DIE_BREITE)


@pytest.mark.parametrize("datei", SEITEN)
@pytest.mark.parametrize("breite", [320, 900])
def test_kein_seitliches_scrollen_grosse_schrift(seite, datei, breite):
    page = seite(breite, 700, datei)
    page.add_style_tag(content=GROSSE_SCHRIFT)
    assert page.evaluate(PASST_IN_DIE_BREITE)
    assert page.evaluate(ABGESCHNITTEN) == []


@pytest.mark.parametrize("datei", RECHTSSEITEN)
@pytest.mark.parametrize("breite", [390, 1280])
def test_abstaende(seite, datei, breite):
    """Eine Überschrift gehört sichtbar zum Text darunter, nicht zu dem darüber."""
    page = seite(breite, 844, datei)
    abstaende = page.locator("main h2").evaluate_all("""(titel) => titel.map((e) => {
      const kasten = (x) => x.getBoundingClientRect();
      return [kasten(e).top - kasten(e.previousElementSibling).bottom,
              kasten(e.nextElementSibling).top - kasten(e).bottom];
    })""")
    assert abstaende and all(oben >= 32 and oben >= 2 * unten > 0 for oben, unten in abstaende), abstaende
    rand = page.locator("main").evaluate(
        "e => [getComputedStyle(e).paddingTop, getComputedStyle(e).paddingBottom].map(parseFloat)")
    assert min(rand) >= 24, rand


@pytest.mark.parametrize("datei", SEITEN)
@pytest.mark.parametrize("schema", ["light", "dark"])
def test_kontrast(seite, datei, schema):
    funde = seite(390, 844, datei, color_scheme=schema).evaluate(TEXTFARBEN)
    assert funde, "kein Text gefunden"
    werte = {f["text"]: kontrast(f["schrift"], f["grund"]) for f in funde}
    zu_schwach = {name: round(wert, 2) for name, wert in werte.items() if wert < MIN_KONTRAST}
    assert not zu_schwach, zu_schwach


@pytest.mark.parametrize("schema", ["light", "dark"])
def test_fehlerseite_hat_die_farben_der_startseite(seite, schema):
    """404.html bringt ihre Farben selbst mit; sie dürfen nicht von site.css abweichen."""
    fehlerseite, startseite = (seite(390, 844, datei, color_scheme=schema) for datei in ("404.html", "index.html"))
    for name in ("--grund", "--text", "--linie", "--akzent", "--fokus"):
        assert fehlerseite.evaluate(FARBVARIABLE, name) == startseite.evaluate(FARBVARIABLE, name), name


@pytest.mark.parametrize("datei, auswahl", [
    ("index.html", "footer a"),
    ("impressum.html", "header a, footer a"),
    ("datenschutz.html", "header a, footer a"),
    ("404.html", "header a, main a, footer a"),
])
def test_tippflaechen(seite, datei, auswahl):
    links = seite(390, 844, datei).locator(auswahl)
    hoehen = links.evaluate_all("a => a.map((e) => [e.textContent, e.getBoundingClientRect().height])")
    assert len(hoehen) >= 2 and all(hoehe >= 44 for _, hoehe in hoehen), hoehen


@pytest.mark.parametrize("datei", ["index.html", *SEITEN])
def test_einzuege_des_geraets(seite, datei):
    """Kein Text liegt unter Kamera, runden Ecken oder Gestenleiste."""
    page = seite(844, 390, datei)
    sitzung = page.context.new_cdp_session(page)
    sitzung.send("Emulation.setSafeAreaInsetsOverride",
                 {"insets": {"top": 59, "right": 59, "bottom": 40, "left": 59}})
    lage = page.evaluate("""() => {
      const texte = [...document.querySelectorAll('p, h1, h2, footer a')].flatMap((e) => {
        const bereich = document.createRange();
        bereich.selectNodeContents(e);
        return [...bereich.getClientRects()];
      });
      const fuss = [...document.querySelectorAll('footer a')].map((e) => e.getBoundingClientRect().bottom);
      return {links: Math.min(...texte.map((k) => k.left)), rechts: Math.max(...texte.map((k) => k.right)),
              oben: Math.min(...texte.map((k) => k.top)),
              unten: document.documentElement.getBoundingClientRect().bottom - Math.max(...fuss),
              sprunglink: document.querySelector('.sprunglink')?.getBoundingClientRect().bottom ?? 0};
    }""")
    assert lage["links"] >= 59 and lage["rechts"] <= 844 - 59, lage
    assert lage["oben"] >= 59 and lage["unten"] >= 40, lage
    assert lage["sprunglink"] <= 0, lage
