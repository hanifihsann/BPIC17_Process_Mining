"""Interactive directly-follows map with frequency-weighted paths."""

from collections import defaultdict
from math import hypot, sqrt

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from gui.styles import LIGHT, Theme
from modules.log_workspace import ProcessProfile, Relation


NODE_WIDTH = 178
NODE_HEIGHT = 64


class FlowMapView(QGraphicsView):
    selection_changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("flowMap")
        self.setAccessibleName("Peta proses langsung diikuti")
        self.setMinimumHeight(150)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.theme = LIGHT
        self._fit = True
        self._press = QPoint()
        self.profile: ProcessProfile | None = None
        self.activities: tuple[str, ...] = ()
        self.relations: tuple[Relation, ...] = ()
        self._selection = None
        self._items = {}
        self._arrows = {}
        self._metric = "frequency"
        self._update_background()

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self._update_background()
        self._draw()

    def _update_background(self) -> None:
        self.setBackgroundBrush(QColor(self.theme.canvas))

    def set_profile(
        self, profile: ProcessProfile | None, limit: int, path_limit: int, metric: str = "frequency",
    ) -> None:
        self.profile = profile
        self._metric = metric
        self._selection = None
        self._fit = True
        if profile is None:
            self.activities, self.relations = (), ()
        else:
            ranked = sorted(profile.activities, key=lambda name: (-profile.activities[name], name))
            self.activities = tuple(ranked[:limit])
            visible = set(self.activities)
            links = tuple(
                relation for relation in profile.relations
                if relation.source in visible and relation.target in visible
            )
            if metric == "wait":
                links = sorted(links, key=lambda link: -(link.mean_wait_seconds or 0))
            self.relations = tuple(links[:path_limit])
        self._draw()
        self.fit_map()

    def _draw(self) -> None:
        self._items.clear()
        self._arrows.clear()
        scene = self.scene()
        scene.clear()
        if self.profile is None or not self.activities:
            scene.setSceneRect(QRectF())
            return

        columns = min(5, max(1, round(sqrt(len(self.activities)))))
        ordered = sorted(self.activities, key=lambda name: (self.profile.mean_positions[name], name))
        rows = (len(ordered) + columns - 1) // columns
        positions = {}
        for index, name in enumerate(ordered):
            column, row = divmod(index, rows)
            stagger = 0 if column % 2 == 0 else 27
            positions[name] = QPointF(column * 246, row * 103 + stagger)

        peak = self._edge_value(self.relations[0]) if self.relations else 0
        pair_lanes = defaultdict(int)
        for relation in self.relations:
            source, target = positions[relation.source], positions[relation.target]
            lane = pair_lanes[relation.source]
            pair_lanes[relation.source] += 1
            share = self._edge_value(relation) / peak if peak else 0
            self._draw_relation(relation, source, target, share, lane)

        max_frequency = max(self.profile.activities[name] for name in positions)
        for name, point in positions.items():
            self._draw_node(name, point, self.profile.activities[name] / max_frequency)
        scene.setSceneRect(scene.itemsBoundingRect().adjusted(-36, -32, 36, 32))
        self.highlight(self._selection)

    def _edge_value(self, relation: Relation) -> float:
        return (relation.mean_wait_seconds or 0) if self._metric == "wait" else relation.frequency

    def _draw_relation(self, relation: Relation, source: QPointF, target: QPointF, share: float, lane: int) -> None:
        same_column = source.x() == target.x()
        direction = 1 if target.x() >= source.x() else -1
        port = min(lane, 5) * 6 - 14
        half = NODE_WIDTH / 2
        start = source + QPointF(direction * half, port)
        if same_column:
            end = target + QPointF(half, 16)
            curve = 66 + min(lane, 4) * 7
            control_start, control_end = start + QPointF(curve, -8), end + QPointF(curve, 8)
        else:
            end = target - QPointF(direction * half, port * 0.5)
            curve = min(abs(end.x() - start.x()) * 0.44, 122)
            control_start = start + QPointF(direction * curve, 0)
            control_end = end - QPointF(direction * curve, 0)
        path = QPainterPath(start)
        path.cubicTo(control_start, control_end, end)
        color = QColor(self.theme.warning if self._metric == "wait" else self.theme.chart)
        color.setAlphaF(0.25 + 0.63 * sqrt(share))
        pen = QPen(color, 1.25 + 3.2 * sqrt(share))
        if direction < 0:
            pen.setStyle(Qt.PenStyle.DashLine)
        arc = self.scene().addPath(path, pen)
        arc.setZValue(-1)
        key = "relation", relation.source, relation.target
        arc.setData(0, key)
        arc.setToolTip(f"{relation.source} → {relation.target}\n{relation.frequency:,} kemunculan")
        self._items[key] = arc, pen
        tangent = end - path.pointAtPercent(0.97)
        length = hypot(tangent.x(), tangent.y())
        if length:
            unit = tangent / length
            base = end - unit * 9
            normal = QPointF(-unit.y(), unit.x()) * 4
            arrow = self.scene().addPolygon(
                QPolygonF([end, base + normal, base - normal]),
                QPen(Qt.PenStyle.NoPen), QBrush(color),
            )
            arrow.setData(0, key)
            arrow.setZValue(-0.5)
            self._arrows[key] = arrow

    def _draw_node(self, name: str, point: QPointF, share: float) -> None:
        left, top = point.x() - NODE_WIDTH / 2, point.y() - NODE_HEIGHT / 2
        box = QPainterPath()
        box.addRoundedRect(QRectF(left, top, NODE_WIDTH, NODE_HEIGHT), 8, 8)
        pen = QPen(QColor(self.theme.border), 1.3)
        node = self.scene().addPath(box, pen, QBrush(QColor(self.theme.surface)))
        key = ("activity", name)
        self._items[key] = node, pen
        node.setData(0, key)
        node.setToolTip(name)

        label_font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        label = QFontMetrics(label_font).elidedText(name, Qt.TextElideMode.ElideRight, NODE_WIDTH - 24)
        count = self.profile.activities[name]
        for raw, font, color, y in (
            (label, label_font, self.theme.ink, 8),
            (f"{count:,} event", QFont("Segoe UI", 9), self.theme.muted, 31),
        ):
            text = self.scene().addSimpleText(raw, font)
            text.setBrush(QColor(color))
            text.setPos(left + 12, top + y)
            text.setData(0, key)
            text.setToolTip(name)

        indicator = self.scene().addRect(
            left + 12, top + NODE_HEIGHT - 9, max(5, (NODE_WIDTH - 24) * share), 3,
            QPen(Qt.PenStyle.NoPen), QBrush(QColor(self.theme.chart)),
        )
        indicator.setData(0, key)

    def highlight(self, key) -> None:
        previous = self._items.get(self._selection)
        if previous:
            previous[0].setPen(previous[1])
        self._selection = tuple(key) if key is not None else None
        for edge, arrow in self._arrows.items():
            related = not self._selection or edge == self._selection or (
                self._selection[0] == "activity" and self._selection[1] in edge[1:]
            )
            opacity = 1.0 if related else 0.4
            self._items[edge][0].setOpacity(opacity)
            arrow.setOpacity(opacity)
        current = self._items.get(self._selection)
        if current:
            pen = QPen(current[1])
            pen.setColor(QColor(self.theme.accent))
            pen.setWidthF(pen.widthF() + 2)
            current[0].setPen(pen)

    def fit_map(self) -> None:
        self._fit = True
        if self.scene().items() and self.viewport().width() > 10 and self.viewport().height() > 10:
            self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            if self.transform().m11() > 1.2:
                self.setTransform(self.transform().scale(1.2 / self.transform().m11(), 1.2 / self.transform().m11()))

    def zoom_by(self, factor: float) -> None:
        self._fit = False
        scale = self.transform().m11()
        requested = min(3.0, max(0.14, scale * factor))
        self.scale(requested / scale, requested / scale)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._fit:
            QTimer.singleShot(0, self, self.fit_map)

    def wheelEvent(self, event) -> None:
        self.zoom_by(1.16 if event.angleDelta().y() > 0 else 1 / 1.16)
        event.accept()

    def mousePressEvent(self, event) -> None:
        self._press = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        point = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton and (point - self._press).manhattanLength() < 5:
            item = self.itemAt(point)
            key = item.data(0) if item is not None else None
            if key is not None:
                self.selection_changed.emit(tuple(key))
        super().mouseReleaseEvent(event)
