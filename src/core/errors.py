"""Exceptions raised by the core. Messages are user-facing and therefore German."""


class TarnKappeError(Exception):
    """Base class for all expected, user-facing errors."""


class CapacityError(TarnKappeError):
    def __init__(self, needed: int, available: int) -> None:
        super().__init__(
            f"Die Nachricht ist zu groß für diese Datei: benötigt {needed} Bytes, "
            f"verfügbar sind {available} Bytes."
        )
        self.needed = needed
        self.available = available


class NoMessageFoundError(TarnKappeError):
    def __init__(self) -> None:
        super().__init__(
            "In dieser Datei wurde keine versteckte Nachricht gefunden. Nachrichten, die mit "
            "Passwort versteckt wurden, findet nur das richtige Passwort."
        )


class CorruptMessageError(TarnKappeError):
    def __init__(self) -> None:
        super().__init__(
            "Die versteckte Nachricht ist beschädigt. Wurde die Datei unterwegs verändert "
            "oder neu komprimiert?"
        )


class PasswordRequiredError(TarnKappeError):
    def __init__(self) -> None:
        super().__init__("Diese Nachricht ist verschlüsselt. Bitte ein Passwort eingeben.")


class WrongPasswordError(TarnKappeError):
    def __init__(self) -> None:
        super().__init__("Falsches Passwort oder manipulierte Nachricht.")


class UnsupportedFileError(TarnKappeError):
    def __init__(self, detail: str) -> None:
        super().__init__(f"Dieses Dateiformat wird nicht unterstützt: {detail}")
