"""Großansicht: Größe, Verschieben, Nachladen, Fokus. Die Seite bleibt, wo sie war."""

import pytest

from test_browser import RUHE

DIALOG_OFFEN = "document.querySelector('dialog.gross')?.open === true"
DIALOG_ZU = "document.querySelector('dialog.gross')?.open === false"

# Rollt so, dass vom Bild nur die oberen 100 px am unteren Fensterrand zu sehen sind.
ANSCHNEIDEN = """(bild) => {
  window.scrollBy(0, bild.getBoundingClientRect().top - (window.innerHeight - 100));
}"""


@pytest.mark.parametrize("breite, hoehe", [(1280, 800), (844, 390), (390, 844)])
@pytest.mark.parametrize("abschnitt", ["#goldhamster", "#wal"])
@pytest.mark.parametrize("nummer", [0, 1])
def test_schliessen_laesst_die_seite_stehen(seite, breite, hoehe, abschnitt, nummer):
    page = seite(breite, hoehe)
    link = page.locator(f"{abschnitt} a.bild").nth(nummer)
    link.evaluate(ANSCHNEIDEN)
    vorher = page.evaluate("scrollY")
    kasten = link.bounding_box()
    # Mit der Maus auf den sichtbaren Teil; locator.click() würde erst hinrollen.
    page.mouse.click(max(kasten["x"], 0) + 10, hoehe - 50)
    page.wait_for_function(DIALOG_OFFEN)
    page.keyboard.press("Escape")
    page.wait_for_function(DIALOG_ZU)
    page.wait_for_timeout(300)
    assert page.evaluate("scrollY") == pytest.approx(vorher, abs=1)
    assert link.evaluate("a => document.activeElement === a")


def im_streifen(link):
    kasten = link.bounding_box()
    return kasten["x"] >= 0 and kasten["x"] + kasten["width"] <= 390.5


@pytest.mark.parametrize("abschnitt", ["#goldhamster", "#wal"])
def test_tab_holt_das_bild_waagrecht_heran(seite, abschnitt):
    page = seite(390, 844)
    links = page.locator(f"{abschnitt} a.bild")
    # Senkrecht ganz sichtbar: Angeschnittene Bilder holt Chromium beim Tabben
    # selbst heran, auch ohne JavaScript.
    links.first.evaluate("bild => bild.scrollIntoView({block: 'center'})")
    links.first.focus()
    vorher = page.evaluate("scrollY")
    # Vorwärts zum zweiten Bild und wieder zurück zum ersten.
    for taste, nummer in (("Tab", 1), ("Shift+Tab", 0)):
        page.keyboard.press(taste)
        page.wait_for_timeout(600)
        link = links.nth(nummer)
        assert link.evaluate("a => document.activeElement === a")
        assert im_streifen(link), link.bounding_box()
        assert page.evaluate("scrollY") == pytest.approx(vorher, abs=1)


@pytest.mark.parametrize("abschnitt", ["#goldhamster", "#wal"])
def test_fokus_auf_angeschnittenes_bild_laesst_die_seite_stehen(seite, abschnitt):
    page = seite(390, 844)
    link = page.locator(f"{abschnitt} a.bild").nth(1)
    link.evaluate(ANSCHNEIDEN)
    vorher = page.evaluate("scrollY")
    link.evaluate("a => a.focus({preventScroll: true})")
    page.wait_for_timeout(600)
    assert link.evaluate("a => a.matches(':focus-visible')")
    assert im_streifen(link), link.bounding_box()
    assert page.evaluate("scrollY") == pytest.approx(vorher, abs=1)


@pytest.mark.parametrize("abschnitt", ["#goldhamster", "#wal"])
def test_schliessen_laesst_den_streifen_stehen(seite, abschnitt):
    page = seite(390, 844)
    links = page.locator(f"{abschnitt} a.bild")
    links.first.evaluate("bild => bild.scrollIntoView({block: 'center'})")
    streifen = page.locator(f"{abschnitt} .streifen")
    vorher = streifen.evaluate("e => e.scrollLeft")
    # Das zweite Foto ragt nur herein; angetippt wird sein sichtbarer Teil.
    kasten = links.nth(1).bounding_box()
    page.mouse.click(kasten["x"] + 5, kasten["y"] + 50)
    page.wait_for_function(DIALOG_OFFEN)
    page.keyboard.press("Escape")
    page.wait_for_function(DIALOG_ZU)
    assert links.nth(1).evaluate("a => document.activeElement === a && a.matches(':focus-visible')")
    # scrollBy ohne behavior wirkt sofort, Warten ist nicht nötig.
    assert streifen.evaluate("e => e.scrollLeft") == vorher


# --- Größe und Verschieben ----------------------------------------------------

# Reihenfolge auf der Seite; quer sind hamster-garten und hamster-portrait.
FOTOS = ["hamster-seite", "hamster-garten", "hamster-portrait", "wal-ensemble", "wal-fluke"]
QUER = ["hamster-garten", "hamster-portrait"]

