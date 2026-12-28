"""Prüfungen am Erscheinungsbild im Browser."""

import re

import pytest

from conftest import SITE

MIN_KONTRAST = 4.5

PASST_IN_DIE_BREITE = "document.documentElement.scrollWidth <= window.innerWidth"

# Schrift- und Grundfarbe jedes Elements mit eigenem Text; als Grund zählt der
# nächste Vorfahre mit deckender Hintergrundfarbe.
TEXTFARBEN = """() => {
  const grund = (e) => {
    for (; e; e = e.parentElement) {
      const farbe = getComputedStyle(e).backgroundColor;
      if (farbe !== 'transparent' && farbe !== 'rgba(0, 0, 0, 0)') return farbe;
    }
    return 'rgb(255, 255, 255)';
  };
  return [...document.body.querySelectorAll('*')]
    .filter((e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()))
    .map((e) => ({text: e.textContent.trim().slice(0, 40),
                  schrift: getComputedStyle(e).color, grund: grund(e)}));
}"""

# Berechneter Wert einer Farbvariablen von :root.
FARBVARIABLE = """(name) => {
  const probe = document.body.appendChild(document.createElement('i'));
  probe.style.color = `var(${name})`;
  const farbe = getComputedStyle(probe).color;
  probe.remove();
  return farbe;
}"""


def leuchtdichte(farbe: str) -> float:
    """Relative Leuchtdichte nach WCAG 2.1 aus "rgb(r, g, b)"."""
    treffer = re.fullmatch(r"rgb\((\d+), (\d+), (\d+)\)", farbe)
    assert treffer, f"keine deckende rgb-Farbe: {farbe}"
    anteile = [int(wert) / 255 for wert in treffer.groups()]
    r, g, b = [a / 12.92 if a <= 0.04045 else ((a + 0.055) / 1.055) ** 2.4 for a in anteile]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def kontrast(eine: str, andere: str) -> float:
    hell, dunkel = sorted((leuchtdichte(eine), leuchtdichte(andere)), reverse=True)
    return (hell + 0.05) / (dunkel + 0.05)


def farbe(page, auswahl: str, eigenschaft: str) -> str:
    return page.locator(auswahl).first.evaluate("(e, name) => getComputedStyle(e)[name]", eigenschaft)


def test_kontrastformel():
    assert kontrast("rgb(0, 0, 0)", "rgb(255, 255, 255)") == pytest.approx(21)
    assert kontrast("rgb(119, 119, 119)", "rgb(255, 255, 255)") == pytest.approx(4.48, abs=0.01)


@pytest.mark.parametrize("breite", [320, 390, 768, 899, 900, 1280])
def test_kein_seitliches_scrollen(seite, breite):
    assert seite(breite, 844).evaluate(PASST_IN_DIE_BREITE)


GROSSE_SCHRIFT = "html { font-size: 200% !important; }"

# Alles, was seitlich aus dem Fenster ragt: jede Textzeile (Absätze, Überschriften,
# Links) und der Kasten jedes Knopfs. Findet auch, was overflow: clip verdeckt.
ABGESCHNITTEN = """() => {
  const funde = [];
  const pruefe = (name, kaesten) => {
    for (const k of kaesten) {
      if (k.left < -0.5 || k.right > window.innerWidth + 0.5) funde.push([name, k.left, k.right]);
    }
  };
  for (const e of document.body.querySelectorAll('*')) {
    const name = `${e.tagName} ${e.textContent.trim().slice(0, 30)}`;
    if (e.matches('.knopf')) pruefe(name, e.getClientRects());
    for (const knoten of e.childNodes) {
      if (knoten.nodeType !== 3 || !knoten.data.trim()) continue;
      const bereich = document.createRange();
      bereich.selectNodeContents(knoten);
      pruefe(name, bereich.getClientRects());
    }
  }
  return funde;
}"""

# Linke und rechte Kante jeder Textzeile. Gemessen werden die Zeilen selbst, nicht
# der Kasten: Zu lange Wörter ragen über ihn hinaus.
ZEILENKANTEN = """(e) => {
  const bereich = document.createRange();
  bereich.selectNodeContents(e);
  return [...bereich.getClientRects()].map((r) => [r.left, r.right]);
}"""


