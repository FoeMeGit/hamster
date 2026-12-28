"""Erzeugt die Bildfassungen der Website aus den Fotos.

Aufruf: python werkzeuge/bilder.py quellen/fotos site/img

Aus jedem <name>.jpg entstehen <name>-<breite>.<format> in AVIF, WebP und JPEG.
Alle Ausgaben sind richtig gedreht, in sRGB und frei von Metadaten.
"""

import argparse
import io
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

BREITEN = (480, 960, 1440)

# Encoder-Einstellungen je Format. AVIF mit nur einem Thread, damit jeder Lauf
# dieselben Bytes liefert.
AVIF = {"speed": 4, "max_threads": 1}
WEBP = {"quality": 72, "method": 6}
JPEG = {"quality": 78, "optimize": True, "progressive": True}

# AVIF-Qualitätsstufen, von gut nach klein: Es gilt die erste, die unter der
# Größengrenze bleibt. Laub braucht viele Bytes, ruhige Motive bleiben bei 55.
# Unter 40 wird nicht gegangen; dann soll lieber die Prüfung anschlagen.
AVIF_STUFEN = (55, 50, 47, 45, 43, 40)
AVIF_GRENZE_BIS_960 = 180_000
AVIF_GRENZE_DARUEBER = 350_000


def lade(pfad: Path) -> Image.Image:
    """Foto öffnen, EXIF-Drehung anwenden, nach sRGB wandeln, Metadaten ablegen."""
    with Image.open(pfad) as original:
        profil = original.info.get("icc_profile")
        bild = ImageOps.exif_transpose(original)
        if profil:
            bild = ImageCms.profileToProfile(
                bild,
                ImageCms.ImageCmsProfile(io.BytesIO(profil)),
                ImageCms.createProfile("sRGB"),
                renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
                outputMode="RGB",
            )
        else:
            bild = bild.convert("RGB")
    # Ohne info-Einträge schreibt Pillow weder EXIF noch XMP noch Farbprofil.
    bild.info.clear()
    return bild


def avif_daten(bild: Image.Image) -> bytes:
    """Bild als AVIF in der besten Stufe, die unter der Größengrenze bleibt."""
    grenze = AVIF_GRENZE_BIS_960 if bild.width <= 960 else AVIF_GRENZE_DARUEBER
    for qualitaet in AVIF_STUFEN:
        puffer = io.BytesIO()
        bild.save(puffer, "AVIF", quality=qualitaet, **AVIF)
        if puffer.tell() <= grenze:
            break
    return puffer.getvalue()


def erzeuge(quelle: Path, ziel: Path) -> None:
    """Alle Größen und Formate für jedes JPEG in quelle nach ziel schreiben."""
    fotos = sorted(quelle.glob("*.jpg"))
    if not fotos:
        raise FileNotFoundError(f"keine *.jpg in {quelle}")
    ziel.mkdir(parents=True, exist_ok=True)
    for foto in fotos:
        bild = lade(foto)
        # Nie breiter als das Original; der Dateiname nennt die echte Breite.
        for breite in sorted({min(b, bild.width) for b in BREITEN}):
            hoehe = round(bild.height * breite / bild.width)
            klein = bild.resize((breite, hoehe), Image.Resampling.LANCZOS)
            stamm = f"{foto.stem}-{breite}"
            (ziel / f"{stamm}.avif").write_bytes(avif_daten(klein))
            klein.save(ziel / f"{stamm}.webp", **WEBP)
            klein.save(ziel / f"{stamm}.jpg", **JPEG)


def main() -> None:
    parser = argparse.ArgumentParser(description="Bildfassungen für die Website erzeugen.")
    parser.add_argument("quelle", type=Path, help="Ordner mit den Fotos (*.jpg)")
    parser.add_argument("ziel", type=Path, help="Ausgabeordner")
    argumente = parser.parse_args()
    erzeuge(argumente.quelle, argumente.ziel)


if __name__ == "__main__":
    main()