KASTEN = "e => { const k = e.getBoundingClientRect(); return [k.left, k.top, k.right, k.bottom]; }"
GROSSES_FOTO_DA = "(ende) => document.querySelector('dialog.gross img').src.endsWith(ende)"


def oeffne(page, name):
    """Großansicht des Fotos öffnen; liefert die Kästen von Foto und Knopf nach dem Übergang."""
    page.locator(f"a.bild[href*='{name}']").click()
    page.wait_for_function(DIALOG_OFFEN)
    page.evaluate(RUHE)
    return page.locator("dialog.gross img").evaluate(KASTEN), page.locator("dialog.gross button").evaluate(KASTEN)


@pytest.mark.parametrize("name", QUER)
def test_querfoto_auf_dem_handy_fuellt_die_hoehe(seite, name):
    page = seite(390, 844)
    (links, oben, rechts, unten), knopf = oeffne(page, name)
    assert knopf[3] <= oben <= knopf[3] + 16 and unten == pytest.approx(844, abs=1)
    # Beginnt in der Mitte und ragt auf beiden Seiten gleich weit hinaus.
    assert links < -100 and links + rechts == pytest.approx(390, abs=2)
    # Beide Ränder des Fotos sind erreichbar.
    schiene = page.locator(".schiene")
    foto = page.locator("dialog.gross img")
    schiene.evaluate("e => { e.scrollLeft = 0; }")
    assert foto.evaluate(KASTEN)[0] == pytest.approx(0, abs=1)
    schiene.evaluate("e => { e.scrollLeft = 99999; }")
    assert foto.evaluate(KASTEN)[2] == pytest.approx(390, abs=1)


@pytest.mark.parametrize("name", [n for n in FOTOS if n not in QUER])
def test_hochfoto_auf_dem_handy_fuellt_die_breite(seite, name):
    page = seite(390, 844)
    (links, oben, rechts, unten), knopf = oeffne(page, name)
    assert (links, rechts) == pytest.approx((0, 390), abs=1)
    assert oben >= knopf[3] and unten <= 844


@pytest.mark.parametrize("breite, hoehe", [(1280, 900), (844, 390), (820, 1180)])
@pytest.mark.parametrize("name", FOTOS)
def test_foto_sonst_ganz_sichtbar(seite, breite, hoehe, name):
    page = seite(breite, hoehe)
    (links, oben, rechts, unten), knopf = oeffne(page, name)
    assert links >= 0 and rechts <= breite and oben >= knopf[3] and unten <= hoehe
    # Eine Richtung ist ausgereizt; auf großen Bildschirmen bleibt etwas Luft.
    assert rechts - links >= breite - 26 or unten - oben >= hoehe - 134
    assert page.locator(".schiene").evaluate("e => e.scrollWidth <= e.clientWidth && e.tabIndex === -1")


def test_querfoto_mit_tastatur_verschiebbar(seite):
    page = seite(390, 844)
    oeffne(page, "hamster-portrait")
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Schließen"
    page.keyboard.press("Tab")
    # Chromium macht Rollbereiche von selbst erreichbar, Safari nur mit tabindex.
    assert page.evaluate("[document.activeElement.className, document.activeElement.getAttribute('tabindex')]") == [
        "schiene", "0"]
    vorher = page.locator(".schiene").evaluate("e => e.scrollLeft")
    page.keyboard.press("ArrowRight")
    page.wait_for_function("vorher => document.querySelector('.schiene').scrollLeft > vorher", arg=vorher)


def test_drehen_beginnt_wieder_in_der_mitte(seite):
    page = seite(390, 844)
    vorher, _ = oeffne(page, "hamster-portrait")
    page.set_viewport_size({"width": 844, "height": 390})
    page.wait_for_function("document.querySelector('.schiene').tabIndex === -1")
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_function("document.querySelector('.schiene').tabIndex === 0")
    assert page.locator("dialog.gross img").evaluate(KASTEN) == pytest.approx(vorher, abs=1)


def test_mit_fingern_verschieben_und_zoomen(seite):
    page = seite(390, 844, has_touch=True, is_mobile=True)
    oeffne(page, "hamster-portrait")
    vorher = page.locator(".schiene").evaluate("e => e.scrollLeft")
    sitzung = page.context.new_cdp_session(page)

    def finger(ereignis, *x_werte):
        punkte = [{"x": x, "y": 450, "id": nummer} for nummer, x in enumerate(x_werte)]
        sitzung.send("Input.dispatchTouchEvent", {"type": ereignis, "touchPoints": punkte})

    finger("touchStart", 250)
    for x in range(240, 120, -10):
        finger("touchMove", x)
    finger("touchEnd")
    page.wait_for_function("vorher => document.querySelector('.schiene').scrollLeft > vorher + 60", arg=vorher)
    assert page.evaluate(DIALOG_OFFEN), "Wischen darf nicht schließen"
    finger("touchStart", 180, 220)
    for weg in range(5, 150, 5):
        finger("touchMove", 180 - weg, 220 + weg)
    finger("touchEnd")
    page.wait_for_function("visualViewport.scale > 1.5")