@pytest.mark.parametrize("breite", [320, 900, 1280, 1920])
def test_kein_seitliches_scrollen_grosse_schrift(seite, breite):
    page = seite(breite, 700)
    page.add_style_tag(content=GROSSE_SCHRIFT)
    assert page.evaluate(PASST_IN_DIE_BREITE)
    assert page.evaluate(ABGESCHNITTEN) == []
    for titel in page.locator("h1, h2").all():
        # Rechts begrenzt der Rand des Fensters oder das, was daneben steht.
        grenze = titel.evaluate("""(e) => {
          const nachbar = e.matches('h1') ? document.querySelector('.einstieg .bild') : e.nextElementSibling;
          const [ich, er] = [e, nachbar].map((x) => x.getBoundingClientRect());
          return er.left > ich.left + 1 ? er.left : window.innerWidth;
        }""")
        zeilen = titel.evaluate(ZEILENKANTEN)
        assert zeilen and all(links >= 0 and rechts <= grenze for links, rechts in zeilen), (
            titel.inner_text(), zeilen, grenze)


@pytest.mark.parametrize("breite", [320, 390, 900])
def test_ueberschriften_groesser_als_text(seite, breite):
    page = seite(breite, 700)
    page.add_style_tag(content=GROSSE_SCHRIFT)
    text = page.locator("#goldhamster p").evaluate("e => parseFloat(getComputedStyle(e).fontSize)")
    for titel in page.locator("h1, h2").all():
        assert titel.evaluate("e => parseFloat(getComputedStyle(e).fontSize)") > text


@pytest.mark.parametrize("breite, hoehe", [(667, 375), (844, 390), (932, 430)])
def test_fotos_passen_ins_querformat(seite, breite, hoehe):
    page = seite(breite, hoehe)
    assert page.evaluate(PASST_IN_DIE_BREITE)
    hoehen = page.locator("a.bild img").evaluate_all("b => b.map((e) => e.getBoundingClientRect().height)")
    assert len(hoehen) == 5 and all(100 < h <= hoehe for h in hoehen), hoehen


# Lage aller Abschnitte und Fotos sowie die Höhe der Seite.
LAGE = """() => [document.documentElement.scrollHeight,
  ...[...document.querySelectorAll('section, a.bild, a.bild img, footer')].flatMap((e) => {
    const k = e.getBoundingClientRect();
    return [k.left, k.top, k.width, k.height];
  })].map(Math.round)"""


@pytest.mark.parametrize("breite, hoehe", [(390, 844), (844, 390), (1280, 800)])
def test_nichts_springt_beim_laden_der_bilder(browser, breite, hoehe):
    """Solange die Bilder unterwegs sind, steht schon alles an seinem Platz."""
    kontext = browser.new_context(viewport={"width": breite, "height": hoehe})
    try:
        page = kontext.new_page()
        angehalten = []
        halten = True
        page.route("**/img/**", lambda anfrage: angehalten.append(anfrage) if halten else anfrage.continue_())
        page.goto((SITE / "index.html").as_uri(), wait_until="domcontentloaded")
        page.evaluate("document.fonts.ready.then(() => true)")
        assert page.evaluate("[...document.images].every((b) => b.naturalWidth === 0)")
        vorher = page.evaluate(LAGE)
        halten = False
        for anfrage in angehalten:
            anfrage.continue_()
        page.evaluate("""() => Promise.all([...document.images].map((bild) => {
          bild.loading = 'eager';
          return bild.decode();
        }))""")
        assert page.evaluate("[...document.images].every((b) => b.naturalWidth > 0)")
        assert page.evaluate(LAGE) == vorher
    finally:
        kontext.close()


def test_einstieg_ohne_scrollen(seite):
    masse = seite(390, 844).evaluate("""() => {
      const h1 = document.querySelector('h1');
      const satz = document.createRange();
      satz.selectNodeContents(h1.nextElementSibling);
      return {bild: document.querySelector('.einstieg img').getBoundingClientRect().top,
              h1: h1.getBoundingClientRect().bottom,
              satz: satz.getClientRects()[0].bottom};
    }""")
    assert all(0 <= wert < 844 for wert in masse.values()), masse


