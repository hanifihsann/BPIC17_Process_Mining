"""Single-model discovery and the interactive Petri net workspace."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QPushButton, QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from gui.app_state import ActiveDataset
from gui.widgets.inspector import InspectorSplitter
from gui.widgets.petri_net_view import PetriNetView, layout_petri_net, write_png, write_svg
from gui.widgets.workbench import plain_label, section
from modules.process_discovery import DiscoveredModel, MINERS, SOUNDNESS_LABELS, discover_model, prepare_log


PAGE_KEY = "process_discovery"
QUALITY_KEY = "model_quality"
MINER_GUIDES = {
    MINERS[0]: "Menurunkan model dari relasi langsung antaraktivitas dengan parameter default.",
    MINERS[2]: "Memecah log secara rekursif menjadi pola seperti pilihan, paralel, dan loop.",
    MINERS[1]: "Miner tambahan yang mempertimbangkan frekuensi dan kekuatan hubungan antaraktivitas.",
}


def model_scope(model: DiscoveredModel) -> str:
    metadata = model.prepared.metadata
    scope = "Lifecycle complete" if metadata["lifecycle_filtered"] else "Semua event"
    full = (
        metadata["case_count"] == metadata["source_case_count"]
        and metadata["event_count"] == metadata["source_event_count"]
    )
    if 0 < metadata["case_limit"] < metadata["source_case_count"]:
        working_view = " dari log terfilter" if metadata.get("working_filters") else ""
        return f"{scope} · Subset {metadata['case_limit']:,} case pertama{working_view}"
    return f"{scope} · Log lengkap" if full and not metadata.get("working_filters") else f"{scope} · Log terfilter"


def model_parameters(model: DiscoveredModel) -> str:
    return ", ".join(f"{name} = {value:.2f}" for name, value in model.parameters.items()) or "Default PM4Py"


def model_context(model: DiscoveredModel) -> str:
    metadata = model.prepared.metadata
    return (
        f"{model_scope(model)}   /   {metadata['case_count']:,} dari {metadata['source_case_count']:,} case   /   "
        f"{metadata['event_count']:,} dari {metadata['source_event_count']:,} event   /   "
        f"{metadata['activity_count']:,} aktivitas\n"
        f"{model_parameters(model)}   /   PM4Py {metadata['pm4py_version']}   /   Discovery {model.diagram['duration_seconds']:.3f} dtk"
    )


def secondary_button(text: str, action, description: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("discoveryButton")
    button.setToolTip(description or text)
    button.setAccessibleName(description or text)
    button.clicked.connect(action)
    return button


class ModelPanel(QWidget):
    """Petri net controls, legend, and canvas for a single PM4Py model."""

    def __init__(self, model: DiscoveredModel, geometry, host, *, expanded: bool = False) -> None:
        super().__init__()
        self._model = model
        self._geometry = geometry
        self._host = host
        self._dialog: QDialog | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(7)
        diagram = model.diagram
        self.view = PetriNetView(diagram, geometry=geometry, theme=host.theme)
        host.theme_changed.connect(self.view.set_theme)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(5)
        self.zoom = QLabel("100%")
        self.zoom.setObjectName("zoomReadout")
        self.zoom.setMinimumWidth(43)
        self.zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.zoom.setAccessibleName("Tingkat zoom diagram")
        self.view.zoom_changed.connect(lambda scale: self.zoom.setText(f"{scale}%"))
        toolbar.addWidget(secondary_button("−", lambda: self.view.zoom_by(0.8), "Perkecil diagram"))
        toolbar.addWidget(self.zoom)
        toolbar.addWidget(secondary_button("+", lambda: self.view.zoom_by(1.25), "Perbesar diagram"))
        toolbar.addWidget(secondary_button("Pas layar", self.view.fit_model, "Paskan seluruh diagram ke layar"))
        toolbar.addWidget(secondary_button("100%", self.view.reset_zoom, "Reset zoom ke ukuran asli"))
        toolbar.addStretch()

        self.activity = QComboBox()
        self.activity.setAccessibleName("Fokus ke aktivitas di diagram")
        self.activity.setPlaceholderText("Aktivitas…")
        self.activity.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.activity.setMinimumContentsLength(10)
        self.activity.setMaximumWidth(200)
        self.activity.addItems(sorted({
            node["label"] for node in diagram["nodes"] if node["kind"] == "transition" and not node["silent"]
        }, key=str.casefold))
        self.activity.setEnabled(self.activity.count() > 0)
        self.activity.textActivated.connect(self.view.focus_activity)
        toolbar.addWidget(self.activity, 1)
        if not expanded:
            toolbar.addWidget(secondary_button("Perbesar", self._enlarge, "Buka diagram di jendela besar"))
        self.save_button = secondary_button("Ekspor", self._save, "Simpan seluruh diagram sebagai PNG atau SVG")
        toolbar.addWidget(self.save_button)
        host.operations_available.connect(self.save_button.setEnabled)
        self.save_button.setEnabled(not host.busy)
        layout.addLayout(toolbar)
        layout.addWidget(self.view, 1)
        layout.addWidget(plain_label(
            "Lingkaran = place  ·  Kotak = aktivitas  ·  τ = transisi tak terlihat  ·  "
            "Awal/Akhir = marking dan token", "helpText",
        ))

    def _enlarge(self) -> None:
        if self._dialog is None:
            dialog = QDialog(self)
            dialog.setWindowTitle(f"{self._model.name} · Petri net")
            dialog.setWindowModality(Qt.WindowModality.WindowModal)
            QVBoxLayout(dialog).addWidget(ModelPanel(self._model, self._geometry, self._host, expanded=True))
            self._dialog = dialog
        self._dialog.showMaximized()

    def _save(self) -> None:
        if self._host.busy:
            return
        filename, selected_filter = QFileDialog.getSaveFileName(
            self, "Ekspor diagram Petri net", self._model.name.lower().replace(" ", "_"), "PNG (*.png);;SVG (*.svg)"
        )
        if filename:
            path = Path(filename)
            if path.suffix.lower() not in (".svg", ".png"):
                path = path.with_suffix(".svg" if selected_filter.startswith("SVG") else ".png")
            write = write_svg if path.suffix.lower() == ".svg" else write_png
            snapshot = self.view.snapshot()
            self._host.run_export(PAGE_KEY, f"Simpan {path.name}", lambda: write(snapshot, path))


class ProcessDiscoveryPage(QWidget):
    """Configure one miner and keep the canvas tied to its run."""

    progress_changed = Signal(str)
    evaluation_requested = Signal()

    def __init__(self, host) -> None:
        super().__init__()
        self.setObjectName("processDiscovery")
        self.host = host
        self._prepared = None
        self._model = None
        self._panel = None
        self._running = False
        self._build_ui()
        host.state.dataset_changed.connect(self._dataset_changed)
        host.state.result_changed.connect(self._result_changed)
        host.task_started.connect(self._task_started)
        host.task_failed.connect(self._task_failed)
        host.operations_available.connect(self._sync)
        self.progress_changed.connect(self._show_progress, Qt.ConnectionType.QueuedConnection)
        self._dataset_changed(host.state.dataset)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(9)
        settings = QFrame()
        settings.setObjectName("discoverySettings")
        form = QGridLayout(settings)
        form.setContentsMargins(13, 9, 13, 10)
        form.setHorizontalSpacing(11)
        form.setVerticalSpacing(4)
        self.algorithm = QComboBox()
        for name in (MINERS[0], MINERS[2], MINERS[1]):
            self.algorithm.addItem(name if name != MINERS[1] else f"{name} · tambahan", name)
        self.algorithm.setAccessibleName("Algoritma discovery")

        self.event_scope = QComboBox()
        self.event_scope.addItem("Semua event", "all")
        self.event_scope.addItem("Hanya lifecycle complete", "complete")
        self.event_scope.addItem("Otomatis", "auto")
        self.event_scope.setAccessibleName("Cakupan event")
        self.event_scope.setToolTip("Semua event memakai log penuh. Otomatis memilih complete bila tersedia.")
        self.event_scope.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.event_scope.setMinimumContentsLength(10)

        self.parameter_label = plain_label("Parameter", "discoveryField")
        self.parameters = QStackedWidget()
        self.default_parameter = plain_label("Default PM4Py", "discoveryMetrics")
        self.dependency_threshold = self._threshold(0.5, "Ambang dependency Heuristics")
        self.noise_threshold = self._threshold(0.0, "Ambang noise Inductive")
        for widget in (self.default_parameter, self.noise_threshold, self.dependency_threshold):
            self.parameters.addWidget(widget)
        for column, (title, widget) in enumerate((("Algoritma", self.algorithm), ("Cakupan event", self.event_scope))):
            label = plain_label(title, "discoveryField")
            label.setBuddy(widget)
            form.addWidget(label, 0, column)
            form.addWidget(widget, 1, column)
            form.setColumnStretch(column, 2)
        form.addWidget(self.parameter_label, 0, 2)
        form.addWidget(self.parameters, 1, 2)
        form.setColumnStretch(2, 1)
        self.run_button = QPushButton("Jalankan discovery")
        self.run_button.setObjectName("primaryAction")
        self.run_button.clicked.connect(self._run)
        form.addWidget(self.run_button, 1, 3)
        self.status_label = plain_label("", "helpText")
        self.status_label.setAccessibleName("Status Process Discovery")
        form.addWidget(self.status_label, 2, 0, 1, 2)
        self.case_limit = QSpinBox()
        self.case_limit.setSpecialValueText("Log lengkap")
        self.case_limit.setToolTip("Untuk eksperimen subset, masukkan jumlah case pertama dari urutan file XES. Nol memakai log lengkap.")
        self.case_limit.setAccessibleName("Batas case eksperimen")
        subset = plain_label("Batas case", "discoveryField")
        subset.setBuddy(self.case_limit)
        form.addWidget(subset, 2, 2)
        form.addWidget(self.case_limit, 2, 3)
        root.addWidget(settings)

        self._content = QStackedWidget()
        self._empty, empty = section()
        empty.setContentsMargins(22, 17, 22, 17)
        empty.addStretch(1)
        self._empty_title = plain_label("", "sectionTitle")
        self._empty_text = plain_label("", "helpText")
        empty.addWidget(self._empty_title)
        empty.addWidget(self._empty_text)
        self._open_import = secondary_button("Buka Import Dataset", lambda: self.host.navigate("import"))
        empty.addWidget(self._open_import, alignment=Qt.AlignmentFlag.AlignLeft)
        empty.addStretch(2)
        self._content.addWidget(self._empty)

        self._result = QWidget()
        result = QVBoxLayout(self._result)
        result.setContentsMargins(0, 0, 0, 0)
        result.setSpacing(6)
        self.inspector = InspectorSplitter(collapse_at=920)
        stage, stage_layout = section()
        stage_layout.setContentsMargins(0, 0, 0, 0)
        stage_layout.setSpacing(0)
        heading = QHBoxLayout()
        heading.setContentsMargins(11, 6, 9, 0)
        heading.addWidget(plain_label("Petri net", "analysisHeading"))
        heading.addStretch(1)
        heading.addWidget(self.inspector.toggle)
        stage_layout.addLayout(heading)
        self._canvas = QWidget()
        QVBoxLayout(self._canvas).setContentsMargins(0, 0, 0, 0)
        stage_layout.addWidget(self._canvas, 1)
        self.inspector.addWidget(stage)
        self.details, details_layout = section("Detail eksperimen")
        self.details.setObjectName("inspectorPanel")
        self._details_source = plain_label("", "discoveryMetrics")
        self._evaluation_status = plain_label("Evaluasi belum dijalankan", "helpText")
        details_layout.addWidget(self._details_source)
        self._facts = {}
        facts = QFormLayout()
        facts.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        facts.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for field in ("Cakupan", "Parameter", "Case", "Event", "Aktivitas", "Place", "Transisi", "Arc", "Discovery", "PM4Py"):
            value = plain_label("", "discoveryMetrics")
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._facts[field] = value
            facts.addRow(plain_label(field, "helpText"), value)
        details_layout.addLayout(facts)
        details_layout.addWidget(self._evaluation_status)
        details_layout.addStretch()
        detail_scroll = QScrollArea()
        detail_scroll.setObjectName("modelInspectorScroll")
        detail_scroll.setFrameShape(QFrame.Shape.NoFrame)
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setWidget(self.details)
        self.inspector.attach(detail_scroll)
        self.inspector.setStretchFactor(0, 1)
        result.addWidget(self.inspector, 1)
        line = QHBoxLayout()
        line.setContentsMargins(11, 0, 11, 7)
        self._model_info = plain_label("", "discoveryMetrics")
        line.addWidget(self._model_info, 1)
        self.evaluate_button = QPushButton("Evaluasi model")
        self.evaluate_button.setObjectName("primaryAction")
        self.evaluate_button.clicked.connect(self.evaluation_requested.emit)
        line.addWidget(self.evaluate_button)
        result.addLayout(line)
        self._content.addWidget(self._result)
        root.addWidget(self._content, 1)

        for control in (self.algorithm, self.event_scope):
            control.currentIndexChanged.connect(self._settings_changed)
        for control in (self.dependency_threshold, self.noise_threshold, self.case_limit):
            control.valueChanged.connect(self._settings_changed)

    @staticmethod
    def _threshold(value, name) -> QDoubleSpinBox:
        stepper = QDoubleSpinBox()
        stepper.setRange(0.0, 1.0)
        stepper.setSingleStep(0.05)
        stepper.setValue(value)
        stepper.setAccessibleName(name)
        return stepper

    def _show_empty(self, title: str, message: str, *, import_action: bool = False) -> None:
        self._empty_title.setText(title)
        self._empty_text.setText(message)
        self._open_import.setVisible(import_action)
        self._content.setCurrentWidget(self._empty)
        if self._panel is not None:
            self._canvas.layout().removeWidget(self._panel)
            self._panel.deleteLater()
            self._panel = None

    def _sync(self, ready: bool) -> None:
        self.run_button.setEnabled(ready and self.host.state.dataset is not None)
        for control in (self.algorithm, self.event_scope, self.parameters, self.case_limit):
            control.setEnabled(ready)

    def _dataset_changed(self, dataset: ActiveDataset | None) -> None:
        self._prepared = None
        self._model = None
        self._running = False
        self.case_limit.setRange(0, min(2_147_483_647, dataset.metadata["case_count"]) if dataset else 0)
        self.case_limit.setValue(0)
        self._settings_changed()
        self._sync(not self.host.busy)
        if dataset is None:
            self._show_empty("Siapkan event log", "Impor file XES untuk membangun Petri net.", import_action=True)
        else:
            self._show_empty("Petri net belum tersedia", "Pilih algoritma dan jalankan discovery untuk melihat model.")

    @Slot()
    def _settings_changed(self) -> None:
        self.parameters.setCurrentIndex(self.algorithm.currentIndex())
        name = self.algorithm.currentData()
        self.parameter_label.setText({
            MINERS[0]: "Parameter",
            MINERS[1]: "Dependency",
            MINERS[2]: "Noise threshold",
        }[name])
        self.parameter_label.setBuddy(self.parameters.currentWidget())
        self.status_label.setText(MINER_GUIDES[name])
        if self._prepared is not None and (
            self._prepared.metadata["event_scope"] != self.event_scope.currentData()
            or self._prepared.metadata["case_limit"] != self.case_limit.value()
        ):
            self._prepared = None
        if self._model is not None:
            self.host.state.clear_result(PAGE_KEY)

    @Slot()
    def _run(self) -> None:
        name = self.algorithm.currentData()
        scope = self.event_scope.currentData()
        limit = self.case_limit.value()
        thresholds = {"dependency_threshold": self.dependency_threshold.value(), "noise_threshold": self.noise_threshold.value()}
        cached = self._prepared
        active = self.host.state.dataset

        def operation(dataset: ActiveDataset):
            self.progress_changed.emit("Menyiapkan proyeksi event log…")
            same_projection = cached and (cached.metadata["event_scope"], cached.metadata["case_limit"]) == (scope, limit)
            prepared = cached if dataset is active and same_projection else prepare_log(
                dataset.log, scope, dataset.metadata["file_name"], limit,
                working_filters=tuple(rule.label for rule in dataset.metadata.get("filter_rules", ())),
            )
            self.progress_changed.emit(f"Menjalankan {name}…")
            model = discover_model(prepared, name, **thresholds)
            self.progress_changed.emit("Menyiapkan tata letak Petri net…")
            return model, layout_petri_net(model.diagram)

        self.host.run_task(PAGE_KEY, f"Discovery {name}", operation, remember=False)

    @Slot(str)
    def _task_started(self, key: str) -> None:
        if key == PAGE_KEY:
            self._running = True
            self._show_empty("Menjalankan discovery", "Menyiapkan log dan membangun model dengan PM4Py.")
        elif key == QUALITY_KEY:
            self._evaluation_status.setText("Evaluasi sedang berjalan")

    @Slot(str)
    def _show_progress(self, message: str) -> None:
        if self._running:
            self._empty_text.setText(message)
            self.host.feedback.display(message, "busy")

    @Slot(str, str)
    def _task_failed(self, key: str, message: str) -> None:
        if key == PAGE_KEY:
            self._running = False
            self._show_empty("Model gagal dibuat", message)
        elif key == QUALITY_KEY:
            self._evaluation_status.setText("Evaluasi gagal. Buka Model Quality untuk detail.")

    @Slot(str)
    def _result_changed(self, key: str) -> None:
        if key == QUALITY_KEY:
            evaluation = self.host.state.result(QUALITY_KEY)
            self.evaluate_button.setText("Lihat kualitas model" if evaluation else "Evaluasi model")
            status = SOUNDNESS_LABELS[evaluation.metrics["soundness"]["outcome"]] if evaluation else None
            self._evaluation_status.setText(
                f"{evaluation.completion_label} · {status}" if evaluation else "Evaluasi belum dijalankan"
            )
            return
        if key != PAGE_KEY:
            return
        self.host.state.clear_result(QUALITY_KEY)
        self._running = False
        result = self.host.state.result(PAGE_KEY)
        if result is None:
            self._model = None
            if self.host.state.dataset is not None:
                self._show_empty("Petri net belum tersedia", "Jalankan discovery dengan konfigurasi yang dipilih.")
            return
        model, geometry = result
        self._model = model
        self._prepared = model.prepared
        self._panel = ModelPanel(model, geometry, self.host)
        self._canvas.layout().addWidget(self._panel)
        metadata = model.prepared.metadata
        self._details_source.setText(model.name)
        self._details_source.setToolTip(metadata["source_name"])
        diagram = model.diagram
        for field, value in {
            "Cakupan": model_scope(model), "Parameter": model_parameters(model),
            "Case": f"{metadata['case_count']:,} / {metadata['source_case_count']:,}",
            "Event": f"{metadata['event_count']:,} / {metadata['source_event_count']:,}",
            "Aktivitas": metadata["activity_count"], "Place": diagram["places"],
            "Transisi": f"{diagram['visible_transitions']} berlabel · {diagram['silent_transitions']} τ",
            "Arc": diagram["arcs"], "Discovery": f"{diagram['duration_seconds']:.3f} dtk",
            "PM4Py": metadata["pm4py_version"],
        }.items():
            self._facts[field].setText(str(value))
        marking = ", ".join(
            f"{sum(node[field] for node in diagram['nodes'])} token {label}"
            for field, label in (("initial", "awal"), ("final", "akhir"))
        )
        self._model_info.setText(f"{model.name}  ·  {marking}  ·  Discovery {diagram['duration_seconds']:.3f} dtk")
        self._content.setCurrentWidget(self._result)
