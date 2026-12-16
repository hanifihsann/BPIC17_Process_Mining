"""Zoomable Petri-net canvas and image export for desktop discovery."""

from __future__ import annotations

from collections import defaultdict, deque
from math import ceil, floor, hypot, sqrt
from pathlib import Path
from typing import Any

from PySide6.QtCore import QIODevice, QPoint, QPointF, QRect, QRectF, QSaveFile, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen, QPicture, QPolygonF, QTransform
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import QGraphicsRectItem, QGraphicsScene, QGraphicsView


from gui.styles import LIGHT, Theme
LAYER_GAP = 53
ROW_GAP = 14
PLACE_RADIUS = 17
TRANSITION_HALF_WIDTH = 89
TRANSITION_HALF_HEIGHT = 23


def _positions(
    nodes: dict[str, Any], incoming: dict[str, list[str]], outgoing: dict[str, list[str]]
) -> dict[str, QPointF]:
    """Layer connected paths and keep detached places and cycles visible."""
    levels: dict[str, int] = {}
    seeds = [key for key, node in nodes.items() if node["initial"] or not incoming[key]]
    levels.update(dict.fromkeys(seeds, 0))
    queue = deque(seeds)
    for seed in (None, *nodes):
        if seed is not None:
            if seed in levels:
                continue
            levels[seed] = 0
            queue.append(seed)
        while queue:
            current = queue.popleft()
            for target in outgoing[current]:
                if target not in levels:
                    levels[target] = levels[current] + 1
                    queue.append(target)

    columns = defaultdict(list)
    for key, level in levels.items():
        columns[level].append(key)

    points = {}
    x, previous_width = 0, 0
    for level, column in sorted(columns.items()):
        def predecessor_y(key: str) -> tuple[float, str]:
            ys = [points[parent].y() for parent in incoming[key] if parent in points]
            return (sum(ys) / len(ys) if ys else 0, key)

        column.sort(key=predecessor_y)
        width = max(
            PLACE_RADIUS if nodes[key]["kind"] == "place" else 20 if nodes[key]["silent"] else TRANSITION_HALF_WIDTH
            for key in column
        )
        if level:
            x += previous_width + LAYER_GAP + width
        heights = []
        for key in column:
            node = nodes[key]
            if node["kind"] == "place":
                heights.append(58 if node["initial"] or node["final"] else PLACE_RADIUS * 2)
            else:
                heights.append(28 if node["silent"] else TRANSITION_HALF_HEIGHT * 2)
        y = -(sum(heights) + ROW_GAP * (len(column) - 1)) / 2
        for key, height in zip(column, heights):
            points[key] = QPointF(x, y + height / 2)
            y += height + ROW_GAP
        previous_width = width
    return points


def layout_petri_net(model: dict[str, Any]) -> tuple:
    """Calculate layout and edge ports without creating GUI objects."""
    nodes = {node["id"]: node for node in model["nodes"]}
    incoming = {key: [] for key in nodes}
    outgoing = {key: [] for key in nodes}
    for source, target in model["edges"]:
        outgoing[source].append(target)
        incoming[target].append(source)
    points = _positions(nodes, incoming, outgoing)

    def ports(adjacency: dict[str, list[str]]) -> dict[tuple[str, str], float]:
        offsets = {}
        for key, peers in adjacency.items():
            neighbors = sorted(set(peers), key=lambda item: (points[item].y(), item))
            spread = 11 if nodes[key]["kind"] == "place" else 30
            for index, peer in enumerate(neighbors):
                offsets[key, peer] = spread * (index / (len(neighbors) - 1) - 0.5) if len(neighbors) > 1 else 0
        return offsets

    return points, ports(outgoing), ports(incoming)


def _add_text(scene: QGraphicsScene, text: str, x: float, y: float, color: str, size: int, bold: bool = False):
    item = scene.addSimpleText(text, QFont("Segoe UI", size, QFont.Weight.DemiBold if bold else QFont.Weight.Normal))
    item.setBrush(QColor(color))
    item.setPos(x - item.boundingRect().width() / 2, y - item.boundingRect().height() / 2)
    return item


