"""Native Studio navigation and compact vector icons."""

from PySide6.QtCore import QEvent, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from gui.styles import RAIL_ACCENT, RAIL_ACTIVE, RAIL_HOVER, RAIL_TEXT


_LABELS = {
    "home": ("Dashboard", "Ringkasan dan grafik dataset aktif"),
    "data": ("Event log", "Impor, statistik, case, peta, varian, dan filter"),
    "process": ("Analisis proses", "Process Discovery dan Model Quality"),
    "preset": ("Latihan BPIC17", "Exercise 11.7, 11.15, 11.18, dan 11.22"),
    "export": ("Ekspor hasil", "Ringkasan, daftar case, dan diagram"),
}


def studio_icon(name: str, color: str) -> QIcon:
    pixmap = QPixmap(44, 44)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(2)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(1.45)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    lines = {
        "home": ((3, 10, 11, 3), (11, 3, 19, 10), (5, 9, 5, 18), (5, 18, 17, 18), (17, 18, 17, 9)),
        "data": ((4, 6, 4, 16), (18, 6, 18, 16), (4, 13, 18, 13)),
        "process": ((6, 11, 15, 11), (15, 11, 15, 6), (15, 11, 15, 16), (15, 6, 18, 6), (15, 16, 18, 16)),
        "preset": ((5, 4, 17, 4), (5, 4, 5, 18), (5, 18, 17, 18), (17, 4, 17, 18),
                   (8, 8, 14, 8), (8, 11, 14, 11), (8, 14, 12, 14)),
        "export": ((11, 3, 11, 14), (7, 10, 11, 14), (11, 14, 15, 10), (4, 15, 4, 18),
                   (4, 18, 18, 18), (18, 18, 18, 15)),
        "collapse": ((4, 4, 18, 4), (18, 4, 18, 18), (18, 18, 4, 18), (4, 18, 4, 4),
                     (8, 4, 8, 18), (14, 8, 11, 11), (11, 11, 14, 14)),
        "expand": ((4, 4, 18, 4), (18, 4, 18, 18), (18, 18, 4, 18), (4, 18, 4, 4),
                   (8, 4, 8, 18), (11, 8, 14, 11), (14, 11, 11, 14)),
    }
    for edge in lines[name]:
        painter.drawLine(*edge)
    if name == "data":
        painter.drawEllipse(QRectF(4, 3, 14, 6))
        painter.drawArc(QRectF(4, 13, 14, 6), 180 * 16, 180 * 16)
    if name == "process":
        painter.drawEllipse(QRectF(2, 9, 4, 4))
        painter.drawEllipse(QRectF(18, 4, 4, 4))
        painter.drawEllipse(QRectF(18, 14, 4, 4))
    painter.end()
    return QIcon(pixmap)


