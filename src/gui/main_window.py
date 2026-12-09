"""Main window with a 'Verstecken' (hide) and an 'Auslesen' (reveal) tab."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL.ImageQt import ImageQt
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core import analysis, service
from src.core.carriers import CARRIERS, Carrier
from src.core.errors import TarnKappeError
from src.gui.charts import HistogramChart, LineChart
from src.gui.theme import COLORS, DARK, LIGHT
from src.gui.worker import TaskThread

ALL_STEGO_FILTER = "Alle Dateien (*)"
IMAGE_FILTER = "Bilder (*.png *.bmp *.jpg *.jpeg)"


def _error_text(exc: Exception) -> str:
    if isinstance(exc, TarnKappeError):
        return str(exc)
    return f"Unerwarteter Fehler: {exc}"


class FilePicker(QWidget):
    """Read-only path field plus a 'Durchsuchen …' button."""

    def __init__(self, filter_provider: Callable[[], str], on_change: Callable[[], None]) -> None:
        super().__init__()
        self._filter_provider = filter_provider
        self._on_change = on_change
        self.path_edit = QLineEdit(readOnly=True, placeholderText="Keine Datei ausgewählt")
        button = QPushButton("Durchsuchen …")
        button.clicked.connect(self._browse)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.path_edit)
        layout.addWidget(button)

    def path(self) -> Path | None:
        text = self.path_edit.text()
        return Path(text) if text else None

    def clear(self) -> None:
        self.path_edit.clear()

    def _browse(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Datei wählen", "", self._filter_provider()
        )
        if file_name:
            self.path_edit.setText(file_name)
            self._on_change()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("TarnKappe")
        self.resize(900, 650)
        self._settings = QSettings("TarnKappe", "TarnKappe")
        self._threads: list[TaskThread] = []

        tabs = QTabWidget()
        tabs.addTab(self._build_hide_tab(), "Verstecken")
        tabs.addTab(self._build_reveal_tab(), "Auslesen")
        tabs.addTab(self._build_analysis_tab(), "Analyse")
        self.setCentralWidget(tabs)
        self._build_menu()

        geometry = self._settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        self._apply_theme(self._settings.value("theme", "dark"))

    # ---- layout -------------------------------------------------------------------------

    def _build_menu(self) -> None:
        view = self.menuBar().addMenu("Ansicht")
        fullscreen = QAction("Vollbild", self, shortcut=QKeySequence(Qt.Key.Key_F11))
        fullscreen.triggered.connect(self._toggle_fullscreen)
        dark = QAction("Dunkles Design", self)
        dark.triggered.connect(lambda: self._apply_theme("dark"))
        light = QAction("Helles Design", self)
        light.triggered.connect(lambda: self._apply_theme("light"))
        view.addActions([fullscreen, dark, light])

    def _build_hide_tab(self) -> QWidget:
        self.carrier_combo = QComboBox()
        for carrier in CARRIERS:
            self.carrier_combo.addItem(carrier.label)
        self.carrier_combo.currentIndexChanged.connect(self._on_carrier_changed)
        self.cover_picker = FilePicker(lambda: self._carrier().cover_filter, self._update_capacity)
        self.hide_message = QPlainTextEdit(placeholderText="Geheime Nachricht …")
        self.hide_message.textChanged.connect(self._update_capacity)
        self.hide_password = QLineEdit(
            echoMode=QLineEdit.EchoMode.Password, placeholderText="Optional, aber empfohlen"
        )
        self.hide_password.textChanged.connect(self._update_capacity)
        self.capacity_label = QLabel(objectName="hint")
        self.carrier_description = QLabel(objectName="hint", wordWrap=True)
        self.hide_status = QLabel(wordWrap=True)
        self.hide_button = QPushButton("Verstecken und speichern …", objectName="primary")
        self.hide_button.clicked.connect(self._hide)

        form = QFormLayout()
        form.addRow("Methode", self.carrier_combo)
        form.addRow("", self.carrier_description)
        form.addRow("Trägerdatei", self.cover_picker)
        form.addRow("Nachricht", self.hide_message)
        form.addRow("Passwort", self.hide_password)
        form.addRow("", self.capacity_label)
        self.carrier_description.setText(self._carrier().description)
        return self._tab(form, self.hide_button, self.hide_status)

    def _build_reveal_tab(self) -> QWidget:
        self.stego_picker = FilePicker(lambda: ALL_STEGO_FILTER, self._on_stego_changed)
        self.reveal_password = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.reveal_output = QPlainTextEdit(
            readOnly=True, placeholderText="Hier erscheint die Nachricht"
        )
        self.reveal_status = QLabel(wordWrap=True)
        self.reveal_button = QPushButton("Nachricht auslesen", objectName="primary")
        self.reveal_button.clicked.connect(self._reveal)

        form = QFormLayout()
        form.addRow("Datei", self.stego_picker)
        form.addRow("Passwort", self.reveal_password)
        form.addRow("Nachricht", self.reveal_output)
        return self._tab(form, self.reveal_button, self.reveal_status)

    def _build_analysis_tab(self) -> QWidget:
        self.analysis_picker = FilePicker(lambda: IMAGE_FILTER, self._analyze)
        self.analysis_status = QLabel(wordWrap=True)
        self.analysis_verdict = QLabel(wordWrap=True)
        self.chi_chart = LineChart("Chi-Quadrat: Wahrscheinlichkeit für LSB-Daten")
        self.histogram_chart = HistogramChart("Farbwert-Histogramm (gerade / ungerade)")
        self.plane_view = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        plane_scroll = QScrollArea(widgetResizable=True)
        plane_scroll.setWidget(self.plane_view)
        explanation = QLabel(
            "Wähle ein Bild. Die Analyse sucht nach der TarnKappe-Kennung, testet die "
            "niedrigsten Bits mit dem Chi-Quadrat-Angriff und zeigt die unterste Bitebene "
            "(weiß = 1, schwarz = 0). Versteckte Daten wirken dort wie Rauschen.",
            objectName="hint",
            wordWrap=True,
        )

        charts = QVBoxLayout()
        charts.addWidget(self.chi_chart)
        charts.addWidget(self.histogram_chart)
        results = QHBoxLayout()
        results.addLayout(charts, stretch=1)
        results.addWidget(plane_scroll, stretch=1)

        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        form.addRow("Bild", self.analysis_picker)
        layout.addLayout(form)
        layout.addWidget(explanation)
        layout.addWidget(self.analysis_status)
        layout.addWidget(self.analysis_verdict)
        layout.addLayout(results, stretch=1)
        return page

    @staticmethod
    def _tab(form: QFormLayout, button: QPushButton | None, status: QLabel) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(form)
        if button is not None:
            layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(status)
        return page

    # ---- helpers ------------------------------------------------------------------------

    def _carrier(self) -> Carrier:
        return CARRIERS[self.carrier_combo.currentIndex()]

    def _run(
        self,
        task: Callable[[], Any],
        on_success: Callable[[Any], None],
        status: QLabel,
        buttons: list[QPushButton],
    ) -> None:
        """Run `task` off the UI thread; disable `buttons` while it runs."""
        for button in buttons:
            button.setEnabled(False)
        self._set_status(status, "Bitte warten …")
        thread = TaskThread(task, self)

        def finish() -> None:
            for button in buttons:
                button.setEnabled(True)
            self._threads.remove(thread)

        thread.succeeded.connect(on_success)
        thread.failed.connect(lambda exc: self._set_status(status, _error_text(exc), error=True))
        thread.finished.connect(finish)
        self._threads.append(thread)
        thread.start()

    @staticmethod
    def _set_status(label: QLabel, text: str, error: bool = False) -> None:
        label.setObjectName("error" if error else "")
        label.style().unpolish(label)
        label.style().polish(label)
        label.setText(text)

    # ---- hide ---------------------------------------------------------------------------

    def _on_carrier_changed(self) -> None:
        self.carrier_description.setText(self._carrier().description)
        self.cover_picker.clear()
        self._update_capacity()

    def _update_capacity(self) -> None:
        needed = service.hidden_size(
            self.hide_message.toPlainText(), self.hide_password.text() or None
        )
        cover = self.cover_picker.path()
        if cover is None:
            self.capacity_label.setText(f"Benötigt: {needed} Bytes")
            return
        try:
            available = self._carrier().capacity(cover)
        except Exception as exc:  # noqa: BLE001
            self.capacity_label.setText(_error_text(exc))
            return
        self.capacity_label.setText(f"Benötigt: {needed} Bytes von {available} verfügbaren Bytes")

    def _hide(self) -> None:
        cover = self.cover_picker.path()
        message = self.hide_message.toPlainText()
        if cover is None or not message:
            self._set_status(self.hide_status, "Bitte Trägerdatei und Nachricht angeben.", True)
            return
        carrier = self._carrier()
        suffix = carrier.output_suffix or cover.suffix
        suggested = str(cover.with_name(f"{cover.stem}_tarnkappe{suffix}"))
        output, _ = QFileDialog.getSaveFileName(self, "Speichern unter", suggested, f"*{suffix}")
        if not output:
            return
        output_path = Path(output).with_suffix(suffix)
        password = self.hide_password.text() or None
        self._run(
            lambda: service.hide(carrier, cover, output_path, message, password),
            lambda _: self._set_status(self.hide_status, f"Gespeichert: {output_path}"),
            self.hide_status,
            [self.hide_button],
        )

    # ---- reveal -------------------------------------------------------------------------

    def _on_stego_changed(self) -> None:
        self.reveal_output.clear()

    def _reveal(self) -> None:
        stego = self.stego_picker.path()
        if stego is None:
            self._set_status(self.reveal_status, "Bitte eine Datei auswählen.", True)
            return
        password = self.reveal_password.text() or None

        def show(message: str) -> None:
            self.reveal_output.setPlainText(message)
            self._set_status(self.reveal_status, "Nachricht gefunden.")

        self._run(
            lambda: service.reveal(stego, password), show, self.reveal_status, [self.reveal_button]
        )

    # ---- analysis -----------------------------------------------------------------------

    def _analyze(self) -> None:
        path = self.analysis_picker.path()
        if path is None:
            return

        def show(report: analysis.Report) -> None:
            self.chi_chart.set_points(report.curve)
            self.histogram_chart.set_counts(report.histogram)
            self.plane_view.setPixmap(QPixmap.fromImage(ImageQt(report.plane)))
            self.analysis_verdict.setText(report.verdict())
            self._set_status(self.analysis_status, "Analyse fertig.")

        self.analysis_verdict.clear()
        self._run(lambda: analysis.analyze_image(path), show, self.analysis_status, [])

    # ---- window state -------------------------------------------------------------------

    def _toggle_fullscreen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def _apply_theme(self, name: str) -> None:
        name = "light" if name == "light" else "dark"
        QApplication.instance().setStyleSheet(LIGHT if name == "light" else DARK)
        for chart in (self.chi_chart, self.histogram_chart):
            chart.set_colors(**COLORS[name])
        self._settings.setValue("theme", name)

    def closeEvent(self, event) -> None:
        for thread in list(self._threads):
            thread.wait()
        self._settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)