class PetriNetView(QGraphicsView):
    """Render markings and directions, with fit, zoom, and drag navigation."""

    zoom_changed = Signal(int)

    def __init__(self, model: dict[str, Any], parent=None, *, geometry: tuple | None = None, theme: Theme = LIGHT) -> None:
        super().__init__(parent)
        self.setObjectName("petriView")
        self._theme = theme
        self._diagram = model
        self._geometry = geometry or layout_petri_net(model)
        self._active_labels: tuple[str, ...] = ()
        self._fit_active = True
        self._activity_items: dict[str, list[QGraphicsRectItem]] = defaultdict(list)
        self._highlighted: list[QGraphicsRectItem] = []
        self.setScene(QGraphicsScene(self))
        self.setAccessibleName("Diagram Petri net")
        self.setAccessibleDescription("Gunakan tombol panah untuk menggulir atau Ctrl dan roda mouse untuk zoom.")
        self.setToolTip("Seret diagram untuk menggeser. Ctrl + roda mouse untuk zoom.")
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setMinimumSize(110, 72)
        self._draw(model, self._geometry)

    def set_theme(self, theme: Theme) -> None:
        if theme == self._theme:
            return
        self._theme = theme
        center = self.mapToScene(self.viewport().rect().center())
        self._activity_items.clear()
        self._highlighted.clear()
        self.scene().clear()
        self._draw(self._diagram, self._geometry)
        self.highlight_activities(self._active_labels)
        if self._fit_active:
            self.fit_model()
        else:
            self.centerOn(center)
        self.viewport().update()

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, QColor(self._theme.canvas))
        step = 24 * max(1, ceil(0.7 / max(self.transform().m11(), 0.001)))
        painter.setPen(QPen(QColor(self._theme.border), 0))
        left = floor(rect.left() / step) * step
        top = floor(rect.top() / step) * step
        points = [
            QPointF(x, y)
            for x in range(left, ceil(rect.right()), step)
            for y in range(top, ceil(rect.bottom()), step)
        ]
        if points:
            painter.drawPoints(QPolygonF(points))

    def _draw(self, model: dict[str, Any], geometry: tuple) -> None:
        scene = self.scene()
        nodes = {node["id"]: node for node in model["nodes"]}
        points, outgoing, incoming = geometry

        def port(node_id: str, offset: float, side: int) -> QPointF:
            center = points[node_id]
            node = nodes[node_id]
            place = node["kind"] == "place"
            half_width = sqrt(PLACE_RADIUS ** 2 - offset ** 2) if place else (
                20 if node["silent"] else TRANSITION_HALF_WIDTH
            )
            return QPointF(center.x() + side * half_width, center.y() + offset)

        for source, target in model["edges"]:
            dx = points[target].x() - points[source].x()
            same_layer = dx == 0
            direction = 1 if dx >= 0 else -1
            start = port(source, outgoing[source, target], direction)
            end = port(target, incoming[target, source], direction if same_layer else -direction)
            bend = 106 if same_layer else max(32, abs(end.x() - start.x()) * 0.43)
            path = QPainterPath(start)
            path.cubicTo(
                start + QPointF(direction * bend, 0),
                end + QPointF((direction if same_layer else -direction) * bend, 0),
                end,
            )
            edge = scene.addPath(path, QPen(QColor(self._theme.muted), 1.5))
            edge.setZValue(-2)
            weight = model["arc_weights"].get((source, target), 1)
            edge.setToolTip(f"{nodes[source]['label']} → {nodes[target]['label']} · bobot {weight}")
            near_end = path.pointAtPercent(0.965)
            vector = end - near_end
            length = hypot(vector.x(), vector.y())
            if length:
                unit = vector / length
                base = end - unit * 10
                normal = QPointF(-unit.y(), unit.x()) * 4
                arrow = scene.addPolygon(
                    QPolygonF([end, base + normal, base - normal]),
                    QPen(Qt.PenStyle.NoPen), QBrush(QColor(self._theme.muted)),
                )
                arrow.setZValue(-1)
            if weight != 1:
                midpoint = path.pointAtPercent(0.48)
                _add_text(scene, str(weight), midpoint.x(), midpoint.y() - 10, self._theme.muted, 8, True)

        for key, node in nodes.items():
            if node["kind"] == "place":
                self._draw_place(node, points[key])
            else:
                self._draw_transition(node, points[key])
        scene.setSceneRect(scene.itemsBoundingRect().adjusted(-35, -30, 35, 32))

    def _draw_place(self, node: dict[str, Any], center: QPointF) -> None:
        scene = self.scene()
        x, y = center.x(), center.y()
        initial, final = node["initial"], node["final"]
        color = self._theme.accent if initial else self._theme.good if final else self._theme.muted
        r = PLACE_RADIUS
        item = scene.addEllipse(
            x - r, y - r, 2 * r, 2 * r, QPen(QColor(color), 2),
            QBrush(QColor(self._theme.selection if initial else self._theme.inset if final else self._theme.surface)),
        )
        item.setToolTip(f"Place {node['id']} · token awal {initial} · token akhir {final}")
        if initial:
            if initial == 1:
                scene.addEllipse(x - 4, y - 4, 8, 8, QPen(Qt.PenStyle.NoPen), QBrush(QColor(self._theme.accent)))
            else:
                _add_text(scene, str(initial), x, y, self._theme.accent, 9, True)
        if final:
            scene.addEllipse(x - 11, y - 11, 22, 22, QPen(QColor(self._theme.good), 1.2))
        markings = [f"{label} {count}" for label, count in (("Awal", initial), ("Akhir", final)) if count]
        if markings:
            _add_text(scene, " · ".join(markings), x, y + 30, color, 8, True)

    def _draw_transition(self, node: dict[str, Any], center: QPointF) -> None:
        scene = self.scene()
        x, y = center.x(), center.y()
        if node["silent"]:
            item = scene.addRect(x - 20, y - 14, 40, 28, QPen(QColor(self._theme.muted), 1.4), QBrush(QColor(self._theme.inset)))
            _add_text(scene, "τ", x, y, self._theme.ink, 10, True)
            item.setToolTip("Transisi tak terlihat (τ)")
            return

        width, height = TRANSITION_HALF_WIDTH * 2, TRANSITION_HALF_HEIGHT * 2
        item = scene.addRect(x - width / 2, y - height / 2, width, height,
                             QPen(QColor(self._theme.accent), 1.4), QBrush(QColor(self._theme.surface)))
        self._activity_items[node["label"]].append(item)
        item.setToolTip(node["label"])
        text = scene.addText(node["label"], QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        text.setDefaultTextColor(QColor(self._theme.ink))
        text.setTextWidth(width - 10)
        option = text.document().defaultTextOption()
        option.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text.document().setDefaultTextOption(option)
        if text.boundingRect().height() > height:
            label = QFontMetrics(text.font()).elidedText(
                node["label"], Qt.TextElideMode.ElideRight, int(width - 20)
            )
            text.setPlainText(label)
        text.setPos(x - (width - 10) / 2, y - text.boundingRect().height() / 2)
        text.setToolTip(node["label"])

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._fit_active:
            QTimer.singleShot(0, self, self.fit_model)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._fit_active and self.scene() is not None:
            self.fit_model()

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(1.18 ** (event.angleDelta().y() / 120))
            event.accept()
        else:
            super().wheelEvent(event)

    def fit_model(self) -> None:
        bounds = self.sceneRect()
        if bounds.width() <= 0 or bounds.height() <= 0:
            return
        self._fit_active = False
        self._set_scrollbars(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        viewport = self.viewport().rect()
        scale = min(1, (viewport.width() - 8) / bounds.width(), (viewport.height() - 8) / bounds.height())
        if scale <= 0:
            return
        self._set_scale(scale)
        self.centerOn(bounds.center())
        self._fit_active = True

    def _set_scale(self, scale: float) -> None:
        self.setTransform(QTransform.fromScale(scale, scale))
        self.zoom_changed.emit(round(scale * 100))

    def _set_scrollbars(self, policy: Qt.ScrollBarPolicy) -> None:
        self.setHorizontalScrollBarPolicy(policy)
        self.setVerticalScrollBarPolicy(policy)

    def zoom_by(self, factor: float) -> None:
        self._fit_active = False
        self._set_scrollbars(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        current = self.transform().m11()
        self._set_scale(max(min(0.06, current), min(4.0, current * factor)))

    def reset_zoom(self) -> None:
        self._fit_active = False
        self._set_scrollbars(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._set_scale(1.0)

    def focus_activity(self, label: str) -> None:
        """Find the selected label at a readable zoom level."""
        self.highlight_activities((label,))
        if self._highlighted:
            self.reset_zoom()
            self.centerOn(self._highlighted[0])

    def highlight_activities(self, labels: tuple[str, ...]) -> None:
        self._active_labels = labels
        for item in self._highlighted:
            item.setPen(QPen(QColor(self._theme.accent), 1.4))
            item.setBrush(QBrush(QColor(self._theme.surface)))
        self._highlighted = [item for label in labels for item in self._activity_items.get(label, ())]
        if not self._highlighted:
            return
        for item in self._highlighted:
            item.setPen(QPen(QColor(self._theme.accent), 3))
            item.setBrush(QBrush(QColor(self._theme.selection)))

    def snapshot(self) -> tuple[QPicture, QSize]:
        """Record draw commands on the scene thread for off-thread raster export."""
        bounds = self.sceneRect()
        longest_side = max(bounds.width(), bounds.height(), 1)
        scale = min(2, 4096 / longest_side)
        width, height = max(1, round(bounds.width() * scale)), max(1, round(bounds.height() * scale))
        picture = QPicture()
        painter = QPainter(picture)
        try:
            painter.setRenderHints(self.renderHints())
            target = QRectF(0, 0, width, height)
            painter.fillRect(target, QColor(self._theme.canvas))
            self.scene().render(painter, target, bounds)
        finally:
            painter.end()
        return picture, QSize(width, height)

    def save_png(self, path: Path) -> None:
        write_png(self.snapshot(), path)


def write_png(snapshot: tuple[QPicture, QSize], path: Path) -> None:
    """Rasterize and atomically write a snapshot without accessing the scene."""
    picture, size = snapshot
    image = QImage(size, QImage.Format.Format_RGB32)
    if image.isNull():
        raise OSError("Qt gagal menyiapkan gambar Petri net.")
    image.fill(QColor(LIGHT.canvas))
    painter = QPainter(image)
    try:
        painter.drawPicture(0, 0, picture)
    finally:
        painter.end()
    target = QSaveFile(str(path))
    if not target.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(target.errorString())
    if not image.save(target, "PNG"):
        target.cancelWriting()
        raise OSError("Qt gagal menulis diagram PNG.")
    if not target.commit():
        raise OSError(target.errorString())

def write_svg(snapshot: tuple[QPicture, QSize], path: Path) -> None:
    """Write native vector drawing commands with an atomic replacement."""
    picture, size = snapshot
    target = QSaveFile(str(path))
    if not target.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(target.errorString())
    generator = QSvgGenerator()
    generator.setOutputDevice(target)
    generator.setSize(size)
    generator.setViewBox(QRect(QPoint(0, 0), size))
    generator.setTitle("Petri net · Process Intelligence Studio")
    painter = QPainter()
    if not painter.begin(generator):
        target.cancelWriting()
        raise OSError("Qt gagal menyiapkan diagram SVG.")
    try:
        painter.drawPicture(0, 0, picture)
    finally:
        painter.end()
    if not target.commit():
        raise OSError(target.errorString())
