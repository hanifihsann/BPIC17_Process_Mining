"""Process discovery page for comparing three Petri-net miners."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QDialog,
    QFormLayout,
    QGraphicsEllipseItem,
    QGraphicsLineItem,
    QGraphicsPolygonItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from gui.widgets import TaskControls
from modules.process_discovery import discover_process_models


class PetriNetView(QGraphicsView):
    """Draw a compact Petri net without an external Graphviz installation."""

    def __init__(self, model: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        scene = QGraphicsScene(self)
        self.setScene(scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        nodes = model["nodes"]
        edges = model["edges"]
        by_id = {node["id"]: node for node in nodes}
        incoming: dict[str, list[str]] = {node["id"]: [] for node in nodes}
        outgoing: dict[str, list[str]] = {node["id"]: [] for node in nodes}
        for source, target in edges:
            outgoing[source].append(target)
            incoming[target].append(source)

        roots = [n["id"] for n in nodes if n["initial"]]
        roots = roots or [node["id"] for node in nodes if not incoming[node["id"]]]
        levels = {node_id: 0 for node_id in roots}
        queue = list(roots)
        while queue:
            current = queue.pop(0)
            for target in outgoing[current]:
                next_level = levels[current] + 1
                if target not in levels or next_level < levels[target]:
                    levels[target] = next_level
                    queue.append(target)
        max_level = max(levels.values(), default=0)
        for node in nodes:
            levels.setdefault(node["id"], max_level + 1)
        columns: dict[int, list[dict[str, Any]]] = {}
        for node in nodes:
            columns.setdefault(levels[node["id"]], []).append(node)
        positions: dict[str, tuple[float, float]] = {}
        for level, column in columns.items():
            for row, node in enumerate(sorted(column, key=lambda item: item["id"])):
                positions[node["id"]] = (90 + level * 190, 70 + row * 105)

        for source, target in edges:
            x1, y1 = positions[source]
            x2, y2 = positions[target]
            line = QGraphicsLineItem(x1, y1, x2, y2)
            line.setPen(QPen(QBrush(Qt.GlobalColor.darkGray), 1.5))
            line.setZValue(-1)
            line.setToolTip(f"{by_id[source]['label'] or source} → {by_id[target]['label'] or target}")
            scene.addItem(line)
            angle = math.atan2(y2 - y1, x2 - x1)
            tip = QPointF(x2 - 19 * math.cos(angle), y2 - 19 * math.sin(angle))
            wing_a = QPointF(tip.x() - 8 * math.cos(angle - math.pi / 6),
                             tip.y() - 8 * math.sin(angle - math.pi / 6))
            wing_b = QPointF(tip.x() - 8 * math.cos(angle + math.pi / 6),
                             tip.y() - 8 * math.sin(angle + math.pi / 6))
            arrow = QGraphicsPolygonItem(QPolygonF([tip, wing_a, wing_b]))
            arrow.setBrush(QBrush(Qt.GlobalColor.darkGray))
            arrow.setPen(QPen(Qt.PenStyle.NoPen))
            arrow.setZValue(-1)
            scene.addItem(arrow)

        for node in nodes:
            x, y = positions[node["id"]]
            if node["kind"] == "place":
                item = QGraphicsEllipseItem(x - 15, y - 15, 30, 30)
                item.setBrush(QBrush(Qt.GlobalColor.white))
                item.setPen(QPen(QBrush(Qt.GlobalColor.darkBlue), 2))
                token_count = node["initial"] or node["final"]
                if token_count:
                    token = QGraphicsEllipseItem(x - 4, y - 4, 8, 8)
                    token.setBrush(QBrush(Qt.GlobalColor.darkBlue))
                    token.setPen(QPen(Qt.PenStyle.NoPen))
                    token.setZValue(1)
                    scene.addItem(token)
                item.setToolTip(f"Tempat {node['id']} · token awal {node['initial']} · token akhir {node['final']}")
            else:
                width = min(170, max(66, len(node["label"]) * 8 + 24))
                item = QGraphicsRectItem(x - width / 2, y - 19, width, 38)
                item.setBrush(QBrush(Qt.GlobalColor.white))
                item.setPen(QPen(QBrush(Qt.GlobalColor.darkCyan), 2))
                text = QGraphicsTextItem(node["label"])
                text.setDefaultTextColor(Qt.GlobalColor.darkBlue)
                text.setTextWidth(width - 8)
                text.setPos(x - width / 2 + 4, y - 13)
                text.setZValue(1)
                scene.addItem(text)
                item.setToolTip("Transisi tak terlihat (τ)" if node["label"] == "τ" else node["label"])
            scene.addItem(item)
        max_rows = max((len(column) for column in columns.values()), default=1)
        scene.setSceneRect(0, 0, 180 + max(columns.keys(), default=0) * 190, 100 + max_rows * 105)
        self.setMinimumHeight(360)
        self.setBackgroundBrush(QBrush(Qt.GlobalColor.white))

    def zoom_by(self, factor: float) -> None:
        current = self.transform().m11()
        target = max(0.3, min(3.0, current * factor))
        self.scale(target / current, target / current)

    def reset_zoom(self) -> None:
        self.resetTransform()


def _zoom_toolbar(view: PetriNetView, on_expand: Any = None) -> QWidget:
    toolbar = QWidget()
    row = QHBoxLayout(toolbar)
    row.setContentsMargins(0, 0, 0, 0)
    zoom_label = QLabel("100%")

    def update_label() -> None:
        zoom_label.setText(f"{round(view.transform().m11() * 100)}%")

    zoom_out = QPushButton("−")
    zoom_out.setToolTip("Perkecil diagram")
    zoom_out.clicked.connect(lambda: (view.zoom_by(1 / 1.25), update_label()))
    zoom_in = QPushButton("+")
    zoom_in.setToolTip("Perbesar diagram")
    zoom_in.clicked.connect(lambda: (view.zoom_by(1.25), update_label()))
    zoom_reset = QPushButton("Ukuran 100%")
    zoom_reset.clicked.connect(lambda: (view.reset_zoom(), update_label()))
    row.addWidget(QLabel("Zoom:"))
    row.addWidget(zoom_out)
    row.addWidget(zoom_label)
    row.addWidget(zoom_in)
    row.addWidget(zoom_reset)
    if on_expand is not None:
        expand = QPushButton("Buka jendela besar")
        expand.clicked.connect(on_expand)
        row.addWidget(expand)
    row.addStretch(1)
    return toolbar

class ProcessDiscoveryPage(QWidget):
    """Compare Alpha, Heuristic, and Inductive Miner models for one XES log."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.host_window: Any | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        intro = QLabel(
            "Temukan model proses berbentuk Petri net dari dataset XES aktif. "
            "Ketiga miner memakai log dan aktivitas yang sama supaya hasilnya dapat dibandingkan."
        )
        intro.setWordWrap(True)
        root.addWidget(intro)

        settings = QGroupBox("Pengaturan Miner")
        settings_row = QHBoxLayout(settings)
        form = QFormLayout()
        self.dependency_threshold = QDoubleSpinBox()
        self.dependency_threshold.setRange(0.0, 1.0)
        self.dependency_threshold.setSingleStep(0.05)
        self.dependency_threshold.setValue(0.5)
        self.dependency_threshold.setToolTip("Ambang hubungan aktivitas pada Heuristic Miner.")
        self.noise_threshold = QDoubleSpinBox()
        self.noise_threshold.setRange(0.0, 1.0)
        self.noise_threshold.setSingleStep(0.05)
        self.noise_threshold.setValue(0.0)
        self.noise_threshold.setToolTip("Ambang noise untuk Inductive Miner; 0 mempertahankan semua perilaku.")
        form.addRow("Heuristic · dependency threshold", self.dependency_threshold)
        form.addRow("Inductive · noise threshold", self.noise_threshold)
        settings_row.addLayout(form)
        self.task_controls = TaskControls("Jalankan 3 Miner")
        settings_row.addWidget(self.task_controls, 1)
        root.addWidget(settings)

        self.status_label = QLabel("Impor dataset XES untuk memulai process discovery.")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        root.addWidget(self.tabs, 1)
        self._show_message("Belum ada hasil process discovery.")

    def _show_message(self, message: str) -> None:
        self.tabs.clear()
        label = QLabel(message)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tabs.addTab(label, "Hasil")

    def bind_main_window(self, window: Any) -> TaskControls:
        self.host_window = window
        self.task_controls.run_requested.connect(self._run)
        window.state.dataset_changed.connect(self._dataset_changed)
        window.state.result_changed.connect(self._result_changed)
        window.task_failed.connect(self._task_failed)
        if window.state.has_result("process_discovery"):
            self._render(window.state.result("process_discovery"))
        return self.task_controls

    def _dataset_changed(self, _dataset: Any) -> None:
        self._show_message("Dataset berubah. Jalankan ulang ketiga miner untuk membandingkan model.")

    def _run(self) -> None:
        threshold = self.dependency_threshold.value()
        noise = self.noise_threshold.value()
        self.status_label.setText("Alpha, Heuristic, dan Inductive Miner sedang dijalankan…")
        accepted = self.host_window.run_task(
            "process_discovery",
            "Process discovery · 3 miner",
            lambda dataset: discover_process_models(
                dataset.log, dependency_threshold=threshold, noise_threshold=noise
            ),
        )
        if not accepted:
            self.status_label.setText("Impor dataset XES sebelum menjalankan process discovery.")

    def _result_changed(self, page_key: str) -> None:
        if page_key != "process_discovery":
            return
        if self.host_window.state.has_result(page_key):
            self._render(self.host_window.state.result(page_key))
        else:
            self._show_message("Hasil direset. Jalankan kembali ketiga miner.")

    def _task_failed(self, page_key: str, message: str) -> None:
        if page_key == "process_discovery":
            self.status_label.setText(f"Process discovery gagal: {message}")

    def _render(self, result: dict[str, Any]) -> None:
        self.tabs.clear()
        lifecycle = " · memakai event lifecycle complete" if result["lifecycle_filtered"] else ""
        self.status_label.setText(
            f"Dataset: {result['case_count']:,} case · {result['event_count']:,} event · "
            f"{result['activity_count']} aktivitas{lifecycle}"
        )
        for name, model in result["models"].items():
            page = QWidget()
            layout = QVBoxLayout(page)
            stats = QLabel(
                f"{model['places']} tempat · {model['visible_transitions']} aktivitas · "
                f"{model['silent_transitions']} transisi τ · {model['arcs']} arc · "
                f"{model['duration_seconds']:.2f} detik"
            )
            stats.setWordWrap(True)
            layout.addWidget(stats)
            view = PetriNetView(model)
            layout.addWidget(_zoom_toolbar(
                view, lambda _checked=False, current_model=model, model_name=name: self._open_large_view(
                    current_model, model_name
                )
            ))
            layout.addWidget(view, 1)
            self.tabs.addTab(page, name)

        guide = QWidget()
        layout = QVBoxLayout(guide)
        notes = QLabel(
            "Alpha Miner memakai relasi directly-follows: causality, parallel, dan choice. "
            "Materi Alpha menjelaskan keterbatasannya pada loop panjang 1 dan 2, noise, "
            "log tidak lengkap, transisi berlabel sama, dan model yang belum tentu sound.\n\n"
            "Heuristic Miner menggunakan frekuensi serta kekuatan dependency; ambang dapat "
            "menyaring hubungan yang lemah. Inductive Miner memecah log secara rekursif "
            "menjadi pola sequence, parallel, choice, dan loop. Ketiga hasil adalah model "
            "berdasarkan bukti log yang tersedia, jadi keterwakilan dan kelengkapan log tetap penting.\n\n"
            "Lingkaran = place, kotak = aktivitas, τ = transisi tak terlihat, panah = alur token. "
            "Gulir untuk berpindah pada model besar."
        )
        notes.setWordWrap(True)
        notes.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(notes)
        layout.addStretch()
        self.tabs.addTab(guide, "Panduan membaca")

    def _open_large_view(self, model: dict[str, Any], name: str) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(f"{name} · Process Discovery")
        dialog.resize(1250, 800)
        layout = QVBoxLayout(dialog)
        view = PetriNetView(model)
        layout.addWidget(_zoom_toolbar(view))
        layout.addWidget(view, 1)
        dialog.setWindowState(dialog.windowState() | Qt.WindowState.WindowMaximized)
        dialog.exec()

