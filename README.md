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

| Methode | Träger | Ausgabe |
| --- | --- | --- |
| Bild, niedrigstes Bit | PNG, BMP, JPG | PNG (3 Bit pro Pixel) |
| Audio, niedrigstes Bit | WAV 16 Bit | WAV (1 Bit pro Sample) |
| Text, Zero-Width | TXT (UTF-8) | TXT mit unsichtbaren Zeichen |

Mit Passwort wird die Nachricht vorher mit AES-256-GCM verschlüsselt (Schlüssel per scrypt).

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
│   │   └── carriers/        # ein Modul pro Trägermedium
│   └── gui/                 # PySide6-Oberfläche
├── tests/
└── pyproject.toml
```

Neue Methode hinzufügen: Klasse mit `capacity`, `embed` und `extract` in `src/core/carriers/` anlegen
und in `CARRIERS` eintragen.
