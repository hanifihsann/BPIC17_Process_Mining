"""PySide6 Import/Overview page for the BPIC17 application.

This module provides a QWidget that can be embedded by the main window. It
does not create a QApplication or a second main window. XES loading and
overview calculation run in a QThread so the host GUI remains responsive.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from gui.widgets import DataTable
from gui.widgets.workbench import analysis_intro, metric_strip, plain_label, section
from gui.workers import TaskThread
from modules.data_loader import load_xes, validate_log
from modules.overview import calculate_overview


class ActivityFrequencyDelegate(QStyledItemDelegate):
    """Draw a frequency bar and its exact count in each table row."""

    def paint(self, painter, option, index):
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        count = item.text
        item.text = ""
        style = item.widget.style() if item.widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, item, painter, item.widget)
        bounds = item.rect.adjusted(8, 0, -8, 0)
        selected = bool(item.state & QStyle.StateFlag.State_Selected)
        bar_width = max(0, bounds.width() - 80) * (index.data(Qt.ItemDataRole.UserRole) or 0)
        painter.save()
        painter.setClipRect(bounds)
        painter.fillRect(bounds.x(), bounds.center().y() - 4, round(bar_width), 8, item.palette.link().color())
        painter.setPen(item.palette.highlightedText().color() if selected else item.palette.text().color())
        painter.drawText(bounds, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, count)
        painter.restore()


def _load_overview(
    file_path: str, report: Callable[[str], None]
) -> tuple[Any, dict[str, Any], dict[str, Any] | None]:
    report("Membaca file XES dengan PM4Py...")
    log, metadata = load_xes(file_path)
    validation = metadata.get("validation")
    if validation is None:
        report("Memvalidasi atribut event log...")
        validation = validate_log(log)
        metadata["validation"] = validation
    if not validation["valid"]:
        return log, metadata, None
    report("Menghitung overview dan durasi case...")
    overview = calculate_overview(log, metadata)
    return log, metadata, overview


class ImportOverviewPage(QWidget):
    """Embeddable Import/Overview page for the main application window.

    Integration signals:

    ``dataset_loaded(log, metadata, overview)``
        Emitted only after a successful read, validation, and overview.

    ``dataset_validation_failed(log, metadata, validation)``
        Emitted when the file is readable but its required attributes or
        values are invalid. The invalid log is provided for diagnostics, but
        it is never made active by this page.

    ``load_failed(message)``
        Emitted when reading or processing raises an exception.

    The latest objects are also available as ``active_log``,
    ``active_metadata``, and ``active_overview``.
    """

    dataset_loaded = Signal(object, object, object)
    dataset_validation_failed = Signal(object, object, object)
    load_failed = Signal(str)
    status_changed = Signal(str)
    load_started = Signal(str)
    overview_requested = Signal()
    discovery_requested = Signal()
    _progress = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.active_log: Any | None = None
        self.active_metadata: dict[str, Any] | None = None
        self.active_overview: dict[str, Any] | None = None
        self._thread: TaskThread | None = None
        self._case_rows: list[tuple[Any, ...]] = []
        self._pending_file_path: str | None = None
        self._closing = False

        self._build_ui()
        self._progress.connect(self._set_status, Qt.ConnectionType.QueuedConnection)

    def _build_ui(self) -> None:
        self.setObjectName("importOverviewPage")
        self.setProperty("analysisWorkspace", True)
        self.setAcceptDrops(True)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self.import_section = QWidget()
        import_layout = QVBoxLayout(self.import_section)
        import_layout.setContentsMargins(0, 0, 0, 0)
        import_layout.setSpacing(9)
        root.addWidget(self.import_section, 1)

        file_box, file_layout = analysis_intro(
            "Buka event log XES",
            "Seret satu file .xes atau .xes.gz ke sini, atau buka pemilih file untuk memvalidasi dataset.",
        )
        file_box.setObjectName("dropTarget")
        self.select_button = QPushButton("Pilih file XES")
        self.select_button.setObjectName("primaryAction")
        self.select_button.clicked.connect(self._choose_file)
        self.overview_button = QPushButton("Buka Overview")
        self.overview_button.setEnabled(False)
        self.overview_button.clicked.connect(self.overview_requested.emit)
        actions = QHBoxLayout()
        actions.addWidget(self.select_button)
        actions.addWidget(self.overview_button)
        actions.addStretch()
        file_layout.addLayout(actions)
        self.file_label = plain_label("Belum ada file dipilih", "helpText")
        self.file_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.status_label = plain_label("Siap memilih file", "metricCaption")
        file_layout.addWidget(self.file_label)
        file_layout.addWidget(self.status_label)
        import_layout.addWidget(file_box)

        validation_box, validation_layout = section("Validasi dataset")
        self.case_count_label = QLabel("-")
        self.event_count_label = QLabel("-")
        self.activity_count_label = QLabel("-")
        validation_layout.addWidget(metric_strip((
            ("Case terbaca", self.case_count_label), ("Event terbaca", self.event_count_label),
            ("Aktivitas unik", self.activity_count_label),
        )))
        self.case_id_label = QLabel("-")
        self.activity_label = QLabel("-")
        self.timestamp_label = QLabel("-")
        self.lifecycle_label = QLabel("-")
        self.resource_label = QLabel("-")
        fields = QGridLayout()
        fields.setHorizontalSpacing(14)
        fields.setVerticalSpacing(4)
        fields.setColumnStretch(1, 1)
        for row, (name, value) in enumerate((
            ("Case ID", self.case_id_label), ("Aktivitas", self.activity_label),
            ("Timestamp", self.timestamp_label), ("Lifecycle", self.lifecycle_label),
            ("Resource", self.resource_label),
        )):
            fields.addWidget(plain_label(name, "metricCaption"), row, 0)
            fields.addWidget(value, row, 1)
        validation_layout.addLayout(fields)
        validation_layout.addWidget(plain_label("Atribut yang tersedia", "metricCaption"))
        self.attributes_label = plain_label("—", "helpText")
        validation_layout.addWidget(self.attributes_label)
        import_layout.addWidget(validation_box)

        self.message_box = QTextEdit()
        self.message_box.setReadOnly(True)
        self.message_box.setMaximumHeight(90)
        self.message_box.hide()
        import_layout.addWidget(self.message_box)
        import_layout.addStretch(1)

        self.overview_section = QWidget()
        overview_layout = QVBoxLayout(self.overview_section)
        overview_layout.setContentsMargins(0, 0, 0, 0)
        overview_layout.setSpacing(9)
        root.addWidget(self.overview_section, 1)
        overview_box, metrics = section()
        self.total_cases_label = QLabel("-")
        self.total_events_label = QLabel("-")
        self.total_activities_label = QLabel("-")
        self.time_range_label = plain_label("—", "helpText")
        self.mean_cycle_label = QLabel("-")
        metrics.addWidget(metric_strip((
            ("Case", self.total_cases_label), ("Event", self.total_events_label),
            ("Aktivitas unik", self.total_activities_label),
            ("Rata-rata cycle time", self.mean_cycle_label),
        )))
        overview_actions = QHBoxLayout()
        overview_actions.addWidget(self.time_range_label, 1)
        self.discovery_button = QPushButton("Buka Process Discovery")
        self.discovery_button.setObjectName("primaryAction")
        self.discovery_button.setEnabled(False)
        self.discovery_button.clicked.connect(self.discovery_requested.emit)
        overview_actions.addWidget(self.discovery_button)
        metrics.addLayout(overview_actions)
        overview_layout.addWidget(overview_box)

        self.overview_tabs = QTabWidget()
        self.overview_tabs.setDocumentMode(True)
        activity_box, activity_layout = section()
        self.activity_table = QTableWidget(0, 2)
        self.activity_table.setHorizontalHeaderLabels(["Aktivitas", "Jumlah event"])
        self._configure_table(self.activity_table)
        self.activity_table.setItemDelegateForColumn(1, ActivityFrequencyDelegate(self.activity_table))
        self.activity_table.setMinimumHeight(105)
        activity_layout.addWidget(self.activity_table)
        self.overview_tabs.addTab(activity_box, "Frekuensi aktivitas")

        duration_box, duration_layout = section()
        search_layout = QHBoxLayout()
        self.case_search = QLineEdit()
        self.case_search.setAccessibleName("Cari durasi berdasarkan Case ID")
        self.case_search.setPlaceholderText("Cari Case ID…")
        self.case_search.textChanged.connect(self._filter_case_table)
        search_layout.addWidget(self.case_search)
        duration_layout.addLayout(search_layout)
        self.case_table = DataTable(["Case ID", "Mulai", "Selesai", "Durasi", "Durasi (hari)"])
        for column, width in enumerate((160, 200, 200, 150)):
            self.case_table.setColumnWidth(column, width)
        self.case_table.setMinimumHeight(105)
        duration_layout.addWidget(self.case_table)
        self.overview_tabs.addTab(duration_box, "Durasi per case")
        attrs, attrs_layout = section("Atribut dataset")
        self.overview_attributes = QPlainTextEdit()
        self.overview_attributes.setAccessibleName("Daftar atribut trace dan event")
        self.overview_attributes.setReadOnly(True)
        self.overview_attributes.setPlaceholderText("Impor event log untuk melihat pemetaan dan atribut.")
        attrs_layout.addWidget(self.overview_attributes, 1)
        self.overview_tabs.addTab(attrs, "Atribut XES")
        overview_layout.addWidget(self.overview_tabs, 1)
        self.show_section("import")

    def show_section(self, key: str) -> None:
        """Switch the active view while retaining the same dataset and worker."""
        overview = key == "overview"
        self.import_section.setVisible(not overview)
        self.overview_section.setVisible(overview)

    @staticmethod
    def _configure_table(table: QTableWidget) -> None:
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setAlternatingRowColors(True)
        table.setSortingEnabled(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        table.verticalHeader().setVisible(False)

    def _choose_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih file event log XES",
            "",
            "Event log XES (*.xes *.xes.gz);;Semua file (*)",
        )
        if file_path:
            self.load_file(file_path)

    def _dropped_path(self, event) -> str:
        urls = event.mimeData().urls()
        if self.import_section.isHidden() or not self.select_button.isEnabled() or len(urls) != 1:
            return ""
        path = urls[0].toLocalFile()
        return path if path.casefold().endswith((".xes", ".xes.gz")) else ""

    def dragEnterEvent(self, event) -> None:
        if self._dropped_path(event):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        path = self._dropped_path(event)
        if path:
            event.acceptProposedAction()
            self.load_file(path)

    def load_file(self, file_path: str) -> None:
        """Start a background import for ``file_path``."""

        if self._thread is not None:
            self._set_status("Proses sebelumnya masih berjalan.")
            return

        path = str(Path(file_path))
        self._pending_file_path = path
        self.select_button.setEnabled(False)
        self._set_status(f"Menyiapkan import: {path}")
        self.load_started.emit(path)

        thread = TaskThread(
            lambda: _load_overview(path, self._progress.emit), "Impor XES", self
        )
        thread.finished.connect(self._on_thread_finished, Qt.ConnectionType.QueuedConnection)
        self._thread = thread
        thread.start()

    @Slot(str)
    def _set_status(self, message: str) -> None:
        self.status_label.setText(message)
        self.status_changed.emit(message)

    @Slot(object, object, object)
    def _on_worker_completed(
        self, log: Any, metadata: dict[str, Any], overview: dict[str, Any] | None
    ) -> None:
        if self._closing:
            return

        # Commit the pending dataset only after all background work succeeded.
        self.active_log = log
        self.active_metadata = metadata
        self.active_overview = overview
        if self._pending_file_path is not None:
            self.file_label.setText(metadata["file_name"])
            self.file_label.setToolTip(self._pending_file_path)
        self._pending_file_path = None
        self.case_search.clear()
        self._clear_results()
        self._render_validation(metadata)

        self._render_overview(overview)
        self.activity_count_label.setText(f"{len(overview.get('activity_frequency', {})):,}")
        self._set_status("Import, validasi, dan overview selesai.")
        self._append_messages(overview.get("errors", []))

        self.select_button.setEnabled(True)
        self.overview_button.setEnabled(True)
        self.discovery_button.setEnabled(True)
        self.dataset_loaded.emit(log, metadata, overview)

    @Slot(object, object, object)
    def _on_worker_validation_failed(
        self, log: Any, metadata: dict[str, Any], validation: dict[str, Any]
    ) -> None:
        if self._closing:
            return

        self._pending_file_path = None
        self.select_button.setEnabled(True)
        self._set_status("File terbaca, tetapi validasi tidak lulus.")
        messages = validation.get("errors", [])
        self._append_messages(messages or ["Atribut atau nilai wajib tidak valid."])
        self.dataset_validation_failed.emit(log, metadata, validation)

    @Slot(str)
    def _on_worker_failed(self, message: str) -> None:
        if self._closing:
            return

        self._pending_file_path = None
        self.select_button.setEnabled(True)
        self._set_status("Import gagal.")
        self._append_messages([message])
        self.load_failed.emit(message)

    @Slot()
    def _on_thread_finished(self) -> None:
        thread = self._thread
        self._thread = None
        if thread is None:
            return
        thread.deleteLater()
        if self._closing:
            return
        if thread.error is not None:
            self._on_worker_failed(thread.error)
        else:
            log, metadata, overview = thread.result
            if overview is None:
                self._on_worker_validation_failed(log, metadata, metadata["validation"])
            else:
                self._on_worker_completed(log, metadata, overview)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API name
        self._closing = True
        if self._thread is not None:
            self._thread.wait()
        super().closeEvent(event)

    def _clear_results(self) -> None:
        self.case_count_label.setText("-")
        self.event_count_label.setText("-")
        self.activity_count_label.setText("-")
        self.total_activities_label.setText("-")
        self.total_cases_label.setText("-")
        self.total_events_label.setText("-")
        self.time_range_label.setText("-")
        self.mean_cycle_label.setText("-")
        for label in (
            self.case_id_label,
            self.activity_label,
            self.timestamp_label,
            self.lifecycle_label,
            self.resource_label,
            self.attributes_label,
        ):
            label.setText("-")
        self.activity_table.setRowCount(0)
        self._case_rows = []
        self.case_table.set_rows(())
        self.message_box.clear()
        self.message_box.hide()

    def _render_validation(self, metadata: dict[str, Any]) -> None:
        validation = metadata.get("validation", {})
        self.case_count_label.setText(f"{metadata['case_count']:,}")
        self.event_count_label.setText(f"{metadata['event_count']:,}")

        missing = validation.get("missing_value_counts", {})
        invalid = validation.get("invalid_value_counts", {})
        missing_required = validation.get("missing_required_attributes", {})
        optional = validation.get("optional_attributes", {})

        self.case_id_label.setText(
            self._required_status(
                "concept:name",
                missing.get("trace:concept:name", 0) + invalid.get("trace:concept:name", 0),
                "trace" in missing_required and "concept:name" in missing_required["trace"],
            )
        )
        self.activity_label.setText(
            self._required_status(
                "concept:name",
                missing.get("concept:name", 0),
                "concept:name" in missing_required.get("event", []),
            )
        )
        timestamp_errors = missing.get("time:timestamp", 0) + invalid.get(
            "time:timestamp", 0
        )
        self.timestamp_label.setText(
            self._required_status(
                "time:timestamp",
                timestamp_errors,
                "time:timestamp" in missing_required.get("event", []),
            )
        )
        self.lifecycle_label.setText(
            "Tersedia" if optional.get("lifecycle:transition", False) else "Tidak tersedia"
        )
        self.resource_label.setText(
            "Tersedia" if optional.get("org:resource", False) else "Tidak tersedia"
        )

        trace = ", ".join(metadata.get("available_trace_attributes", []))
        events = ", ".join(metadata.get("available_event_attributes", []))
        self.attributes_label.setText(f"Trace: {trace or '-'}\nEvent: {events or '-'}")
        self.overview_attributes.setPlainText(
            "PEMETAAN XES\nCase ID · trace concept:name\nAktivitas · event concept:name\n"
            "Timestamp · event time:timestamp\n\n"
            f"ATRIBUT TRACE\n{trace or '—'}\n\nATRIBUT EVENT\n{events or '—'}"
        )

    @staticmethod
    def _required_status(name: str, issue_count: int, missing_attribute: bool) -> str:
        if missing_attribute:
            return f"Tidak tersedia ({name})"
        if issue_count:
            return f"Bermasalah ({issue_count} nilai)"
        return "Valid"

    def _render_overview(self, overview: dict[str, Any]) -> None:
        self._shown_overview = overview
        self.total_cases_label.setText(f"{overview['case_count']:,}")
        self.total_events_label.setText(f"{overview['event_count']:,}")

        time_range = overview.get("time_range", {})
        self.time_range_label.setText(
            f"{time_range.get('start', '-')} sampai {time_range.get('end', '-')}"
        )
        mean_days = overview.get("mean_cycle_time_days")
        self.mean_cycle_label.setText(
            "-" if mean_days is None else f"{mean_days:.6f} hari"
        )

        frequencies = overview.get("activity_frequency", {})
        self.total_activities_label.setText(f"{len(frequencies):,}")
        self.activity_table.setRowCount(len(frequencies))
        peak = max(frequencies.values(), default=1) or 1
        for row, (activity, count) in enumerate(sorted(frequencies.items(), key=lambda pair: -pair[1])):
            self.activity_table.setItem(row, 0, QTableWidgetItem(str(activity)))
            value = QTableWidgetItem(f"{count:,}")
            value.setData(Qt.ItemDataRole.UserRole, count / peak)
            self.activity_table.setItem(row, 1, value)

        self._case_rows = [
            (
                record["case_id"], record["start_timestamp"], record["end_timestamp"],
                record["duration"], f"{record['duration_days']:.6f}",
            )
            for record in overview["case_durations"]
        ]
        self._filter_case_table(self.case_search.text())

    def show_working_overview(self, overview: dict[str, Any]) -> None:
        """Render statistics for the same trace selection used by the other pages."""
        if "case_durations" in overview and overview is not getattr(self, "_shown_overview", None):
            self._render_overview(overview)

    def _filter_case_table(self, text: str) -> None:
        query = text.casefold().strip()
        rows = self._case_rows
        if query:
            rows = [row for row in rows if query in str(row[0]).casefold()]
        self.case_table.set_rows(rows)

    def _append_messages(self, messages: list[str]) -> None:
        if not messages:
            return
        self.message_box.setPlainText("\n".join(str(message) for message in messages))
        self.message_box.show()