@pytest.mark.parametrize("abschnitt", ["#goldhamster", "#wal"])
def test_streifen_wischbar(seite, abschnitt):
    page = seite(390, 844)
    streifen = page.locator(f"{abschnitt} .streifen")
    assert streifen.evaluate("e => e.scrollWidth > e.clientWidth")
    assert streifen.evaluate("e => getComputedStyle(e).scrollSnapType").startswith("x")
    # Das zweite Foto ragt herein: Es beginnt im Bild und endet außerhalb.
    zweites = streifen.locator("a.bild").nth(1).bounding_box()
    assert zweites["x"] <= 390 - 24, zweites
    assert zweites["x"] + zweites["width"] > 390, zweites
    assert streifen.evaluate("e => { e.scrollLeft = 9999; return e.scrollLeft; }") > 0
    assert page.evaluate(PASST_IN_DIE_BREITE)


@pytest.mark.parametrize("schema", ["light", "dark"])
def test_knopf_gross_genug(seite, schema):
    page = seite(390, 844, color_scheme=schema)
    assert page.locator("a.knopf").bounding_box()["height"] >= 44
    for auswahl in ("a.knopf", "a.knopf .hinweis"):
        wert = kontrast(farbe(page, auswahl, "color"), farbe(page, "a.knopf", "backgroundColor"))
        assert wert >= MIN_KONTRAST, f"{auswahl}: {wert:.2f}"


@pytest.mark.parametrize("schema", ["light", "dark"])
def test_kontrast(seite, schema):
    page = seite(390, 844, color_scheme=schema)
    grund = farbe(page, "body", "backgroundColor")
    werte = {
        "Fließtext": kontrast(farbe(page, "#goldhamster p", "color"), grund),
        "gedämpft": kontrast(page.evaluate(FARBVARIABLE, "--gedaempft"), grund),
        "Link": kontrast(farbe(page, "footer a", "color"), grund),
    }
    # Dazu jeder Text auf dem Grund, auf dem er wirklich steht.
    for fund in page.evaluate(TEXTFARBEN):
        werte[fund["text"]] = kontrast(fund["schrift"], fund["grund"])
    zu_schwach = {name: round(wert, 2) for name, wert in werte.items() if wert < MIN_KONTRAST}
    assert not zu_schwach, zu_schwach


def test_dunkles_erscheinungsbild(seite):
    hell = farbe(seite(390, 844, color_scheme="light"), "body", "backgroundColor")
    dunkel = farbe(seite(390, 844, color_scheme="dark"), "body", "backgroundColor")
    assert leuchtdichte(hell) > 0.5 > 0.1 > leuchtdichte(dunkel)


def test_schrift_geladen(seite):
    assert seite(390, 844).evaluate(
        "document.fonts.size > 0 && [...document.fonts].some((s) => s.status === 'loaded')"
    )


# --- Großansicht und Bewegung -------------------------------------------------

# Deckkraft eines Elements einschließlich der Deckkraft aller Vorfahren.
SICHTBARKEIT = """(e) => {
  let wert = 1;
  for (; e; e = e.parentElement) {
    const stil = getComputedStyle(e);
    if (stil.visibility === 'hidden' || stil.display === 'none') return 0;
    wert *= Number(stil.opacity);
  }
  return wert;
}"""

# Alle Elemente mit CSS-Animation, aus den berechneten Werten: Das hängt nicht davon
# ab, ob die Animation beim Messen noch läuft.
EINBLENDUNGEN = """() => [...document.querySelectorAll('*')]
  .map((e) => [e, getComputedStyle(e)])
  .filter(([, stil]) => stil.animationName !== 'none')
  .map(([e, stil]) => {
    const [name, start, dauer] = [stil.animationName, stil.animationDelay, stil.animationDuration];
    // Neu starten und im selben Zug die Keyframes lesen.
    e.style.animation = 'none';
    e.getAnimations();
    e.style.animation = '';
    const eigenschaften = e.getAnimations()
      .filter((a) => a.animationName === name)
      .flatMap((a) => a.effect.getKeyframes().flatMap(Object.keys))
      .filter((k) => !['offset', 'computedOffset', 'easing', 'composite'].includes(k));
    return {einstieg: !!e.closest('.einstieg'), start: parseFloat(start) * 1000,
            dauer: parseFloat(dauer) * 1000, eigenschaften: [...new Set(eigenschaften)].sort()};
  })"""

# Klickt und meldet im selben Zug, damit kein Übergang schon vorbei ist, die
# ausgelösten Übergänge der Großansicht als {Eigenschaft: Dauer in ms}.
KLICK_UEBERGAENGE = """(auswahl) => {
  document.querySelector(auswahl).click();
  return Object.fromEntries(
    document.querySelector('dialog.gross').getAnimations({subtree: true})
      .map((a) => [a.transitionProperty, a.effect.getTiming().duration]));
}"""

