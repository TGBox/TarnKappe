"""Small QPainter charts for the analysis tab (no plotting dependency needed)."""

from collections.abc import Sequence

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

MARGIN_LEFT, MARGIN_RIGHT, MARGIN_TOP, MARGIN_BOTTOM = 44, 12, 24, 28


class _Chart(QWidget):
    def __init__(self, title: str) -> None:
        super().__init__()
        self._title = title
        self._foreground = QColor("#f0f0f0")
        self._accent = QColor("#5aa9ff")
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_colors(self, foreground: str, accent: str) -> None:
        self._foreground, self._accent = QColor(foreground), QColor(accent)
        self.update()

    def _plot_rect(self) -> QRectF:
        return QRectF(
            MARGIN_LEFT,
            MARGIN_TOP,
            max(1, self.width() - MARGIN_LEFT - MARGIN_RIGHT),
            max(1, self.height() - MARGIN_TOP - MARGIN_BOTTOM),
        )

    def _draw_frame(
        self, painter: QPainter, rect: QRectF, y_labels: Sequence[str], x_labels: Sequence[str]
    ) -> None:
        text = self._foreground
        grid = QColor(text)
        grid.setAlpha(50)
        painter.setPen(text)
        painter.drawText(
            QRectF(0, 0, self.width(), MARGIN_TOP), Qt.AlignmentFlag.AlignCenter, self._title
        )
        for i, label in enumerate(y_labels):
            y = rect.bottom() - rect.height() * i / max(1, len(y_labels) - 1)
            painter.setPen(QPen(grid, 1))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            painter.setPen(text)
            painter.drawText(
                QRectF(0, y - 8, MARGIN_LEFT - 6, 16),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                label,
            )
        for i, label in enumerate(x_labels):
            x = rect.left() + rect.width() * i / max(1, len(x_labels) - 1)
            painter.drawText(
                QRectF(x - 30, rect.bottom() + 4, 60, 18), Qt.AlignmentFlag.AlignHCenter, label
            )


class LineChart(_Chart):
    """Probability (0..1) over percent (0..100)."""

    def __init__(self, title: str) -> None:
        super().__init__(title)
        self._points: list[tuple[float, float]] = []

    def set_points(self, points: list[tuple[float, float]]) -> None:
        self._points = points
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self._plot_rect()
        self._draw_frame(
            painter, rect, ["0 %", "50 %", "100 %"], ["0 %", "25 %", "50 %", "75 %", "100 %"]
        )
        if not self._points:
            return
        path = QPainterPath()
        for i, (percent, probability) in enumerate(self._points):
            point = QPointF(
                rect.left() + rect.width() * percent / 100,
                rect.bottom() - rect.height() * probability,
            )
            path.moveTo(point) if i == 0 else path.lineTo(point)
        painter.setPen(QPen(self._accent, 2.5))
        painter.drawPath(path)


class HistogramChart(_Chart):
    """Counts of the 256 colour values; even values and odd values in two colours."""

    def __init__(self, title: str) -> None:
        super().__init__(title)
        self._counts: Sequence[int] = []

    def set_counts(self, counts: Sequence[int]) -> None:
        self._counts = list(counts)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        rect = self._plot_rect()
        self._draw_frame(painter, rect, [], ["0", "64", "128", "192", "255"])
        if not self._counts:
            return
        peak = max(self._counts) or 1
        width = rect.width() / len(self._counts)
        even = self._accent
        odd = QColor("#e8a33d")
        for value, count in enumerate(self._counts):
            height = rect.height() * count / peak
            painter.fillRect(
                QRectF(rect.left() + value * width, rect.bottom() - height, width, height),
                even if value % 2 == 0 else odd,
            )
