"""Small, batched Qt plots for the active event log."""

from PySide6.QtCore import QEvent, QRect, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QToolTip, QWidget

from gui.styles import LIGHT, Theme


DURATION_LABELS = ("<1", "1–<7", "7–<30", "30–<90", "≥90")


class LogChart(QWidget):
    def __init__(self, name: str, *, vertical: bool = False) -> None:
        super().__init__()
        self.setMinimumHeight(178)
        self.setAccessibleName(name)
        self._vertical = vertical
        self._theme = LIGHT
        self._data = ()
        self._targets = []

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def set_data(self, data) -> None:
        self._data = tuple(data)
        self.setAccessibleDescription(", ".join(f"{name}, {count:,}" for name, count in self._data))
        self.update()

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            for rect, message in self._targets:
                if rect.contains(event.pos()):
                    QToolTip.showText(event.globalPos(), message, self, rect)
                    return True
            QToolTip.hideText()
            return True
        return super().event(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        self._targets.clear()
        if not self._data or not any(value for _, value in self._data):
            painter.setPen(QColor(self._theme.muted))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Data belum tersedia")
        elif self._vertical:
            self._duration(painter)
        else:
            self._activity(painter)
        painter.end()

    def _activity(self, painter: QPainter) -> None:
        metrics = painter.fontMetrics()
        name_width = min(170, int(self.width() * 0.40))
        count_width = metrics.horizontalAdvance(f"{max(count for _, count in self._data):,}") + 10
        left, top = name_width + 9, 4
        plot_width = max(1, self.width() - left - count_width - 8)
        scale = plot_width / max(count for _, count in self._data)
        row_height = (self.height() - 2 * top) // len(self._data)
        for row, (name, count) in enumerate(self._data):
            y = top + row * row_height
            rect = QRect(0, y, self.width(), row_height)
            painter.setPen(QColor(self._theme.ink))
            painter.drawText(QRect(0, y, name_width, row_height), Qt.AlignmentFlag.AlignVCenter,
                             metrics.elidedText(name, Qt.TextElideMode.ElideRight, name_width))
            painter.fillRect(left, y + (row_height - 8) // 2, plot_width, 8, QColor(self._theme.inset))
            painter.fillRect(left, y + (row_height - 8) // 2, round(count * scale), 8, QColor(self._theme.chart))
            painter.drawText(QRect(self.width() - count_width, y, count_width, row_height),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, f"{count:,}")
            self._targets.append((rect, f"{name} · {count:,} event"))

    def _duration(self, painter: QPainter) -> None:
        maximum = max(count for _, count in self._data)
        metrics = painter.fontMetrics()
        axis = metrics.horizontalAdvance(f"{maximum:,}") + 9
        baseline = self.height() - 25
        slot = max(1, (self.width() - axis - 4) // len(self._data))
        height = max(1, baseline - 12)
        for value in sorted({0, maximum // 2, maximum}):
            y = baseline - round(height * value / maximum)
            painter.setPen(QColor(self._theme.border))
            painter.drawLine(axis, y, self.width(), y)
            painter.setPen(QColor(self._theme.muted))
            painter.drawText(QRect(0, y - 8, axis - 6, 16),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{value:,}")
        for column, (label, count) in enumerate(self._data):
            x = axis + column * slot
            bar = round(height * count / maximum)
            painter.fillRect(x + slot // 5, baseline - bar, max(1, slot * 3 // 5), bar, QColor(self._theme.chart))
            painter.setPen(QColor(self._theme.ink))
            painter.drawText(QRect(x, baseline + 5, slot, 17), Qt.AlignmentFlag.AlignCenter, label)
            self._targets.append((QRect(x, 0, slot, self.height()), f"{label} hari · {count:,} case"))