# Wartet, bis alle Übergänge und Animationen zu Ende sind.
RUHE = """() => Promise.allSettled(document.getAnimations().map((a) => a.finished))
  .then(() => true)"""

DIALOG_OFFEN = "document.querySelector('dialog.gross')?.open === true"
DIALOG_ZU = "document.querySelector('dialog.gross')?.open === false"


def test_ohne_javascript(seite):
    page = seite(390, 844, java_script_enabled=False)
    page.wait_for_timeout(800)  # Einblendung des Einstiegs abwarten
    assert page.locator("main h2").count() == 4
    assert page.locator("a.bild img").count() == 5
    for element in page.locator(".dachzeile, h1, h1 + p, main h2, a.bild img").all():
        assert element.is_visible()
        assert element.evaluate(SICHTBARKEIT) == 1
    for link in page.locator("a.bild").all():
        ziel = link.get_attribute("href")
        assert ziel.endswith(".jpg") and (SITE / ziel).is_file(), ziel
    assert page.locator("dialog").count() == 0


@pytest.mark.parametrize("nummer", [0, 4])
def test_grossansicht_oeffnet_und_schliesst(seite, nummer):
    page = seite(390, 844)
    link = page.locator("a.bild").nth(nummer)
    link.click()
    page.wait_for_function(DIALOG_OFFEN)
    bild = page.locator("dialog.gross img")
    assert bild.get_attribute("alt") == link.locator("img").get_attribute("alt")
    page.keyboard.press("Escape")
    page.wait_for_function(DIALOG_ZU)
    assert link.evaluate("a => document.activeElement === a")


def oeffne_gross(page):
    page.locator("a.bild").first.click()
    page.wait_for_function(DIALOG_OFFEN)
    page.wait_for_function("document.querySelector('dialog.gross img').complete")
    page.evaluate(RUHE)


@pytest.mark.parametrize("breite, hoehe", [(390, 844), (844, 390), (1280, 800)])
def test_grossansicht_passt_ins_fenster(seite, breite, hoehe):
    page = seite(breite, hoehe)
    oeffne_gross(page)
    bild = page.locator("dialog.gross img").bounding_box()
    knopf = page.get_by_role("button", name="Schließen").bounding_box()
    assert knopf["width"] >= 44 and knopf["height"] >= 44
    assert bild["x"] >= 0 and bild["x"] + bild["width"] <= breite
    assert bild["y"] >= knopf["y"] + knopf["height"] and bild["y"] + bild["height"] <= hoehe
    assert bild["width"] > 100


@pytest.mark.parametrize("weg", ["daneben", "knopf"])
def test_grossansicht_schliesst_durch_antippen(seite, weg):
    page = seite(390, 844)
    oeffne_gross(page)
    page.locator("dialog.gross img").click()
    page.evaluate(RUHE)
    assert page.evaluate(DIALOG_OFFEN), "Tippen auf das Foto darf nicht schließen"
    if weg == "daneben":
        page.mouse.click(10, 830)
    else:
        page.get_by_role("button", name="Schließen").click()
    page.wait_for_function(DIALOG_ZU)
    assert page.locator("a.bild").first.evaluate("a => document.activeElement === a")


def test_grossansicht_verschiebt_die_seite_nicht(seite):
    page = seite(1280, 800)
    link = page.locator("#goldhamster a.bild").first
    link.scroll_into_view_if_needed()
    lage = "[scrollY, document.querySelector('#goldhamster h2').getBoundingClientRect().left]"
    vorher = page.evaluate(lage)
    link.click()
    page.wait_for_function(DIALOG_OFFEN)
    assert page.evaluate("getComputedStyle(document.documentElement).overflow") == "hidden"
    page.mouse.wheel(0, 600)
    page.wait_for_timeout(200)
    assert page.evaluate(lage) == vorher
    page.keyboard.press("Escape")
    page.wait_for_function(DIALOG_ZU)
    assert page.evaluate("getComputedStyle(document.documentElement).overflow") != "hidden"
    assert page.evaluate(lage) == vorher


