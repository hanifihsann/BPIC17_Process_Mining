"""Resizable analytical panel with a compact layout fallback."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QToolButton, QWidget


class InspectorSplitter(QSplitter):
    def __init__(self, *, collapse_at: int = 960) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self.setChildrenCollapsible(False)
        self.setHandleWidth(5)
        self._panel = None
        self._collapse_at = collapse_at
        self._override = None
        self._visible = None
        self._width = 252
        self.toggle = QToolButton()
        self.toggle.setText("Inspector")
        self.toggle.setCheckable(True)
        self.toggle.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.toggle.setToolTip("Tampilkan atau sembunyikan inspector")
        self.toggle.setAccessibleName(self.toggle.toolTip())
        self.toggle.clicked.connect(self.set_inspector_visible)

    def attach(self, panel: QWidget) -> None:
        self._panel = panel
        panel.setMinimumWidth(176)
        self.addWidget(panel)
        self.setStretchFactor(self.count() - 1, 0)
        self._apply()

    def set_inspector_visible(self, visible: bool) -> None:
        self._override = visible
        self._apply()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply()

    def _apply(self) -> None:
        if self._panel is None:
            return
        visible = self.width() >= self._collapse_at if self._override is None else self._override
        if visible == self._visible:
            return
        self._visible = visible
        current = self.sizes()
        if not visible and current and current[-1]:
            self._width = current[-1]
        self._panel.setVisible(visible)
        self.toggle.setChecked(visible)
        if visible:
            target = min(max(210, self._width), max(210, self.width() // 3))
            active = max(1, self.width() - target)
            ratio = max(1, sum(current[:-1]))
            main = [round(size * active / ratio) for size in current[:-1]]
            self.setSizes([*main, target])
