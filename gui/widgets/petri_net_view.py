"""Zoomable Petri-net canvas and image export for desktop discovery."""

from __future__ import annotations

from collections import defaultdict, deque
from math import hypot, sqrt
from pathlib import Path
from typing import Any

from PySide6.QtCore import QIODevice, QPointF, QRectF, QSaveFile, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QGraphicsRectItem, QGraphicsScene, QGraphicsView


CANVAS = "#f5f8fa"
INK = "#193442"
STROKE = "#587687"
TEAL = "#1c617e"
FINISH = "#7a4672"
LAYER_GAP = 53
ROW_GAP = 102
PLACE_RADIUS = 17
TRANSITION_HALF_WIDTH = 89
TRANSITION_HALF_HEIGHT = 23


def _positions(
    nodes: dict[str, Any], incoming: dict[str, list[str]], outgoing: dict[str, list[str]]
) -> dict[str, QPointF]:
    """Layer connected paths and keep detached places and cycles visible."""
    levels: dict[str, int] = {}
    seeds = [key for key, node in nodes.items() if node["initial"]]
    seeds.extend(key for key in nodes if not incoming[key] and key not in seeds)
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
        for position, key in enumerate(column):
            points[key] = QPointF(x, (position - (len(column) - 1) / 2) * ROW_GAP)
        previous_width = width
    return points


def _add_text(scene: QGraphicsScene, text: str, x: float, y: float, color: str, size: int, bold: bool = False):
    item = scene.addSimpleText(text, QFont("Segoe UI", size, QFont.Weight.DemiBold if bold else QFont.Weight.Normal))
    item.setBrush(QColor(color))
    item.setPos(x - item.boundingRect().width() / 2, y - item.boundingRect().height() / 2)
    return item


class PetriNetView(QGraphicsView):
    """Render markings and directions, with fit, zoom, and drag navigation."""

    zoom_changed = Signal(int)

    def __init__(self, model: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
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
        self.setBackgroundBrush(QColor(CANVAS))
        self.setMinimumSize(110, 72)
        self._draw(model)

    def _draw(self, model: dict[str, Any]) -> None:
        scene = self.scene()
        nodes = {node["id"]: node for node in model["nodes"]}
        incoming: dict[str, list[str]] = {key: [] for key in nodes}
        outgoing: dict[str, list[str]] = {key: [] for key in nodes}
        for source, target in model["edges"]:
            outgoing[source].append(target)
            incoming[target].append(source)
        points = _positions(nodes, incoming, outgoing)

        def port(node_id: str, peers: list[str], peer: str, side: int) -> QPointF:
            center = points[node_id]
            node = nodes[node_id]
            place = node["kind"] == "place"
            spread = 11 if place else 30
            neighbors = sorted(set(peers), key=lambda item: (points[item].y(), item))
            offset = spread * (neighbors.index(peer) / max(1, len(neighbors) - 1) - 0.5) if len(neighbors) > 1 else 0
            half_width = sqrt(PLACE_RADIUS ** 2 - offset ** 2) if place else (
                20 if node["silent"] else TRANSITION_HALF_WIDTH
            )
            return QPointF(center.x() + side * half_width, center.y() + offset)

        for source, target in model["edges"]:
            dx = points[target].x() - points[source].x()
            same_layer = dx == 0
            direction = 1 if dx >= 0 else -1
            start = port(source, outgoing[source], target, direction)
            end = port(target, incoming[target], source, direction if same_layer else -direction)
            bend = 106 if same_layer else max(32, abs(end.x() - start.x()) * 0.43)
            path = QPainterPath(start)
            path.cubicTo(
                start + QPointF(direction * bend, 0),
                end + QPointF((direction if same_layer else -direction) * bend, 0),
                end,
            )
            edge = scene.addPath(path, QPen(QColor(STROKE), 1.5))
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
                    QPen(Qt.PenStyle.NoPen), QBrush(QColor(STROKE)),
                )
                arrow.setZValue(-1)
            if weight != 1:
                midpoint = path.pointAtPercent(0.48)
                _add_text(scene, str(weight), midpoint.x(), midpoint.y() - 10, STROKE, 8, True)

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
        color = TEAL if initial else FINISH if final else STROKE
        r = PLACE_RADIUS
        item = scene.addEllipse(
            x - r, y - r, 2 * r, 2 * r, QPen(QColor(color), 2),
            QBrush(QColor("#e4f1f6" if initial else "#f5e9f1" if final else "#ffffff")),
        )
        item.setToolTip(f"Place {node['id']} · token awal {initial} · token akhir {final}")
        if initial:
            if initial == 1:
                scene.addEllipse(x - 4, y - 4, 8, 8, QPen(Qt.PenStyle.NoPen), QBrush(QColor(TEAL)))
            else:
                _add_text(scene, str(initial), x, y, TEAL, 9, True)
        if final:
            scene.addEllipse(x - 11, y - 11, 22, 22, QPen(QColor(FINISH), 1.2))
        markings = [f"{label} {count}" for label, count in (("Awal", initial), ("Akhir", final)) if count]
        if markings:
            _add_text(scene, " · ".join(markings), x, y + 30, color, 8, True)

    def _draw_transition(self, node: dict[str, Any], center: QPointF) -> None:
        scene = self.scene()
        x, y = center.x(), center.y()
        if node["silent"]:
            item = scene.addRect(x - 20, y - 14, 40, 28, QPen(QColor(STROKE), 1.4), QBrush(QColor("#e5edf2")))
            _add_text(scene, "τ", x, y, INK, 10, True)
            item.setToolTip("Transisi tak terlihat (τ)")
            return

        width, height = TRANSITION_HALF_WIDTH * 2, TRANSITION_HALF_HEIGHT * 2
        item = scene.addRect(x - width / 2, y - height / 2, width, height,
                             QPen(QColor(TEAL), 1.4), QBrush(QColor("#ffffff")))
        self._activity_items[node["label"]].append(item)
        item.setToolTip(node["label"])
        text = scene.addText(node["label"], QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        text.setDefaultTextColor(QColor(INK))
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
        for item in self._highlighted:
            item.setPen(QPen(QColor(TEAL), 1.4))
            item.setBrush(QBrush(QColor("#ffffff")))
        self._highlighted = self._activity_items.get(label, [])
        if not self._highlighted:
            return
        for item in self._highlighted:
            item.setPen(QPen(QColor(TEAL), 3))
            item.setBrush(QBrush(QColor("#e4f1f6")))
        self.reset_zoom()
        self.centerOn(self._highlighted[0])

    def save_png(self, path: Path) -> None:
        """Export the full scene with a bounded raster size and atomic write."""
        bounds = self.sceneRect()
        longest_side = max(bounds.width(), bounds.height(), 1)
        scale = min(2, 4096 / longest_side)
        width, height = max(1, round(bounds.width() * scale)), max(1, round(bounds.height() * scale))
        image = QImage(width, height, QImage.Format.Format_RGB32)
        image.fill(QColor(CANVAS))
        painter = QPainter(image)
        try:
            painter.setRenderHints(self.renderHints())
            self.scene().render(painter, QRectF(0, 0, width, height), bounds)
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
