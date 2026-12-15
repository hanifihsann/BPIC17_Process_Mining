"""Compose case filters and apply them to the shared working log."""

from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QBoxLayout, QComboBox, QDateEdit, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QHeaderView,
    QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QProgressBar, QPushButton,
    QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from gui.app_state import ActiveDataset
from gui.widgets import DataTable
from gui.widgets.workbench import plain_label, section
from modules.log_workspace import RULE_TYPES, FilterRule, export_xes, filter_cases
from modules.overview import calculate_overview


PAGE_KEY = "log_filters"


class LogFiltersPage(QWidget):
    def __init__(self, host, open_case) -> None:
        super().__init__()
        self.host = host
        self.open_case = open_case
        self._source = None
        self._draft: list[FilterRule] = []
        self._case_rows: list[tuple] = []
        self._visible_cases: list[tuple] = []
        self._ready = False
        self._build()
        host.state.dataset_changed.connect(self._dataset_changed)
        host.operations_available.connect(self._set_ready)
        host.task_started.connect(self._task_started)
        host.task_failed.connect(self._task_failed)
        self._dataset_changed(host.state.dataset)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        self.empty = QPushButton("Impor XES untuk membuat filter")
        self.empty.clicked.connect(lambda: self.host.navigate("import"))
        root.addWidget(self.empty, 0, Qt.AlignmentFlag.AlignLeft)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("logWorkspaceScroll")
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("logWorkspaceBody")
        self.scroll.setWidget(body)
        root.addWidget(self.scroll, 1)
        self.columns = QBoxLayout(QBoxLayout.Direction.LeftToRight, body)
        self.columns.setContentsMargins(0, 0, 0, 0)
        self.columns.setSpacing(12)

        editor, form_layout = section("Buat aturan")
        self.kind = self._combo()
        self.kind.setAccessibleName("Jenis filter")
        for kind, caption in RULE_TYPES.items():
            self.kind.addItem(caption, kind)
        form_layout.addWidget(self.kind)
        self.fields = QWidget()
        self.field_layout = QVBoxLayout(self.fields)
        self.field_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.addWidget(self.fields)

        self.activity = self._combo()
        self.field_layout.addWidget(self._form(("Aktivitas", self.activity)))

        self.first_activity = self._combo()
        self.second_activity = self._combo()
        self.field_layout.addWidget(self._form(("Aktivitas pertama", self.first_activity),
                                               ("Aktivitas kedua", self.second_activity)))

        self.start_date = QDateEdit()
        self.end_date = QDateEdit()
        for field in (self.start_date, self.end_date):
            field.setCalendarPopup(True)
            field.setDisplayFormat("dd MMM yyyy")
        self.field_layout.addWidget(self._form(("Dari (UTC)", self.start_date), ("Sampai (UTC)", self.end_date)))

        self.low_days = QDoubleSpinBox()
        self.high_days = QDoubleSpinBox()
        for field in (self.low_days, self.high_days):
            field.setRange(0, 1_000_000_000)
            field.setDecimals(6)
            field.setSuffix(" hari")
        self.field_layout.addWidget(self._form(("Durasi minimum", self.low_days), ("Durasi maksimum", self.high_days)))

        self.attribute = self._combo()
        self.attr_value = QLineEdit()
        self.attr_value.setPlaceholderText("Nilai persis di XES")
        self.field_layout.addWidget(self._form(("Kunci atribut", self.attribute), ("Nilai", self.attr_value)))

        self.rule_help = plain_label("", "helpText")
        form_layout.addWidget(self.rule_help)
        self.add_button = QPushButton("Tambah aturan")
        self.add_button.clicked.connect(self._add_clicked)
        form_layout.addWidget(self.add_button, 0, Qt.AlignmentFlag.AlignLeft)
        form_layout.addStretch(1)
        self.columns.addWidget(editor, 1)

        review, review_layout = section("Cakupan kerja")
        score = QFrame()
        score.setObjectName("scopeSummary")
        score_layout = QVBoxLayout(score)
        score_layout.setContentsMargins(13, 9, 13, 11)
        score_layout.setSpacing(5)
        self.coverage = plain_label("", "scopeValue")
        self.event_coverage = plain_label("", "helpText")
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(7)
        self.bar.setAccessibleName("Persentase case yang dipertahankan")
        score_layout.addWidget(self.coverage)
        score_layout.addWidget(self.event_coverage)
        score_layout.addWidget(self.bar)
        review_layout.addWidget(score)
        self.review_tabs = QTabWidget()
        rules_page = QWidget()
        rules_layout = QVBoxLayout(rules_page)
        rules_layout.setContentsMargins(0, 7, 0, 0)
        self.rules = QListWidget()
        self.rules.setObjectName("filterRules")
        self.rules.setAccessibleName("Daftar aturan filter")
        self.rules.setMinimumHeight(126)
        self.rules.currentRowChanged.connect(lambda _: self._sync_controls())
        rules_layout.addWidget(self.rules, 1)
        self.remove_button = QPushButton("Hapus aturan terpilih")
        self.remove_button.clicked.connect(self._remove)
        rules_layout.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.review_tabs.addTab(rules_page, "Aturan filter")
        self.review_tabs.addTab(self._build_cases(), "Case terpilih")
        review_layout.addWidget(self.review_tabs, 1)
        self.columns.addWidget(review, 2)

        self.footer = QFrame()
        self.footer.setObjectName("analysisSection")
        footer_layout = QVBoxLayout(self.footer)
        footer_layout.setContentsMargins(12, 9, 12, 9)
        actions = QHBoxLayout()
        self.restore_button = QPushButton("Pulihkan log lengkap")
        self.restore_button.clicked.connect(self._restore)
        self.export_button = QPushButton("Ekspor XES aktif")
        self.export_button.clicked.connect(self._export)
        self.apply_button = QPushButton("Terapkan filter")
        self.apply_button.setObjectName("primaryAction")
        self.apply_button.clicked.connect(self._apply)
        actions.addWidget(self.restore_button)
        actions.addStretch(1)
        actions.addWidget(self.export_button)
        actions.addWidget(self.apply_button)
        self.message = plain_label("", "helpText")
        footer_layout.addLayout(actions)
        footer_layout.addWidget(self.message)
        root.addWidget(self.footer)
        self.kind.currentIndexChanged.connect(self._change_kind)

    def _build_cases(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 7, 0, 0)
        self.case_search = QLineEdit()
        self.case_search.setPlaceholderText("Cari Case ID")
        self.case_search.setAccessibleName("Cari Case ID dari hasil filter")
        self.case_search.textChanged.connect(self._search_cases)
        layout.addWidget(self.case_search)
        self.case_table = DataTable(("Case ID", "Event", "Durasi (hari)"))
        self.case_table.setAccessibleName("Daftar case yang lolos filter aktif")
        self.case_table.setMinimumHeight(96)
        header = self.case_table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.case_table.setColumnWidth(1, 66)
        self.case_table.setColumnWidth(2, 110)
        self.case_table.activated.connect(lambda index: self._open_selected_case(index.row()))
        layout.addWidget(self.case_table, 1)
        actions = QHBoxLayout()
        self.case_count = plain_label("", "helpText")
        actions.addWidget(self.case_count, 1)
        self.open_case_button = QPushButton("Buka di Case Explorer")
        self.open_case_button.clicked.connect(lambda: self._open_selected_case(self.case_table.currentIndex().row()))
        self.case_table.selectionModel().currentRowChanged.connect(lambda *_: self._sync_case_action())
        actions.addWidget(self.open_case_button)
        layout.addLayout(actions)
        return page

    @staticmethod
    def _combo() -> QComboBox:
        field = QComboBox()
        field.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        field.setMinimumContentsLength(12)
        return field

    @staticmethod
    def _form(*fields) -> QWidget:
        widget = QWidget()
        layout = QFormLayout(widget)
        layout.setContentsMargins(0, 3, 0, 3)
        layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        for label, field in fields:
            field.setAccessibleName(label)
            caption = plain_label(label, "discoveryField")
            caption.setBuddy(field)
            layout.addRow(caption, field)
        return widget

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "columns"):
            self.columns.setDirection(
                QBoxLayout.Direction.TopToBottom if event.size().width() < 650
                else QBoxLayout.Direction.LeftToRight
            )

    def _change_kind(self) -> None:
        kind = self.kind.currentData()
        if kind in {"direct", "eventual"}:
            shown = 1
            description = "Cari dua aktivitas di case yang sama. Urutan mengikuti event asli."
        elif kind == "time":
            shown = 2
            description = "Simpan case yang punya event pada rentang tanggal. Kedua tanggal bersifat inklusif."
        elif kind == "duration":
            shown = 3
            description = "Ukur selisih timestamp event pertama dan terakhir pada trace utuh."
        elif kind in {"event_attribute", "trace_attribute"}:
            shown = 4
            key = "available_event_attributes" if kind == "event_attribute" else "available_trace_attributes"
            self.attribute.clear()
            if self._source:
                keys = self._source.metadata.get(key) or self._source.metadata.get("validation", {}).get(key, ())
                self.attribute.addItems(keys)
            description = "Cocokkan nilai secara persis. Atribut yang hilang tidak dipilih."
        else:
            shown = 0
            description = "Case yang cocok dipertahankan dengan seluruh event dan atributnya."
        for index in range(self.field_layout.count()):
            self.field_layout.itemAt(index).widget().setVisible(index == shown)
        self.rule_help.setText(description)
        self._sync_controls()

    def stage_rule(self, rule: FilterRule) -> None:
        if self._source is None or self.host.busy:
            return
        if rule not in self._draft:
            self._draft.append(rule)
            self._render_rules()
        self.review_tabs.setCurrentIndex(0)
        self.rules.setCurrentRow(self._draft.index(rule))
        self.message.setText("Aturan siap diterapkan ke log sumber. Semua aturan harus cocok.")

    def _add_clicked(self) -> None:
        kind = self.kind.currentData()
        if kind in {"direct", "eventual"}:
            values = self.first_activity.currentText(), self.second_activity.currentText()
        elif kind == "time":
            values = self.start_date.date().toPython().isoformat(), self.end_date.date().toPython().isoformat()
        elif kind == "duration":
            values = str(self.low_days.value()), str(self.high_days.value())
        elif kind in {"event_attribute", "trace_attribute"}:
            values = self.attribute.currentText(), self.attr_value.text()
        else:
            values = (self.activity.currentText(),)
        if not all(values):
            self.message.setText("Isi semua nilai sebelum menambahkan aturan.")
        elif (kind == "time" and values[0] > values[1]) or (
            kind == "duration" and self.low_days.value() > self.high_days.value()
        ):
            self.message.setText("Batas awal harus lebih kecil atau sama dengan batas akhir.")
        else:
            self.stage_rule(FilterRule(kind, values))

    def _remove(self) -> None:
        index = self.rules.currentRow()
        if index >= 0:
            del self._draft[index]
            self._render_rules()

    def _render_rules(self) -> None:
        self.rules.clear()
        for rule in self._draft:
            item = QListWidgetItem(rule.label)
            item.setToolTip(rule.label)
            self.rules.addItem(item)
        self.review_tabs.setTabText(0, f"Aturan filter ({len(self._draft)})")
        self._sync_controls()

    def _dataset_changed(self, dataset: ActiveDataset | None) -> None:
        source = self.host.state.source_dataset
        self.empty.setVisible(source is None)
        self.scroll.setVisible(source is not None)
        self.footer.setVisible(source is not None)
        if source is not self._source:
            self._source = source
            self._draft.clear()
            activities = sorted(source.overview.get("activity_frequency", ()), key=str.casefold) if source else []
            for field in (self.activity, self.first_activity, self.second_activity):
                field.clear()
                field.addItems(activities)
            period = source.overview.get("time_range", {}) if source else {}
            for field, key in ((self.start_date, "start"), (self.end_date, "end")):
                timestamp = period.get(key)
                day = timestamp.date() if timestamp is not None else date.today()
                field.setDate(QDate(day.year, day.month, day.day))
            durations = source.overview.get("case_durations", ()) if source else ()
            self.low_days.setValue(0)
            self.high_days.setValue(max((row["duration_days"] for row in durations), default=0))
            self._render_rules()
            self._change_kind()
            self.message.setText("Tambahkan aturan untuk mempersempit cakupan analisis.")
        if source is not None and dataset is not None:
            count, total = dataset.metadata["case_count"], source.metadata["case_count"]
            events, all_events = dataset.metadata["event_count"], source.metadata["event_count"]
            proportion = count / total if total else 0
            self.coverage.setText(f"{count:,} / {total:,} case")
            self.event_coverage.setText(f"{events:,} dari {all_events:,} event · {proportion:.1%} case")
            self.bar.setValue(round(proportion * 1000))
        self._set_case_results(dataset)
        self._sync_controls()

    def _set_case_results(self, dataset: ActiveDataset | None) -> None:
        self._case_rows = []
        filtered = dataset is not None and bool(dataset.metadata.get("filter_rules"))
        if filtered:
            durations = {row["case_id"]: row["duration_days"] for row in dataset.overview["case_durations"]}
            for trace in dataset.log:
                case_id = trace.attributes["concept:name"]
                days = durations.get(case_id)
                self._case_rows.append((case_id, len(trace), f"{days:,.4f}" if days is not None else "—"))
        self.review_tabs.setTabText(1, f"Case terpilih ({len(self._case_rows):,})" if filtered else "Case terpilih")
        self.review_tabs.setTabEnabled(1, filtered)
        self.case_search.blockSignals(True)
        self.case_search.clear()
        self.case_search.blockSignals(False)
        self._search_cases("")

    def _search_cases(self, text: str) -> None:
        query = text.strip().casefold()
        self._visible_cases = (
            [row for row in self._case_rows if query in str(row[0]).casefold()] if query else self._case_rows
        )
        self.case_table.set_rows(self._visible_cases)
        self.case_count.setText(f"{len(self._visible_cases):,} dari {len(self._case_rows):,} case")
        if self._visible_cases:
            self.case_table.setCurrentIndex(self.case_table.model().index(0, 0))
        self._sync_case_action()

    def _sync_case_action(self) -> None:
        row = self.case_table.currentIndex().row()
        self.open_case_button.setEnabled(self._ready and 0 <= row < len(self._visible_cases))

    def _open_selected_case(self, row: int) -> None:
        if self._ready and 0 <= row < len(self._visible_cases):
            self.open_case(self._visible_cases[row][0], None)

    def _apply(self) -> None:
        source = self._source
        rules = tuple(self._draft)
        if source is None:
            return
        if not rules:
            self._restore()
            return

        def select(_active: ActiveDataset) -> ActiveDataset:
            log = filter_cases(source.log, rules)
            if not any(log):
                raise ValueError("Tidak ada case berisi event yang cocok. Ubah aturan. Cakupan aktif tetap berlaku.")
            overview = calculate_overview(log)
            metadata = {
                **source.metadata, "case_count": overview["case_count"], "event_count": overview["event_count"],
                "filter_rules": rules, "original_case_count": source.metadata["case_count"],
                "original_event_count": source.metadata["event_count"],
            }
            return ActiveDataset(log, metadata, overview)

        self.host.run_task(PAGE_KEY, "Terapkan filter", select, remember=False, on_result=self._accept)

    def _accept(self, dataset: ActiveDataset) -> None:
        self.host.state.set_working_view(dataset)
        self.review_tabs.setCurrentIndex(1)
        self.message.setText("Filter aktif. Pilih baris pada Case terpilih untuk membuka trace lengkapnya.")

    def _restore(self) -> None:
        if self._source is not None and not self.host.busy:
            self._draft.clear()
            self.host.state.set_working_view(self._source)
            self._render_rules()
            self.message.setText("Log lengkap aktif.")
            self.host.feedback.display("Log lengkap aktif.", "success")

    def _export(self) -> None:
        dataset = self.host.state.dataset
        if dataset is None or self.host.busy:
            return
        stem = Path(dataset.metadata["file_name"]).stem
        filename, _ = QFileDialog.getSaveFileName(self, "Ekspor XES aktif", f"{stem}-aktif.xes", "XES (*.xes)")
        if not filename:
            return
        target = Path(filename).with_suffix(".xes")
        source_path = self._source.metadata.get("file_path") if self._source else None
        if source_path and target.resolve() == Path(source_path).resolve():
            self.message.setText("Pilih nama baru agar file sumber tetap tersedia.")
            return
        self.host.run_export(PAGE_KEY, "Ekspor XES aktif", lambda: export_xes(dataset.log, target))

    def _task_started(self, key: str) -> None:
        if key == PAGE_KEY:
            self.message.setText("Memeriksa semua aturan pada trace sumber…")

    def _task_failed(self, key: str, message: str) -> None:
        if key == PAGE_KEY:
            self.message.setText(message)

    def _set_ready(self, available: bool) -> None:
        self._ready = available
        self._sync_controls()
        self._sync_case_action()

    def _sync_controls(self) -> None:
        enabled = self._ready and self._source is not None
        dataset = self.host.state.dataset
        active = dataset.metadata.get("filter_rules", ()) if dataset else ()
        self.kind.setEnabled(enabled)
        self.fields.setEnabled(enabled)
        self.add_button.setEnabled(enabled)
        self.remove_button.setEnabled(enabled and self.rules.currentRow() >= 0)
        self.restore_button.setEnabled(enabled and bool(active or self._draft))
        self.export_button.setEnabled(enabled)
        self.apply_button.setEnabled(enabled and tuple(self._draft) != active)