class WorkspaceButton(QToolButton):
    """A native checkable button with a consistent drawing in both rail sizes."""

    def __init__(self, key: str, caption: str, shortcut: str) -> None:
        super().__init__()
        self._caption = caption
        self._label, description = _LABELS[key]
        self._icons = studio_icon(key, RAIL_TEXT), studio_icon(key, RAIL_ACCENT)
        self._expanded = False
        self.setAccessibleName(self._label)
        self.setAccessibleDescription(description)
        self.setToolTip(f"{self._label}\n{description}\n{shortcut}")
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setShortcut(shortcut)
        self.set_expanded(False)

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = expanded
        font = QFont(self.font())
        font.setPixelSize(13 if expanded else 11)
        font.setWeight(QFont.Weight.Medium)
        self.setFont(font)
        self.setFixedHeight(43 if expanded else 53)
        self.setText(self._label if expanded else self._caption)
        self.update()

    def paintEvent(self, event) -> None:
        selected = self.isChecked()
        bounds = self.rect().adjusted(1, 1, -1, -1)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if selected or self.underMouse() or self.isDown():
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(RAIL_ACTIVE if selected else RAIL_HOVER))
                painter.drawRoundedRect(bounds, 7, 7)
            if selected:
                painter.setBrush(QColor(RAIL_ACCENT))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(QRect(2, (self.height() - 16) // 2, 2, 16), 1, 1)
            if self.hasFocus():
                painter.setPen(QPen(QColor(RAIL_ACCENT), 1))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(bounds, 7, 7)

            font = QFont(self.font())
            font.setWeight(QFont.Weight.DemiBold if selected else QFont.Weight.Medium)
            painter.setFont(font)
            painter.setPen(QColor("#ffffff" if selected else RAIL_TEXT))
            icon = self._icons[int(selected)]
            if self._expanded:
                icon.paint(painter, QRect(12, (self.height() - 20) // 2, 20, 20))
                label_rect = self.rect().adjusted(42, 0, -8, 0)
                label = painter.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, label_rect.width())
                painter.drawText(label_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
            else:
                icon.paint(painter, QRect((self.width() - 20) // 2, 6, 20, 20))
                painter.drawText(self.rect().adjusted(0, 25, 0, -4), Qt.AlignmentFlag.AlignCenter, self.text())


class WorkspaceRail(QWidget):
    workspace_requested = Signal(str)
    _COMPACT_WIDTH = 70
    _EXPANDED_WIDTH = 192
    _AUTO_EXPAND_AT = 1120
    _ALLOW_EXPAND_AT = 1000

    def __init__(self, workspaces) -> None:
        super().__init__()
        self.setObjectName("studioRail")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedWidth(self._COMPACT_WIDTH)
        self.setAccessibleName("Workspace utama")
        self._expanded = None
        self._preferred_expanded = None
        self._available_width = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 9, 8, 10)
        layout.setSpacing(5)
        header = QHBoxLayout()
        header.setSpacing(4)
        self.heading = QLabel("Workspace")
        self.heading.setObjectName("railHeading")
        header.addWidget(self.heading)
        header.addStretch(1)
        self.toggle = QToolButton()
        self.toggle.setObjectName("railToggle")
        self.toggle.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.toggle.setFixedSize(34, 34)
        self.toggle.setIconSize(QSize(18, 18))
        self.toggle.setShortcut("Ctrl+Shift+B")
        self.toggle.clicked.connect(self.toggle_expanded)
        self._collapse_icon = studio_icon("collapse", RAIL_TEXT)
        self._expand_icon = studio_icon("expand", RAIL_TEXT)
        header.addWidget(self.toggle)
        header.addStretch(1)
        self._header = header
        layout.addLayout(header)
        layout.addSpacing(5)

        self.buttons = {}
        self._group = QButtonGroup(self)
        for index, (key, title, _) in enumerate(workspaces, 1):
            if key == "preset":
                divider = QFrame()
                divider.setObjectName("railDivider")
                divider.setFixedHeight(1)
                layout.addSpacing(3)
                layout.addWidget(divider)
                layout.addSpacing(3)
            button = WorkspaceButton(key, title, f"Ctrl+{index}")
            button.clicked.connect(lambda checked=False, workspace=key: self.workspace_requested.emit(workspace))
            button.installEventFilter(self)
            self._group.addButton(button)
            self.buttons[key] = button
            layout.addWidget(button)
        layout.addStretch(1)
        self.adapt(0)

    def adapt(self, available_width: int) -> None:
        self._available_width = available_width
        can_expand = available_width >= self._ALLOW_EXPAND_AT
        prefer_expanded = self._preferred_expanded
        if prefer_expanded is None:
            prefer_expanded = available_width >= self._AUTO_EXPAND_AT
        expanded = can_expand and prefer_expanded
        self.toggle.setEnabled(can_expand)
        self.toggle.setVisible(can_expand)
        if self._expanded != expanded:
            self._expanded = expanded
            self.setFixedWidth(self._EXPANDED_WIDTH if expanded else self._COMPACT_WIDTH)
            self.heading.setVisible(expanded)
            self._header.setStretch(3, 0 if expanded else 1)
            self.toggle.setIcon(self._collapse_icon if expanded else self._expand_icon)
            for button in self.buttons.values():
                button.set_expanded(expanded)
        name = "Ringkas sidebar" if expanded else "Perluas sidebar"
        self.toggle.setAccessibleName(name)
        self.toggle.setToolTip(f"{name} · Ctrl+Shift+B")

    def toggle_expanded(self) -> None:
        if self._available_width >= self._ALLOW_EXPAND_AT:
            self._preferred_expanded = not self._expanded
            self.adapt(self._available_width)

    def select(self, key: str) -> None:
        if key in self.buttons:
            self.buttons[key].setChecked(True)
        elif (selected := self._group.checkedButton()) is not None:
            self._group.setExclusive(False)
            selected.setChecked(False)
            self._group.setExclusive(True)

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            buttons = tuple(self.buttons.values())
            if key in (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Home, Qt.Key.Key_End):
                index = buttons.index(watched)
                if key == Qt.Key.Key_Home:
                    target = buttons[0]
                elif key == Qt.Key.Key_End:
                    target = buttons[-1]
                else:
                    direction = -1 if key == Qt.Key.Key_Up else 1
                    target = buttons[(index + direction) % len(buttons)]
                target.setFocus(Qt.FocusReason.TabFocusReason)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                watched.click()
                return True
        return super().eventFilter(watched, event)
