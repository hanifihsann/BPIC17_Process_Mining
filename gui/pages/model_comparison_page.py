"""Discover and evaluate three PM4Py models on one shared log."""

import logging

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHeaderView, QHBoxLayout, QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout, QWidget

from gui.pages.process_discovery_page import ModelPanel
from gui.widgets import DataTable
from gui.widgets.petri_net_view import layout_petri_net
from gui.widgets.workbench import plain_label, section
from modules.bpic2012 import FOCUS_ACTIVITIES
from modules.process_comparison import activity_relations
from modules.process_discovery import (
    METRICS, MINERS, SOUNDNESS_LABELS, SOUNDNESS_TIMEOUT_SECONDS, discover_model, evaluate_model, prepare_log,
)


PAGE_KEY = "model_comparison"
LOGGER = logging.getLogger(__name__)
STRUCTURE = (("places", "Place"), ("visible_transitions", "Visible transition"),
             ("silent_transitions", "Silent transition"), ("arcs", "Arc"))


class ModelComparisonPage(QWidget):
    progress = Signal(str)

    def __init__(self, host) -> None:
        super().__init__()
        self.host = host
        self._models = {}
        self._discovery_errors = {}
        self._evaluations = {}
        self._evaluation_errors = {}
        self._build()
        host.state.dataset_changed.connect(self._dataset_changed)
        host.operations_available.connect(self._sync)
        host.task_failed.connect(self._task_failed)
        self.progress.connect(self._show_progress, Qt.ConnectionType.QueuedConnection)
        self._dataset_changed(host.state.dataset)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        controls, layout = section()
        self.context = plain_label("", "scopeInline")
        self.status = plain_label("", "helpText")
        self.settings = plain_label(
            "Seluruh log aktif · Default PM4Py · Heuristics dependency 0,50 · Inductive noise 0,00 · "
            f"Multiprocessing Inductive nonaktif · Soundness maksimal {SOUNDNESS_TIMEOUT_SECONDS} detik per miner.",
            "helpText",
        )
        layout.addWidget(self.context)
        layout.addWidget(self.settings)
        actions = QHBoxLayout()
        self.discover_button = QPushButton("Temukan 3 model")
        self.discover_button.setObjectName("primaryAction")
        self.discover_button.clicked.connect(self._discover)
        self.evaluate_button = QPushButton("Evaluasi 3 model")
        self.evaluate_button.clicked.connect(self._evaluate)
        actions.addWidget(self.discover_button)
        actions.addWidget(self.evaluate_button)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addWidget(self.status)
        root.addWidget(controls)

        self.tabs = QTabWidget()
        self.petronets = QTabWidget()
        self.tabs.addTab(self.petronets, "Petri net")
        self.structure = self._matrix()
        self.tabs.addTab(self.structure, "Struktur dan relasi")
        quality_box, quality_layout = section()
        self.quality = self._matrix()
        self.diagnostics = QPlainTextEdit()
        self.diagnostics.setAccessibleName("Diagnostik evaluasi ketiga model")
        self.diagnostics.setReadOnly(True)
        self.diagnostics.setMaximumHeight(110)
        quality_layout.addWidget(self.quality, 1)
        quality_layout.addWidget(self.diagnostics)
        self.tabs.addTab(quality_box, "Kualitas")
        root.addWidget(self.tabs, 1)

    @staticmethod
    def _matrix() -> DataTable:
        table = DataTable(("Parameter", *MINERS))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setWordWrap(True)
        return table

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "structure"):
            self.structure.resizeRowsToContents()
            self.quality.resizeRowsToContents()

    def _dataset_changed(self, dataset) -> None:
        self._models = {}
        self._discovery_errors = {}
        self._evaluations = {}
        self._evaluation_errors = {}
        if dataset:
            meta = dataset.metadata
            scope = "log terfilter" if meta.get("filter_rules") else "berkas aktif"
            self.context.setText(f"{meta['file_name']} · {meta['case_count']:,} case · {meta['event_count']:,} event · {scope}")
            self.status.setText("Jalankan discovery untuk membuat model Alpha, Heuristics, dan Inductive.")
        else:
            self.context.setText("Belum ada log aktif")
            self.status.setText("Impor XES untuk membandingkan ketiga miner.")
        self._render_models()
        self._sync(not self.host.busy)

    def _sync(self, ready: bool) -> None:
        self.discover_button.setEnabled(ready and self.host.state.dataset is not None)
        self.evaluate_button.setEnabled(ready and bool(self._models))

    def _discover(self) -> None:
        def run(dataset):
            prepared = prepare_log(
                dataset.log, "all", dataset.metadata["file_name"],
                working_filters=tuple(rule.label for rule in dataset.metadata.get("filter_rules", ())),
            )
            models, errors = {}, {}
            for name in MINERS:
                self.progress.emit(f"Menemukan model {name}…")
                try:
                    model = discover_model(prepared, name)
                    analysis = activity_relations(model, FOCUS_ACTIVITIES) if any(
                        transition.label in FOCUS_ACTIVITIES for transition in model.net.transitions
                    ) else None
                    models[name] = model, layout_petri_net(model.diagram), analysis
                except Exception as error:
                    LOGGER.exception("Discovery %s gagal", name)
                    errors[name] = str(error)
            return models, errors

        self.host.run_task(PAGE_KEY, "Discovery tiga model", run, remember=False, on_result=self._publish_models)

    def _publish_models(self, result) -> None:
        self._models, self._discovery_errors = result
        self._evaluations, self._evaluation_errors = {}, {}
        self._render_models()
        self.tabs.setCurrentIndex(0)
        version = next(iter(self._models.values()))[0].prepared.metadata["pm4py_version"] if self._models else ""
        note = " Detail kegagalan tersedia pada tab miner." if self._discovery_errors else ""
        summary = f"{len(self._models)}/3 model tersedia · PM4Py {version}." if version else "Discovery gagal untuk ketiga miner."
        self.status.setText(summary + note)

    def _render_models(self) -> None:
        while self.petronets.count():
            widget = self.petronets.widget(0)
            self.petronets.removeTab(0)
            widget.deleteLater()
        for name in MINERS:
            result = self._models.get(name)
            if result:
                model, geometry, analysis = result
                widget = ModelPanel(model, geometry, self.host)
                if analysis:
                    highlight = QPushButton("Sorot A_APPROVED, A_REGISTERED, dan A_ACTIVATED")
                    highlight.clicked.connect(lambda _checked=False, view=widget.view: view.highlight_activities(FOCUS_ACTIVITIES))
                    widget.layout().insertWidget(0, highlight, 0, Qt.AlignmentFlag.AlignLeft)
            else:
                widget, layout = section()
                layout.addWidget(plain_label(self._discovery_errors.get(name, "Model belum dijalankan."), "helpText"))
                layout.addStretch(1)
            self.petronets.addTab(widget, name)
        rows = [(caption, *(self._models[name][0].diagram[key] if name in self._models else "N/A"
                            for name in MINERS)) for key, caption in STRUCTURE]
        relations = {}
        joint = {}
        for name, (_, _, analysis) in self._models.items():
            if analysis is None:
                continue
            note = " · jangkauan terbatas" if analysis.truncated else ""
            for item in analysis.pairs:
                relations.setdefault((item.first, item.second), {})[name] = item.relation + note
            joint[name] = "Tiga aktivitas dapat firing bersama" if analysis.jointly_enabled else f"Belum ditemukan{note}"
        rows.extend((f"{first} / {second}", *(by_miner.get(name, "N/A") for name in MINERS))
                    for (first, second), by_miner in relations.items())
        if joint:
            rows.append(("Ketiga aktivitas bersama", *(joint.get(name, "N/A") for name in MINERS)))
        self.structure.set_rows(rows)
        self.structure.resizeRowsToContents()
        self._render_quality()

    def _evaluate(self) -> None:
        models = {name: result[0] for name, result in self._models.items()}

        def run(_dataset):
            evaluations, errors = {}, {}
            for name, model in models.items():
                self.progress.emit(f"Mengevaluasi {name}…")
                try:
                    evaluations[name] = evaluate_model(model, lambda message: self.progress.emit(f"{name} · {message}"))
                except Exception as error:
                    LOGGER.exception("Evaluasi %s gagal", name)
                    errors[name] = str(error)
            return evaluations, errors

        if self.host.run_task(PAGE_KEY, "Evaluasi tiga model", run, remember=False, on_result=self._publish_quality):
            self.tabs.setCurrentIndex(2)

    def _publish_quality(self, result) -> None:
        self._evaluations, self._evaluation_errors = result
        self._render_quality()
        self.status.setText("Tabel kualitas tersedia. Baca keterangan untuk status N/A dan model yang gagal.")

    def _render_quality(self) -> None:
        parameters = (("soundness", "Soundness"), *((key, label) for key, (label, _) in METRICS.items()))
        notes = []
        rows = []
        for key, label in parameters:
            row = [label]
            for name in MINERS:
                result = self._evaluations.get(name)
                if result is None:
                    error = self._evaluation_errors.get(name) or self._discovery_errors.get(name)
                    row.append("N/A" if error else "Belum dievaluasi")
                    if key == "soundness" and error:
                        notes.append(f"{name} · {error}")
                    continue
                metric = result.metrics[key]
                row.append(SOUNDNESS_LABELS[metric["outcome"]] if key == "soundness"
                           else (f"{metric['value']:.6f}" if metric["value"] is not None else "N/A"))
                details = metric.get("error") or metric.get("diagnostics")
                if details:
                    notes.append(f"{name} · {label}\n{details}")
            rows.append(tuple(row))
        self.quality.set_rows(rows)
        self.quality.resizeRowsToContents()
        self.diagnostics.setPlainText("\n\n".join(notes))
        self.diagnostics.setVisible(bool(notes))

    def _show_progress(self, message: str) -> None:
        if self.host.busy:
            self.status.setText(message)

    def _task_failed(self, key: str, message: str) -> None:
        if key == PAGE_KEY:
            self.status.setText(message)
