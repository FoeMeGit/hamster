/* Seite „Hamster“: Großansicht der Fotos und Nachrücken im Bildstreifen.
   Ohne dieses Skript bleiben die Fotos normale Links auf die große Datei. */
(() => {
  "use strict";

  // Safari auf dem iPhone zeigt :active (Drück-Effekt) nur, wenn jemand auf
  // Berührungen hört.
  document.addEventListener("touchstart", () => {}, { passive: true });

  if (!window.HTMLDialogElement) return;

  const wurzel = document.documentElement;
  const dialog = document.createElement("dialog");
  dialog.className = "gross";
  dialog.setAttribute("aria-label", "Großansicht");
  dialog.innerHTML =
    '<div class="buehne">' +
    '<button type="button" aria-label="Schließen"><span aria-hidden="true">×</span></button>' +
    '<div class="schiene" role="group" aria-label="Foto"></div>' +
    "</div>";
  document.body.append(dialog);

  const buehne = dialog.firstElementChild;
  const schiene = buehne.lastElementChild;
  let ausloeser = null; // Link des gezeigten Fotos; null, solange nichts offen ist

  // Die große Datei im selben Format, das der Browser schon für die Vorschau gewählt hat.
  function grosseDatei(link, vorschau) {
    const [endung] = vorschau.match(/\.(avif|webp)$/) ?? [".jpg"];
    return link.href.replace(/\.jpg$/, endung);
  }

  // Ragt das Foto seitlich hinaus, beginnt die Ansicht in seiner Mitte. Dann ist die
  // Schiene auch mit Tab erreichbar und lässt sich mit den Pfeiltasten verschieben.
  function zeigeMitte() {
    const ueberstand = schiene.scrollWidth - schiene.clientWidth;
    schiene.scrollLeft = ueberstand / 2;
    if (ueberstand > 0) schiene.tabIndex = 0;
    else schiene.removeAttribute("tabindex");
  }

  function oeffne(link) {
    const vorschaubild = link.querySelector("img");
    // Jedes Mal ein neues Element, damit nie das vorige Foto aufblitzt.
    const bild = document.createElement("img");
    bild.alt = vorschaubild.alt;
    const breite = Number(vorschaubild.getAttribute("width"));
    const hoehe = Number(vorschaubild.getAttribute("height"));
    bild.classList.toggle("quer", breite > hoehe);
    bild.style.setProperty("--verhaeltnis", breite / hoehe);
    bild.style.setProperty("--breite", `${link.href.match(/-(\d+)\.jpg$/)[1]}px`);

    // Sofort die schon geladene Vorschau zeigen, das große Foto erst, wenn es da ist.
    // Scheitert es, bleibt die Vorschau stehen.
    const vorschau = vorschaubild.currentSrc;
    const gross = new Image();
    gross.src = grosseDatei(link, vorschau);
    bild.src = vorschau || gross.src;
    gross.decode().then(() => { bild.src = gross.src; }, () => {});

    schiene.replaceChildren(bild);
    ausloeser = link;

    // Die Breite des Rollbalkens ausgleichen, damit beim Sperren nichts springt.
    const rollbalken = window.innerWidth - wurzel.clientWidth;
    wurzel.style.paddingRight = `${rollbalken}px`;
    wurzel.classList.add("gesperrt");

    dialog.showModal();
    zeigeMitte(); // hält zugleich den Ausgangszustand fest, sonst kein Übergang
    dialog.classList.add("offen");
  }

  function schliesse() {
    if (!dialog.classList.contains("offen")) return;
    dialog.classList.remove("offen");
    const uebergaenge = dialog.getAnimations({ subtree: true }).map((a) => a.finished);
    Promise.allSettled(uebergaenge).then(() => dialog.close());
  }

  // Läuft auch, wenn der Browser den Dialog selbst schließt.
  dialog.addEventListener("close", () => {
    dialog.classList.remove("offen");
    wurzel.classList.remove("gesperrt");
    wurzel.style.paddingRight = "";
    ausloeser.focus({ preventScroll: true });
    ausloeser = null;
  });

  // Nach dem Drehen des Handys wieder von der Mitte aus.
  matchMedia("(orientation: portrait)").addEventListener("change", () => {
    if (dialog.open) zeigeMitte();
  });

  // Escape: erst ausblenden, dann schließen.
  dialog.addEventListener("cancel", (ereignis) => {
    ereignis.preventDefault();
    schliesse();
  });

  // Alles außer dem Foto selbst schließt: der Knopf und die Fläche daneben.
  dialog.addEventListener("click", (ereignis) => {
    if (ereignis.target.tagName !== "IMG") schliesse();
  });

  for (const link of document.querySelectorAll("a.bild")) {
    link.addEventListener("click", (ereignis) => {
      // Mit Zusatztaste bleibt es ein Link (neuer Tab, neues Fenster, Speichern).
      if (ereignis.metaKey || ereignis.ctrlKey || ereignis.shiftKey || ereignis.altKey) return;
      ereignis.preventDefault();
      oeffne(link);
    });
  }

  // Chromium rückt im Streifen mit Einrasten ein fokussiertes Bild nicht selbst
  // nach. Nur bei Tastaturfokus: Beim Antippen darf nichts wegrutschen, ebenso wenig
  // bei der Rückkehr aus der Großansicht: Dann gibt schon der Browser den Fokus zurück,
  // noch vor „close“, und ausloeser ist noch gesetzt.
  // Gerollt wird allein der Streifen: scrollIntoView würde auch die Seite
  // verschieben.
  for (const link of document.querySelectorAll(".streifen a.bild")) {
    link.addEventListener("focus", () => {
      if (ausloeser || !link.matches(":focus-visible")) return;
      const streifen = link.parentElement;
      const bild = link.getBoundingClientRect();
      const rahmen = streifen.getBoundingClientRect();
      if (bild.left >= rahmen.left && bild.right <= rahmen.right) return;
      const rand = parseFloat(getComputedStyle(streifen).scrollPaddingLeft) || 0;
      // Bis zum Einrastpunkt des Bildes, sonst springt der Streifen zurück.
      streifen.scrollBy({ left: bild.left - rahmen.left - rand });
    });
  }
})();
