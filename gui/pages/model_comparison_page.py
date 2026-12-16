"""Discover and evaluate three PM4Py models on one shared log."""

import logging
from threading import Event

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView, QBoxLayout, QFrame, QHeaderView, QHBoxLayout, QListWidget, QPlainTextEdit, QProgressBar, QPushButton,
    QScrollArea, QStyledItemDelegate, QTabWidget, QVBoxLayout, QWidget,
)

from gui.pages.process_discovery_page import ModelPanel
from gui.widgets import DataTable
from gui.widgets.petri_net_view import layout_petri_net
from gui.widgets.workbench import plain_label, section
from modules.process_comparison import activity_relations
from modules.process_discovery import (
    METRICS, MINERS, RETRYABLE_SOUNDNESS, SOUNDNESS_LABELS, SOUNDNESS_TIMEOUT_SECONDS,
    discover_model, evaluate_model, prepare_log, retry_soundness,
)


PAGE_KEY = "model_comparison"
LOGGER = logging.getLogger(__name__)
STRUCTURE = (("places", "Place"), ("visible_transitions", "Visible transition"),
             ("silent_transitions", "Silent transition"), ("arcs", "Arc"))


class SoundnessDelegate(QStyledItemDelegate):
    def __init__(self, table, host) -> None:
        super().__init__(table)
        self.host = host

    def initStyleOption(self, option, index) -> None:
        super().initStyleOption(option, index)
        if index.row() == 0 and index.column() > 0:
            theme = self.host.theme
            color = {
                "Sound": theme.good, "Not Sound": theme.bad, SOUNDNESS_LABELS["ERROR"]: theme.bad,
                SOUNDNESS_LABELS["TIMEOUT"]: theme.warning, SOUNDNESS_LABELS["CANCELLED"]: theme.warning,
            }.get(option.text)
            if color:
                option.palette.setColor(QPalette.ColorRole.Text, QColor(color))
                option.font.setBold(True)