def test_antippen_ueber_dem_querfoto_schliesst(seite):
    page = seite(390, 844)
    oeffne(page, "hamster-portrait")
    page.mouse.click(100, 30)
    page.wait_for_function(DIALOG_ZU)


def test_grossansicht_beachtet_einzuege_des_geraets(seite):
    page = seite(390, 844)
    sitzung = page.context.new_cdp_session(page)
    sitzung.send("Emulation.setSafeAreaInsetsOverride",
                 {"insets": {"top": 59, "right": 20, "bottom": 34, "left": 20}})
    foto, knopf = oeffne(page, "hamster-portrait")
    assert knopf[1] >= 59 and knopf[2] <= 390 - 20
    assert foto[1] >= knopf[3] and foto[3] <= 844 - 34 + 0.5


def test_grund_ist_deckend(seite):
    page = seite(390, 844)
    oeffne(page, "hamster-seite")
    # Deckende Farben schreibt der Browser als rgb(), durchscheinende als rgba().
    assert page.locator("dialog.gross").evaluate("e => getComputedStyle(e).backgroundColor").startswith("rgb(")
    assert page.locator("dialog.gross").evaluate("e => getComputedStyle(e).opacity") == "1"


# --- Nachladen ----------------------------------------------------------------

@pytest.mark.parametrize("name", ["hamster-seite", "hamster-portrait", "wal-fluke"])
@pytest.mark.parametrize("breite, hoehe", [(390, 844), (1280, 900)])
def test_erst_vorschau_dann_grosses_foto(seite, name, breite, hoehe):
    page = seite(breite, hoehe)
    gross = {"wal-fluke": "wal-fluke-1280.avif"}.get(name, f"{name}-1440.avif")
    angehalten = []
    freigegeben = []

    def halte_an(anfrage):
        # Nur die erste Anfrage wird angehalten. Spätere (etwa wenn das Bild nicht aus dem
        # Zwischenspeicher kommt) laufen durch, sonst bliebe das Foto für immer unfertig.
        if freigegeben:
            anfrage.continue_()
        else:
            angehalten.append(anfrage)

    page.route(f"**/{gross}", halte_an)
    page.reload()  # Umleitungen greifen bei file:// erst ab dem nächsten Laden
    link = page.locator(f"a.bild[href*='{name}']")
    link.scroll_into_view_if_needed()
    vorschau = link.locator("img").evaluate("b => b.decode().then(() => b.currentSrc)")
    assert not vorschau.endswith(gross)
    vorher, _ = oeffne(page, name)
    foto = page.locator("dialog.gross img")
    assert foto.evaluate("b => [b.src, b.complete, b.naturalWidth > 0]") == [vorschau, True, True]
    assert len(angehalten) == 1
    freigegeben.append(True)
    angehalten[0].continue_()
    page.wait_for_function(GROSSES_FOTO_DA, arg=gross)
    # Nach dem Wechsel der Adresse lädt das Bild aus dem Zwischenspeicher nach: erst fertig, dann messen.
    assert foto.evaluate("b => b.decode().then(() => b.complete && b.naturalWidth > 0)")
    assert foto.evaluate(KASTEN) == vorher, "beim Austausch darf nichts springen"


def test_vorschau_bleibt_wenn_das_grosse_foto_fehlt(seite):
    page = seite(390, 844)
    page.route("**/hamster-seite-1440.avif", lambda anfrage: anfrage.abort())
    page.reload()
    with page.expect_event("requestfailed"):
        oeffne(page, "hamster-seite")
    assert page.locator("dialog.gross img").evaluate("b => b.decode().then(() => b.src)").endswith("-480.avif")


@pytest.mark.parametrize("fehlt, endung", [([], "avif"), (["avif"], "webp"), (["avif", "webp"], "jpg")])
def test_grosses_foto_im_format_der_vorschau(seite, fehlt, endung):
    page = seite(390, 844)
    page.evaluate("""async (fehlt) => {
      for (const f of fehlt) document.querySelectorAll(`source[type="image/${f}"]`).forEach((s) => s.remove());
      await document.querySelector('.einstieg img').decode();
    }""", fehlt)
    page.wait_for_function("e => document.querySelector('.einstieg img').currentSrc.endsWith(e)", arg=endung)
    oeffne(page, "hamster-seite")
    page.wait_for_function(GROSSES_FOTO_DA, arg=f"hamster-seite-1440.{endung}")


def test_druecken_wirkt_auch_auf_dem_iphone(seite):
    """Safari wendet :active nur an, wenn die Seite auf touchstart hört."""
    page = seite(390, 844)
    sitzung = page.context.new_cdp_session(page)
    dokument = sitzung.send("Runtime.evaluate", {"expression": "document"})["result"]["objectId"]
    hoerer = sitzung.send("DOMDebugger.getEventListeners", {"objectId": dokument})["listeners"]
    assert [h["passive"] for h in hoerer if h["type"] == "touchstart"] == [True]