def test_grossansicht_mit_zusatztaste_bleibt_link(seite):
    page = seite(1280, 800)
    page.locator("a.bild").first.click(modifiers=["Control"])
    page.wait_for_timeout(100)
    assert not page.evaluate(DIALOG_OFFEN)


@pytest.mark.parametrize("bewegung, eigenschaften", [
    ("no-preference", {"opacity", "transform"}),
    ("reduce", {"opacity"}),
])
def test_grossansicht_dauer(seite, bewegung, eigenschaften):
    page = seite(390, 844, reduced_motion=bewegung)
    assert page.evaluate(KLICK_UEBERGAENGE, "a.bild") == dict.fromkeys(eigenschaften, 300)
    page.evaluate(RUHE)
    assert page.evaluate(KLICK_UEBERGAENGE, "dialog.gross button") == dict.fromkeys(eigenschaften, 180)
    page.wait_for_function(DIALOG_ZU)


def test_nur_transform_und_opacity_bewegen_sich(seite):
    page = seite(390, 844)
    eigenschaften = page.evaluate("""() => [...document.querySelectorAll('body *')]
      .map((e) => getComputedStyle(e))
      .filter((s) => s.transitionDuration.split(', ').some((d) => parseFloat(d) > 0))
      .flatMap((s) => s.transitionProperty.split(', '))""")
    assert eigenschaften and set(eigenschaften) <= {"transform", "opacity"}, eigenschaften


def test_weniger_bewegung(seite):
    page = seite(390, 844, reduced_motion="reduce")
    assert page.evaluate(EINBLENDUNGEN) == []
    assert "transform" not in page.evaluate(KLICK_UEBERGAENGE, "a.bild")
    page.wait_for_function(DIALOG_OFFEN)


def test_einblendung_nur_im_einstieg(seite):
    page = seite(390, 844)
    page.evaluate(RUHE)  # auch nach dem Ende muss die Messung stimmen
    funde = page.evaluate(EINBLENDUNGEN)
    assert all(f["einstieg"] for f in funde), funde
    assert sorted(f["start"] for f in funde) == [0, 50, 100], funde
    assert all(400 <= f["dauer"] <= 500 for f in funde), funde
    assert all(f["eigenschaften"] == ["opacity", "transform"] for f in funde), funde


@pytest.mark.parametrize("abschnitt", ["#goldhamster", "#wal"])
def test_fokus_holt_bild_in_den_streifen(seite, abschnitt):
    page = seite(390, 844)
    links = page.locator(f"{abschnitt} a.bild")
    links.first.focus()
    page.keyboard.press("Tab")
    assert links.nth(1).evaluate("a => document.activeElement === a")
    page.wait_for_timeout(600)
    kasten = links.nth(1).bounding_box()
    assert kasten["x"] >= 0 and kasten["x"] + kasten["width"] <= 390.5, kasten


@pytest.mark.parametrize("breite", [390, 800, 1000, 1280])
def test_sizes_passt_zur_breite(seite, breite):
    """Bei srcset mit w-Angaben ist naturalWidth die Breite, die sizes verspricht."""
    page = seite(breite, 844)
    masse = page.evaluate("""() => Promise.all([...document.querySelectorAll('a.bild img')]
      .map(async (bild) => {
        bild.loading = 'eager';
        await bild.decode();
        return [bild.naturalWidth, bild.getBoundingClientRect().width];
      }))""")
    for versprochen, gezeigt in masse:
        assert gezeigt - 2 <= versprochen <= gezeigt * 1.1, masse


def test_nur_eigene_anfragen_und_kein_speicher(browser):
    kontext = browser.new_context(viewport={"width": 390, "height": 844})
    try:
        page = kontext.new_page()
        anfragen = []
        page.on("request", lambda anfrage: anfragen.append(anfrage.url))
        page.goto((SITE / "index.html").as_uri(), wait_until="load")
        page.locator("a.bild").first.click()
        page.wait_for_function("document.querySelector('dialog.gross img')?.complete")
        erlaubt = SITE.as_uri() + "/"
        assert anfragen and all(a.startswith(erlaubt) for a in anfragen), anfragen
        # Unter file:// kann der Speicher gesperrt sein; dann liegt auch nichts darin.
        assert page.evaluate("""() => {
          const anzahl = (name) => { try { return window[name].length; } catch { return 0; } };
          return [document.cookie, anzahl('localStorage'), anzahl('sessionStorage')];
        }""") == ["", 0, 0]
    finally:
        kontext.close()
