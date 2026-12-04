"""Process Discovery workspace for comparing three Petri-net models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from gui.widgets import DataTable, TaskControls
from gui.widgets.petri_net_view import PetriNetView
from modules.process_discovery import MINERS, discover_process_models


PAGE_KEY = "process_discovery"
MINER_GUIDES = {
    "Alpha Miner": "Membentuk model dari relasi langsung antaraktivitas. Loop pendek dan noise dapat memengaruhi hasil.",
    "Heuristics Miner": "Memakai frekuensi dan kekuatan hubungan antaraktivitas. Ambang dependency menyaring hubungan yang lemah.",
    "Inductive Miner": "Membagi perilaku secara rekursif menjadi urutan, pilihan, paralel, dan loop.",
}


def _label(text: str = "", role: str = "") -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if role:
        label.setObjectName(role)
    return label


def _metric_text(metric: dict[str, Any] | None) -> str:
    """Format a metric result while preserving N/A failures."""
    if not metric or metric.get("status") == "N/A" or "value" not in metric:
        return "N/A"
    value = metric["value"]
    return str(value) if isinstance(value, str) else f"{float(value):.4f}"


class ModelPanel(QWidget):
    """One model with canvas controls and accessible textual counts."""

    def __init__(self, name: str, model: dict[str, Any], *, expanded: bool = False) -> None:
        super().__init__()
        self._name = name
        self._model = model
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 10)
        layout.setSpacing(7)

        metrics = _label(
            f"{model['places']} place  ·  {model['visible_transitions']} transisi berlabel  ·  "
            f"{model['silent_transitions']} τ  ·  {model['arcs']} arc  ·  {model['duration_seconds']:.2f} dtk",
            "discoveryMetrics",
        )
        metrics.setToolTip(MINER_GUIDES[name])
        evaluation = model.get("evaluation", {})
        quality = "  ·  ".join(
            f"{label}: {_metric_text(evaluation.get(key))}"
            for key, label in (
                ("soundness", "Soundness"),
                ("fitness", "Fitness"),
                ("precision", "Precision"),
                ("generalization", "Generalization"),
                ("simplicity", "Simplicity"),
            )
        )
        quality_label = _label(quality, "discoveryQuality")
        quality_label.setToolTip("Semua nilai dihitung melalui fungsi evaluasi bawaan PM4Py.")
        self.view = PetriNetView(model)
        activity = QComboBox()
        activity.setAccessibleName("Fokus ke aktivitas di diagram")
        activity.setPlaceholderText("Fokus aktivitas…")
        activity.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        activity.setMinimumContentsLength(11)
        activity.setMaximumWidth(240)
        activity.addItems(sorted({
            node["label"] for node in model["nodes"] if node["kind"] == "transition" and not node["silent"]
        }, key=str.casefold))
        activity.setEnabled(activity.count() > 0)
        activity.textActivated.connect(self.view.focus_activity)
        heading = QHBoxLayout()
        heading.addWidget(metrics, 1)
        heading.addWidget(activity)
        layout.addLayout(heading)
        layout.addWidget(quality_label)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(5)
        self.zoom = QLabel()
        self.zoom.setMinimumWidth(40)
        self.zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.zoom_changed.connect(lambda scale: self.zoom.setText(f"{scale}%"))
        self.zoom.setText("100%")

        zoom_out = self._button("−", "Perkecil diagram", lambda: self.view.zoom_by(1 / 1.25))
        zoom_in = self._button("+", "Perbesar diagram", lambda: self.view.zoom_by(1.25))
        zoom_out.setFixedWidth(31)
        zoom_in.setFixedWidth(31)
        toolbar.addWidget(zoom_out)
        toolbar.addWidget(self.zoom)
        toolbar.addWidget(zoom_in)
        toolbar.addWidget(self._button("Pas layar", "Paskan seluruh diagram ke layar", self.view.fit_model))
        toolbar.addWidget(self._button("100%", "Tampilkan diagram pada ukuran 100%", self.view.reset_zoom))
        toolbar.addStretch()
        if not expanded:
            toolbar.addWidget(self._button("Jendela besar", "Buka diagram di jendela besar", self._enlarge))
        toolbar.addWidget(self._button("Simpan PNG", "Simpan gambar seluruh diagram", self._save))
        layout.addLayout(toolbar)
        layout.addWidget(self.view, 1)
        legend = _label(
            "Lingkaran: place  ·  Kotak: aktivitas  ·  τ: transisi tak terlihat  ·  "
            "Awal/Akhir: marking",
            "helpText",
        )
        layout.addWidget(legend)
        self._dialog: QDialog | None = None

    @staticmethod
    def _button(text: str, accessible_name: str, action) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("discoveryButton")
        button.setAccessibleName(accessible_name)
        button.setToolTip(accessible_name)
        button.clicked.connect(action)
        return button

    def _enlarge(self) -> None:
        if self._dialog is None:
            dialog = QDialog(self)
            dialog.setWindowTitle(f"{self._name} · Process Discovery")
            dialog.setWindowModality(Qt.WindowModality.WindowModal)
            panel = ModelPanel(self._name, self._model, expanded=True)
            QVBoxLayout(dialog).addWidget(panel)
            self._dialog = dialog
        self._dialog.showMaximized()

    def _save(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self, "Simpan diagram Petri net", self._name.lower().replace(" ", "_") + ".png", "PNG (*.png)"
        )
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() != ".png":
            path = path.with_suffix(".png")
        try:
            self.view.save_png(path)
        except OSError as error:
            QMessageBox.warning(self, "Gagal menyimpan PNG", str(error))
        else:
            QMessageBox.information(self, "Diagram tersimpan", f"PNG tersimpan di {path}.")


class ProcessDiscoveryPage(QWidget):
    """Configure, run, and inspect Alpha, Heuristics, and Inductive Miner."""

    progress_changed = Signal(int, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("processDiscovery")
        self.host_window: Any | None = None
        self._dataset = None
        self._result: dict[str, Any] | None = None
        self._loading = False
        self._model_pages: dict[QWidget, tuple[str, dict[str, Any]]] = {}
        self._build_ui()
        self.progress_changed.connect(self._update_progress, Qt.ConnectionType.QueuedConnection)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        settings = QFrame()
        settings.setObjectName("discoverySettings")
        form = QGridLayout(settings)
        form.setContentsMargins(13, 10, 13, 10)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(5)
        self.event_scope = QComboBox()
        self.event_scope.addItem("Otomatis", "auto")
        self.event_scope.addItem("Hanya lifecycle complete", "complete")
        self.event_scope.addItem("Semua event", "all")
        self.event_scope.setAccessibleName("Cakupan event")
        self.event_scope.setToolTip("Otomatis memakai event complete bila tersedia; jika tidak, memakai semua event.")
        self.event_scope.setMinimumContentsLength(8)
        self.event_scope.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)

        self.dependency_threshold = self._threshold(
            0.5, "Ambang dependency Heuristics", "Nilai lebih tinggi menyaring hubungan yang lebih lemah."
        )
        self.noise_threshold = self._threshold(
            0.0, "Ambang noise Inductive", "Nilai 0 memakai Inductive Miner tanpa penyaringan noise."
        )
        for column, (title, widget) in enumerate((
            ("Cakupan event", self.event_scope),
            ("Heuristics · dependency", self.dependency_threshold),
            ("Inductive · noise", self.noise_threshold),
        )):
            label = _label(title, "discoveryField")
            label.setBuddy(widget)
            form.addWidget(label, 0, column)
            form.addWidget(widget, 1, column)
            form.setColumnStretch(column, 1)
        self.task_controls = TaskControls("Jalankan 3 Miner")
        self.task_controls.rerun_button.setToolTip("Ulangi dengan pengaturan yang dipakai saat terakhir dijalankan.")
        form.addWidget(self.task_controls, 2, 0, 1, 3)
        root.addWidget(settings)

        self.status_label = _label("Otomatis memakai event complete bila tersedia.", "helpText")
        self.status_label.setAccessibleName("Status Process Discovery")
        root.addWidget(self.status_label)

        panel = QFrame()
        panel.setObjectName("surface")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(1, 1, 1, 1)
        self.result_stack = QStackedWidget()
        self.empty_page = QWidget()
        empty = QVBoxLayout(self.empty_page)
        empty.setContentsMargins(22, 14, 22, 14)
        empty.setSpacing(8)
        empty.addStretch()
        self.empty_title = _label("", "sectionTitle")
        self.empty_text = _label("", "helpText")
        self.empty_text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        for label in (self.empty_title, self.empty_text):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.addWidget(label)
        self.progress = QProgressBar()
        self.progress.setRange(0, len(MINERS))
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(180)
        self.progress.setAccessibleName("Kemajuan miner")
        empty.addWidget(self.progress, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.import_button = QPushButton("Buka Import Dataset")
        self.import_button.setObjectName("discoveryButton")
        self.import_button.clicked.connect(self._open_import)
        empty.addWidget(self.import_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        empty.addStretch()

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.currentChanged.connect(self._show_model)
        self.result_stack.addWidget(self.empty_page)
        self.result_stack.addWidget(self.tabs)
        panel_layout.addWidget(self.result_stack)
        root.addWidget(panel, 1)

        self.event_scope.currentIndexChanged.connect(self._settings_changed)
        self.dependency_threshold.valueChanged.connect(self._settings_changed)
        self.noise_threshold.valueChanged.connect(self._settings_changed)
        self._show_empty(
            "Siapkan event log",
            "Impor dataset XES untuk membandingkan Petri net dari Alpha, Heuristics, dan Inductive Miner.",
            offer_import=True,
        )

    @staticmethod
    def _threshold(value: float, name: str, description: str) -> QDoubleSpinBox:
        stepper = QDoubleSpinBox()
        stepper.setRange(0.0, 1.0)
        stepper.setSingleStep(0.05)
        stepper.setValue(value)
        stepper.setAccessibleName(name)
        stepper.setToolTip(description)
        return stepper

    def _show_empty(self, title: str, message: str, *, offer_import: bool = False) -> None:
        self._clear_tabs()
        self.empty_title.setText(title)
        self.empty_text.setText(message)
        self.import_button.setVisible(offer_import)
        self.progress.setVisible(self._loading)
        self.result_stack.setCurrentWidget(self.empty_page)

    def _clear_tabs(self) -> None:
        self._model_pages.clear()
        while self.tabs.count():
            widget = self.tabs.widget(0)
            self.tabs.removeTab(0)
            widget.deleteLater()

    def bind_main_window(self, window: Any) -> TaskControls:
        self.host_window = window
        self.task_controls.run_requested.connect(self._run)
        window.state.dataset_changed.connect(self._dataset_changed)
        window.state.result_changed.connect(self._result_changed)
        window.task_started.connect(self._task_started)
        window.task_failed.connect(self._task_failed)
        window.operations_available.connect(self._operations_available)
        self._dataset_changed(window.state.dataset)
        if window.state.has_result(PAGE_KEY):
            self._result_changed(PAGE_KEY)
        return self.task_controls

    @Slot()
    def _open_import(self) -> None:
        if self.host_window is not None:
            self.host_window.navigate("import")

    @Slot(object)
    def _dataset_changed(self, dataset: Any) -> None:
        self._dataset = dataset
        self._result = None
        self._loading = False
        if dataset is None:
            self.status_label.setText("Otomatis memakai event complete bila tersedia.")
            self._show_empty("Siapkan event log", "Impor dataset XES sebelum menjalankan miner.", offer_import=True)
        else:
            self.status_label.setText("Dataset siap. Atur cakupan event dan ambang, lalu jalankan ketiga miner.")
            self._show_empty("Bandingkan tiga model", "Ketiga miner akan memproses event yang sama dari dataset aktif.")

    @Slot(bool)
    def _operations_available(self, available: bool) -> None:
        for widget in (self.event_scope, self.dependency_threshold, self.noise_threshold):
            widget.setEnabled(available)

    @Slot()
    def _settings_changed(self) -> None:
        if self._result is not None:
            self._show_result_status(self._result)

    def _settings(self) -> tuple[str, float, float]:
        return self.event_scope.currentData(), self.dependency_threshold.value(), self.noise_threshold.value()

    @Slot()
    def _run(self) -> None:
        scope, dependency, noise = self._settings()
        self.host_window.run_task(
            PAGE_KEY, "Process Discovery",
            lambda dataset: discover_process_models(
                dataset.log, event_scope=scope, dependency_threshold=dependency,
                noise_threshold=noise, progress=self.progress_changed.emit,
            ),
        )

    @Slot(str)
    def _task_started(self, page_key: str) -> None:
        if page_key == PAGE_KEY:
            self._loading = True
            self.progress.setValue(0)
            self._show_empty("Menjalankan Process Discovery", "Model akan muncul setelah penambangan selesai.")
            self.status_label.setText("Menyiapkan event log…")

    @Slot(int, str)
    def _update_progress(self, completed: int, message: str) -> None:
        if self._loading:
            self.progress.setValue(completed)
            self.status_label.setText(message)

    @Slot(str)
    def _result_changed(self, page_key: str) -> None:
        if page_key != PAGE_KEY:
            return
        self._loading = False
        self._result = self.host_window.state.result(page_key)
        if self._result is not None:
            self._render(self._result)
        elif self._dataset is not None:
            self.status_label.setText("Dataset siap. Jalankan Process Discovery untuk melihat hasil.")
            self._show_empty("Hasil belum tersedia", "Jalankan 3 Miner untuk memakai pengaturan saat ini.")

    @Slot(str, str)
    def _task_failed(self, page_key: str, message: str) -> None:
        if page_key == PAGE_KEY:
            self._loading = False
            self.status_label.setText("Process Discovery gagal.")
            self._show_empty("Model belum dapat dibuat", message)

    def _show_result_status(self, result: dict[str, Any]) -> None:
        scope = "Lifecycle complete" if result["lifecycle_filtered"] else "Semua event"
        complete = f"{len(result['models'])}/{len(MINERS)} model"
        used = (result["event_scope"], result["dependency_threshold"], result["noise_threshold"])
        message = (
            f"{complete}  ·  {scope}  ·  {result['case_count']:,}/{result['source_case_count']:,} case  ·  "
            f"{result['event_count']:,}/{result['source_event_count']:,} event  ·  {result['activity_count']:,} aktivitas"
        )
        if self._settings() != used:
            message += "\nKlik Jalankan 3 Miner untuk menerapkan pengaturan baru."
        self.status_label.setText(message)

    def _render(self, result: dict[str, Any]) -> None:
        self._clear_tabs()
        self._show_result_status(result)
        self.tabs.addTab(self._summary(result), "Bandingkan")
        for name in MINERS:
            if name in result["models"]:
                page = QWidget()
                QVBoxLayout(page).setContentsMargins(0, 0, 0, 0)
                self._model_pages[page] = (name, result["models"][name])
                self.tabs.addTab(page, name)
        self.result_stack.setCurrentWidget(self.tabs)

    @Slot(int)
    def _show_model(self, index: int) -> None:
        page = self.tabs.widget(index)
        if page in self._model_pages:
            name, model = self._model_pages.pop(page)
            page.layout().addWidget(ModelPanel(name, model))

    def _summary(self, result: dict[str, Any]) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        page = QWidget()
        page.setObjectName("discoverySummary")
        scroll.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(7)
        layout.addWidget(_label(
            f"Pengaturan hasil ini · dependency {result['dependency_threshold']:.2f} · "
            f"noise {result['noise_threshold']:.2f} · PM4Py {result.get('pm4py_version', 'N/A')}",
            "discoveryMetrics",
        ))
        table = DataTable(("Miner", "Place", "Berlabel", "τ", "Arc", "Waktu"))
        table.setAccessibleName("Perbandingan jumlah node, arc dan waktu tiap miner")
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        table.setFixedHeight(header.sizeHint().height() + table.verticalHeader().defaultSectionSize() * len(MINERS) + 4)
        rows = []
        for name in MINERS:
            model = result["models"].get(name)
            if model is None:
                rows.append((name, "—", "—", "—", "—", "Gagal"))
            else:
                rows.append((name, model["places"], model["visible_transitions"], model["silent_transitions"],
                             model["arcs"], f"{model['duration_seconds']:.2f} dtk"))
        table.set_rows(rows)
        layout.addWidget(table)
        quality_table = DataTable(("Miner", "Soundness", "Fitness", "Precision", "Generalization", "Simplicity"))
        quality_table.setAccessibleName("Perbandingan correctness dan empat metrik kualitas model")
        quality_header = quality_table.horizontalHeader()
        quality_header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        quality_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        quality_rows = []
        for name in MINERS:
            model = result["models"].get(name)
            evaluation = model.get("evaluation", {}) if model else {}
            soundness = evaluation.get("soundness", {})
            quality_rows.append((
                name,
                soundness.get("status", "N/A"),
                _metric_text(evaluation.get("fitness")),
                _metric_text(evaluation.get("precision")),
                _metric_text(evaluation.get("generalization")),
                _metric_text(evaluation.get("simplicity")),
            ))
        quality_table.set_rows(quality_rows)
        quality_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        quality_table.setFixedHeight(
            quality_header.sizeHint().height()
            + quality_table.verticalHeader().defaultSectionSize() * len(quality_rows)
            + 4
        )
        layout.addWidget(quality_table)
        layout.addWidget(_label(
            "Soundness menunjukkan correctness model berdasarkan pemeriksaan PM4Py. "
            "Fitness, precision, generalization, dan simplicity juga berasal dari PM4Py; "
            "N/A berarti metrik gagal dihitung dan bukan nilai nol.",
            "helpText",
        ))
        if result["errors"]:
            details = "\n".join(f"{name} — {message}" for name, message in result["errors"].items())
            layout.addWidget(_label(details, "discoveryError"))
        else:
            layout.addWidget(_label("Pilih tab miner untuk membuka diagramnya.", "helpText"))
        layout.addSpacing(5)
        layout.addWidget(_label("Cara membaca hasil", "discoveryMetrics"))
        for name, explanation in MINER_GUIDES.items():
            layout.addWidget(_label(f"{name} — {explanation}", "helpText"))
        layout.addStretch()
        return scroll
