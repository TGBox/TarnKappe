# TarnKappe

Eine Desktop-Werkbank, um verschlüsselte Nachrichten in Bildern, Audio und Text zu verstecken und wieder auszulesen. Ein Lernprojekt, kein Sicherheitsprodukt.

## Voraussetzungen

- Python 3.11+
- [uv](https://docs.astral.sh/uv/)
- Qt 6 (wird automatisch über uv installiert)

## Setup & Ausführung

```bash
uv sync

# GUI starten
uv run main
# oder:
uv run TarnKappe

# Tests ausführen
uv run test

# Standalone-Exe mit PyInstaller bauen
uv run build
```

## Framework

Dieses Projekt verwendet **PySide6**.

## Methoden

| Methode | Träger | Ausgabe | Besonderheit |
| --- | --- | --- | --- |
| Bild, niedrigstes Bit | PNG, BMP, JPG | PNG | 3 Bit pro Pixel, viel Platz |
| Bild, JPEG-DCT | JPG, PNG, BMP | JPG | übersteht Neukomprimierung bis etwa Qualität 70, fasst wenig |
| Bild, PNG-Chunk | PNG, BMP, JPG | PNG | Pixel bleiben unverändert |
| Audio, niedrigstes Bit | WAV 16 Bit | WAV | 1 Bit pro Sample |
| Text, Zero-Width | TXT (UTF-8) | TXT | unsichtbare Unicode-Zeichen |
| Hinter dem Dateiende | jede Datei | gleiches Format | Datei wird etwas größer |

Mit Passwort wird die Nachricht vorher mit AES-256-GCM verschlüsselt (Schlüssel per scrypt).
Bei den Bit- und DCT-Methoden bestimmt das Passwort außerdem, in welcher zufälligen Reihenfolge
Pixel, Samples oder Blöcke benutzt werden. Ohne das richtige Passwort ist dann nicht einmal
erkennbar, dass etwas versteckt ist.

Der Tab **Analyse** greift die eigenen Verstecke an: Kennungs-Suche, Chi-Quadrat-Angriff,
Farbwert-Histogramm und die unterste Bitebene.

**Wichtig beim Verschicken:** Messenger wie WhatsApp oder Signal komprimieren Bilder und Audio neu und
zerstören dabei die versteckten Bits. Dateien deshalb per Mail-Anhang oder „als Dokument“ senden.

## Projektstruktur

```
TarnKappe/
├── src/
│   ├── main.py              # Einstiegspunkt
│   ├── core/                # Logik ohne GUI
│   │   ├── crypto.py        # scrypt + AES-GCM
│   │   ├── framing.py       # Kennung, Länge, CRC32
│   │   ├── bits.py          # LSB-Hilfsfunktionen
│   │   ├── service.py       # hide() / reveal()
│   │   ├── analysis.py      # Steganalyse (Chi-Quadrat, Bitebene)
│   │   └── carriers/        # ein Modul pro Trägermedium
│   └── gui/                 # PySide6-Oberfläche
├── tests/
└── pyproject.toml
```

Neue Methode hinzufügen: Klasse mit `capacity`, `embed` und `extract` in `src/core/carriers/` anlegen
und in `CARRIERS` eintragen.
