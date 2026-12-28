"""Erzeugt QR-Code und Schild für den Zaun.

Aufruf: python werkzeuge/qr.py goldhamster-augustaplatz.de druck

Schreibt druck/qr.svg (nur der Code) und druck/qr-schild.pdf
(A6 quer, 148 × 105 mm, dazu 3 mm Beschnitt an jeder Seite).
"""
import sys
from pathlib import Path

import segno
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

BREITE, HOEHE, BESCHNITT = 148 * mm, 105 * mm, 3 * mm
QR_KANTE = 60 * mm          # ohne Ruhezone
RUHEZONE = 4                # Module, wie die Norm es verlangt


def adresse(domain: str) -> str:
    return f"https://{domain}/"


def erzeuge(domain: str, ziel: Path) -> None:
    ziel.mkdir(parents=True, exist_ok=True)
    qr = segno.make(adresse(domain), error="h", micro=False)
    qr.save(str(ziel / "qr.svg"), border=RUHEZONE, scale=10, xmldecl=False, nl=True)

    module = qr.symbol_size(border=0)[0]
    kante = QR_KANTE / module
    c = canvas.Canvas(str(ziel / "qr-schild.pdf"), pagesize=(BREITE + 2 * BESCHNITT, HOEHE + 2 * BESCHNITT))
    c.setTitle("Schild Goldhamster")
    c.setFillColorRGB(1, 1, 1)
    c.rect(0, 0, BREITE + 2 * BESCHNITT, HOEHE + 2 * BESCHNITT, stroke=0, fill=1)
    c.translate(BESCHNITT, BESCHNITT)

    # QR-Code links, senkrecht mittig
    x0 = 14 * mm
    y0 = (HOEHE - QR_KANTE) / 2
    c.setFillColorRGB(0, 0, 0)
    for zeile, reihe in enumerate(qr.matrix):
        for spalte, dunkel in enumerate(reihe):
            if dunkel:
                c.rect(x0 + spalte * kante, y0 + (module - 1 - zeile) * kante, kante, kante, stroke=0, fill=1)

    # Text rechts
    tx = x0 + QR_KANTE + 12 * mm
    c.setFont("Helvetica-Bold", 30)
    c.drawString(tx, HOEHE / 2 + 15 * mm, "Was steht")
    c.drawString(tx, HOEHE / 2 + 3 * mm, "hier?")
    c.setFont("Helvetica", 13)
    c.drawString(tx, HOEHE / 2 - 10 * mm, "Scannen und")
    c.drawString(tx, HOEHE / 2 - 16 * mm, "mehr erfahren.")
    c.setFont("Helvetica", 9.5)
    c.drawString(x0, y0 - 9 * mm, domain)
    c.showPage()
    c.save()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    erzeuge(sys.argv[1], Path(sys.argv[2]))