class ModelComparisonPage(QWidget):
    progress = Signal(str)

    def __init__(self, host) -> None:
        super().__init__()
        self.host = host
        self._models = {}
        self._discovery_errors = {}
        self._evaluations = {}
        self._evaluation_errors = {}
        self._running = False
        self._retry_stop = None
        self._build()
        host.state.dataset_changed.connect(self._dataset_changed)
        host.operations_available.connect(self._sync)
        host.task_failed.connect(self._task_failed)
        host.shutdown_requested.connect(self._stop_retry)
        self.progress.connect(self._show_progress, Qt.ConnectionType.QueuedConnection)
        self._dataset_changed(host.state.dataset)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        controls, layout = section()
        controls.setObjectName("analysisLead")
        self.context = plain_label("", "scopeInline")
        self.status = plain_label("", "discoveryMetrics")
        self.settings = plain_label(
            "Semua event pada log aktif. Alpha memakai default PM4Py. Heuristics memakai dependency 0,50. "
            "Inductive memakai noise 0,00 dengan multiprocessing nonaktif.",
            "helpText",
        )
        self.settings.hide()
        settings_button = QPushButton("Parameter miner")
        settings_button.setCheckable(True)
        settings_button.toggled.connect(self.settings.setVisible)
        layout.addWidget(self.context)
        actions = QHBoxLayout()
        self.discover_button = QPushButton("1. Temukan 3 model")
        self.discover_button.clicked.connect(self._discover)
        self.evaluate_button = QPushButton("2. Evaluasi 3 model")
        self.evaluate_button.clicked.connect(self._evaluate)
        actions.addWidget(self.discover_button)
        actions.addWidget(self.evaluate_button)
        actions.addStretch(1)
        actions.addWidget(settings_button)
        layout.addLayout(actions)
        layout.addWidget(self.settings)
        layout.addWidget(self.status)
        self.busy_bar = QProgressBar()
        self.busy_bar.setAccessibleName("Proses perbandingan model sedang berjalan")
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setTextVisible(False)
        self.busy_bar.setFixedHeight(4)
        self.busy_bar.hide()
        layout.addWidget(self.busy_bar)
        root.addWidget(controls)

        self.tabs = QTabWidget()
        self.tabs.tabBar().setObjectName("workspaceTabs")
        self.petronets = QTabWidget()
        self.tabs.addTab(self.petronets, "Petri net")
        structure_outer, structure_layout = self._result_tab("Struktur dan relasi", "Struktur Petri net")
        self.structure = self._matrix()
        structure_layout.addWidget(self.structure)
        relation_panel, relation_layout = section("Relasi aktivitas")
        self.relation_note = plain_label("", "helpText")
        relation_layout.addWidget(self.relation_note)
        self.relation_columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        picker_column = QVBoxLayout()
        self.activity_picker = QListWidget()
        self.activity_picker.setObjectName("relationActivities")
        self.activity_picker.setAccessibleName("Aktivitas yang dibandingkan")
        self.activity_picker.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.activity_picker.setMinimumHeight(108)
        self.activity_picker.setMaximumHeight(168)
        self.activity_picker.itemSelectionChanged.connect(lambda: self._sync(not self.host.busy))
        picker_column.addWidget(self.activity_picker)
        self.relate_button = QPushButton("Analisis relasi dan sorot")
        self.relate_button.clicked.connect(self._relate)
        picker_column.addWidget(self.relate_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.relation_columns.addLayout(picker_column, 1)
        self.relations = self._matrix()
        self.relations.setFixedHeight(200)
        self.relations.hide()
        self.relation_columns.addWidget(self.relations, 3)
        relation_layout.addLayout(self.relation_columns)
        structure_outer.addWidget(relation_panel)
        structure_outer.addStretch()
        quality_outer, quality_layout = self._result_tab("Kualitas", "Soundness dan metrik")
        self.quality_intro = plain_label("", "helpText")
        quality_layout.addWidget(self.quality_intro)
        self.quality = self._matrix()
        self.quality.setItemDelegate(SoundnessDelegate(self.quality, self.host))
        self.host.theme_changed.connect(lambda _: self.quality.viewport().update())
        quality_actions = QHBoxLayout()
        self.retry_button = QPushButton("Ulangi soundness tanpa batas waktu")
        self.retry_button.setObjectName("primaryAction")
        self.retry_button.clicked.connect(self._retry_soundness)
        self.stop_button = QPushButton("Hentikan pemeriksaan")
        self.stop_button.clicked.connect(self._stop_retry)
        self.diagnostics_button = QPushButton("Diagnostik PM4Py")
        self.diagnostics_button.setCheckable(True)
        quality_actions.addWidget(self.retry_button)
        quality_actions.addWidget(self.stop_button)
        quality_actions.addStretch(1)
        quality_actions.addWidget(self.diagnostics_button)
        quality_layout.addLayout(quality_actions)
        quality_layout.addWidget(self.quality)
        self.retry_hint = plain_label("", "presetNotice")
        quality_layout.addWidget(self.retry_hint)
        self.diagnostics = QPlainTextEdit()
        self.diagnostics.setAccessibleName("Diagnostik evaluasi ketiga model")
        self.diagnostics.setReadOnly(True)
        self.diagnostics.setFixedHeight(112)
        self.diagnostics_button.toggled.connect(self._toggle_diagnostics)
        quality_layout.addWidget(self.diagnostics)
        quality_outer.addStretch()
        root.addWidget(self.tabs, 1)

    def _result_tab(self, name: str, heading: str) -> tuple[QVBoxLayout, QVBoxLayout]:
        scroll = QScrollArea()
        scroll.setObjectName("modelComparisonScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("modelComparisonBody")
        scroll.setWidget(body)
        outer = QVBoxLayout(body)
        outer.setContentsMargins(0, 10, 0, 0)
        panel, layout = section(heading)
        outer.addWidget(panel)
        self.tabs.addTab(scroll, name)
        return outer, layout

    @staticmethod
    def _matrix() -> DataTable:
        table = DataTable(("Parameter", *MINERS))
        table.setObjectName("comparisonMatrix")
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(104)
        table.verticalHeader().setMinimumSectionSize(32)
        table.setShowGrid(False)
        table.setWordWrap(True)
        return table

    @staticmethod
    def _fit_matrix(table: DataTable) -> None:
        table.resizeRowsToContents()
        height = table.horizontalHeader().sizeHint().height() + table.verticalHeader().length() + 2 * table.frameWidth()
        if table.horizontalHeader().length() > table.viewport().width():
            height += table.horizontalScrollBar().sizeHint().height()
        table.setFixedHeight(height)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "quality"):
            self.relation_columns.setDirection(
                QBoxLayout.Direction.TopToBottom if event.size().width() < 800
                else QBoxLayout.Direction.LeftToRight
            )
            self._fit_matrix(self.structure)
            self._fit_matrix(self.quality)

    def _dataset_changed(self, dataset) -> None:
        self._stop_retry()
        self._retry_stop = None
        self._running = False
        self._models = {}
        self._discovery_errors = {}
        self._evaluations = {}
        self._evaluation_errors = {}
        if dataset:
            meta = dataset.metadata
            scope = "log terfilter" if meta.get("filter_rules") else "log sumber"
            self.context.setText(f"{meta['file_name']} · {meta['case_count']:,} case · {meta['event_count']:,} event · {scope}")
            self.status.setText("Temukan model untuk membuka Petri net Alpha, Heuristics, dan Inductive.")
        else:
            self.context.setText("Belum ada log aktif")
            self.status.setText("Impor XES untuk membandingkan ketiga miner.")
        self._render_models()
        self._sync(not self.host.busy)

    def _sync(self, ready: bool) -> None:
        self.discover_button.setEnabled(ready and self.host.state.dataset is not None)
        self.evaluate_button.setEnabled(ready and bool(self._models))
        self.activity_picker.setEnabled(ready and bool(self._models))
        self.relate_button.setEnabled(ready and len(self.activity_picker.selectedItems()) >= 2)
        self.retry_button.setEnabled(ready)
        self.stop_button.setEnabled(self._retry_stop is not None and not self._retry_stop.is_set())
        self.busy_bar.setVisible(self._running)
        for button, primary in (
            (self.discover_button, not self._models),
            (self.evaluate_button, bool(self._models) and not self._evaluations),
        ):
            role = "primaryAction" if primary else ""
            if button.objectName() != role:
                button.setObjectName(role)
                button.style().unpolish(button)
                button.style().polish(button)

    def _start(self, description, operation, publish, *, tab: int) -> bool:
        if not self.host.run_task(PAGE_KEY, description, operation, remember=False, on_result=publish):
            return False
        self._running = True
        self.status.setText(f"{description} sedang berjalan…")
        self.tabs.setCurrentIndex(tab)
        self._sync(False)
        return True

    def _discover(self) -> None:
        def run(dataset):
            prepared = prepare_log(
                dataset.log, "all", dataset.metadata["file_name"],
                working_filters=tuple(rule.label for rule in dataset.metadata.get("filter_rules", ())),
            )
            models, errors = {}, {}
            for index, name in enumerate(MINERS, start=1):
                self.progress.emit(f"Model {index} dari {len(MINERS)} · Menemukan {name}…")
                try:
                    model = discover_model(prepared, name)
                    models[name] = model, layout_petri_net(model.diagram)
                except Exception as error:
                    LOGGER.exception("Discovery %s gagal", name)
                    errors[name] = str(error)
            return models, errors

        self._start("Discovery tiga model", run, self._publish_models, tab=0)

    def _publish_models(self, result) -> None:
        self._running = False
        self._models, self._discovery_errors = result
        self._evaluations, self._evaluation_errors = {}, {}
        self._render_models()
        self.tabs.setCurrentIndex(0)
        version = next(iter(self._models.values()))[0].prepared.metadata["pm4py_version"] if self._models else ""
        note = " Detail kegagalan tersedia pada tab miner." if self._discovery_errors else ""
        summary = (f"{len(self._models)} dari 3 model tersedia dengan PM4Py {version}. "
                   "Buka Petri net atau lanjutkan ke evaluasi." if version else "Discovery gagal untuk ketiga miner.")
        self.status.setText(summary + note)

    def _render_models(self) -> None:
        while self.petronets.count():
            widget = self.petronets.widget(0)
            self.petronets.removeTab(0)
            widget.deleteLater()
        for name in MINERS:
            result = self._models.get(name)
            if result:
                model, geometry = result
                widget = ModelPanel(model, geometry, self.host)
            else:
                widget, layout = section()
                layout.addWidget(plain_label(self._discovery_errors.get(name, "Model belum dijalankan."), "helpText"))
                layout.addStretch(1)
            self.petronets.addTab(widget, name)
        rows = [(caption, *(self._models[name][0].diagram[key] if name in self._models else "N/A"
                            for name in MINERS)) for key, caption in STRUCTURE]
        self.structure.set_rows(rows)
        self._fit_matrix(self.structure)
        self.activity_picker.clear()
        self.activity_picker.addItems(sorted({
            transition.label for model, _ in self._models.values()
            for transition in model.net.transitions if transition.label is not None
        }, key=str.casefold))
        self.relations.set_rows([])
        self.relations.hide()
        self.relation_note.setText(
            "Pilih minimal dua aktivitas untuk membandingkan relasinya dan menyorotnya pada Petri net."
            if self.activity_picker.count() else "Jalankan discovery untuk memilih aktivitas dari model."
        )
        self._render_quality()

    def _relate(self) -> None:
        labels = tuple(sorted(item.text() for item in self.activity_picker.selectedItems()))
        if len(labels) < 2:
            return
        models = {name: model for name, (model, _) in self._models.items()}

        def run(_dataset):
            analyses = {}
            for name, model in models.items():
                self.progress.emit(f"Menganalisis relasi pada {name}…")
                analyses[name] = activity_relations(model, labels)
            return analyses

        self._start("Analisis relasi", run, lambda analyses: self._publish_relations(labels, analyses), tab=1)

    def _publish_relations(self, labels, analyses) -> None:
        self._running = False
        relations = {}
        joint = {}
        for name, analysis in analyses.items():
            note = " · jangkauan terbatas" if analysis.truncated else ""
            for item in analysis.pairs:
                relations.setdefault((item.first, item.second), {})[name] = item.relation + note
            joint[name] = "Dapat aktif bersama" if analysis.jointly_enabled else f"Belum ditemukan{note}"
        rows = [
            (f"{first} / {second}", *(by_miner.get(name, "N/A") for name in MINERS))
            for (first, second), by_miner in relations.items()
        ]
        if len(labels) > 2:
            rows.append(("Semua aktivitas terpilih", *(joint.get(name, "N/A") for name in MINERS)))
        self.relations.set_rows(rows)
        self.relations.resizeRowsToContents()
        self.relations.show()
        for index in range(self.petronets.count()):
            panel = self.petronets.widget(index)
            if isinstance(panel, ModelPanel):
                panel.view.highlight_activities(labels)
        self.relation_note.setText(f"Aktivitas yang dianalisis dan disorot · {', '.join(labels)}")
        self.status.setText("Analisis relasi selesai. Sorotan tersedia di tab Petri net.")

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

        self._start("Evaluasi 3 model", run, self._publish_quality, tab=2)

    def _publish_quality(self, result) -> None:
        self._running = False
        self._evaluations, self._evaluation_errors = result
        self._render_quality()
        self.status.setText(f"Evaluasi selesai untuk {len(self._evaluations)} dari 3 model. Buka diagnostik untuk detail PM4Py.")

    def _pending_soundness(self) -> dict:
        return {
            name: result for name, result in self._evaluations.items()
            if result.metrics["soundness"]["outcome"] in RETRYABLE_SOUNDNESS
        }

    def _retry_soundness(self) -> None:
        pending = self._pending_soundness()
        if not pending or self.host.busy:
            return
        stop = Event()

        def run(_dataset):
            updates = {}
            for name, result in pending.items():
                if stop.is_set():
                    break
                self.progress.emit(f"{name} · Memeriksa soundness tanpa batas waktu…")
                updates[name] = retry_soundness(result, stop.is_set)
            return updates

        if self._start("Pemeriksaan ulang soundness", run, self._publish_retry, tab=2):
            self._retry_stop = stop
            self._render_quality()
            self._sync(False)
            self.stop_button.setFocus()

    def _stop_retry(self) -> None:
        if self._retry_stop is not None:
            self._retry_stop.set()
            self.stop_button.setEnabled(False)
            self.status.setText("Menghentikan pemeriksaan soundness…")

    def _publish_retry(self, updates) -> None:
        stopped = self._retry_stop is not None and self._retry_stop.is_set()
        self._retry_stop = None
        self._running = False
        self._evaluations.update(updates)
        self._render_quality()
        self.status.setText(
            "Pemeriksaan soundness dihentikan. Skor yang sudah dihitung tetap tersedia."
            if stopped else "Pemeriksaan ulang selesai. Lihat hasil pada baris Soundness."
        )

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
        self._fit_matrix(self.quality)
        self.quality_intro.setText(
            "Model dievaluasi pada log yang sama. Empat metrik ditampilkan pada skala 0–1."
            if self._evaluations else
            f"Setelah discovery, klik Evaluasi 3 model. Soundness diperiksa hingga {SOUNDNESS_TIMEOUT_SECONDS} detik per model."
        )
        pending = self._pending_soundness()
        retrying = self._retry_stop is not None
        self.retry_hint.setText(
            "PM4Py sedang memeriksa model kembali. Anda dapat menghentikannya kapan saja."
            if retrying else
            f"{', '.join(pending)} belum memiliki kesimpulan soundness. Ulangi pemeriksaan untuk model tersebut. "
            "Empat skor yang sudah dihitung tetap tersedia."
        )
        self.retry_hint.setVisible(bool(pending) or retrying)
        self.retry_button.setVisible(bool(pending) and not retrying)
        self.stop_button.setVisible(retrying)
        self.diagnostics.setPlainText("\n\n".join(notes))
        self.diagnostics_button.setVisible(bool(notes))
        self.diagnostics.setVisible(bool(notes) and self.diagnostics_button.isChecked())

    def _show_progress(self, message: str) -> None:
        if self._running and (self._retry_stop is None or not self._retry_stop.is_set()):
            self.status.setText(message)

    def _toggle_diagnostics(self, visible: bool) -> None:
        self.diagnostics.setVisible(visible)
        if visible:
            self.tabs.widget(2).ensureWidgetVisible(self.diagnostics)

    def _task_failed(self, key: str, message: str) -> None:
        if key == PAGE_KEY:
            self._retry_stop = None
            self._running = False
            self._render_quality()
            self.status.setText(f"Proses gagal. {message}")
