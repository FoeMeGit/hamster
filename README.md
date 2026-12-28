# Hamster

Eine öffentliche, fürs Handy gebaute Seite über die Skulpturen „Goldhamster“ und „Der Weiße Wal“ von Irmin David Vincenz.
Wer am Zaun des Hauses Augustaplatz 5 in Berlin-Lichterfelde den QR-Code scannt, erfährt dort, was zu sehen ist und wer es gemacht hat.
Die Seite ist reines HTML und CSS mit wenig JavaScript und lädt nichts von fremden Servern.

## Ordner

| Pfad | Inhalt |
|---|---|
| `site/` | alles, was online geht |
| `quellen/fotos/` | die fünf Fotos in voller Auflösung, gedreht, in sRGB, ohne Metadaten |
| `werkzeuge/` | `bilder.py` erzeugt `site/img/` |
| `tests/` | Prüfungen |
| `docs/livegang-pruefliste.md` | was vor dem Livegang zu prüfen ist |
| `.claude/agents/` | Agenten aus [Agency Agents](https://github.com/msitarzewski/agency-agents) (MIT, siehe `LICENSE` dort) |
| `STATUS` | `vorschau` oder `live` |

Nach Plan kommen noch `werkzeuge/qr.py` und `druck/` (QR-Code und Schild) hinzu.

## Bilder erzeugen

```sh
python werkzeuge/bilder.py quellen/fotos site/img
```

Fotos vom Handy nie unbearbeitet ins Repository legen: Sie enthalten oft den Aufnahmeort.
Neue Fotos deshalb vor dem Einchecken mit diesem Befehl drehen, nach sRGB wandeln und ohne Metadaten speichern; `test_keine_metadaten_in_bildern` prüft das Ergebnis:

```sh
PYTHONPATH=werkzeuge python -c "import sys; from pathlib import Path; from bilder import lade; lade(Path(sys.argv[1])).save(sys.argv[2], quality=95)" ~/Downloads/neu.jpg quellen/fotos/neu.jpg
```

## Testen

```sh
pip install -r requirements-dev.txt
pytest
```

Bei `STATUS=vorschau` muss jede Seite für Suchmaschinen gesperrt sein (`noindex`) und den Vorschau-Hinweis zeigen.
Bei `STATUS=live` darf beides nicht mehr vorkommen, und es darf kein Platzhalter `[[NAME]]` übrig sein.

## Veröffentlichung

GitHub Pages: Die Action in `.github/workflows/pages.yml` prüft bei jeder Änderung auf `main` zuerst alle Tests und lädt nur bei Erfolg den Ordner `site/` hoch.
Solange `STATUS` auf `vorschau` steht, ist die Seite eine Vorschau: für Suchmaschinen gesperrt und mit Hinweis oben.
`STATUS` wird erst auf `live` gesetzt, wenn die [Prüfliste für den Livegang](docs/livegang-pruefliste.md) abgehakt ist.

## Rechte

Die Fotos (© Andreas Foerster) und die abgebildeten Werke (© Irmin David Vincenz) sind nicht frei nutzbar.
Dass dieses Repository öffentlich einsehbar ist, erlaubt niemandem, sie zu verwenden.
