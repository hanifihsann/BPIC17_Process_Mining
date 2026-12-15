"""Process map and variant browser for the currently selected event log."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QTabWidget,
    QVBoxLayout, QWidget,
)

from gui.widgets import DataTable
from gui.widgets.flow_map import FlowMapView
from gui.widgets.inspector import InspectorSplitter
from gui.widgets.workbench import plain_label, section
from modules.log_workspace import FilterRule, ProcessProfile, profile_log


PAGE_KEY = "log_explorer"
ROWS_PER_PAGE = 100


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return "N/A"
    for size, unit in ((86400, "hari"), (3600, "jam"), (60, "menit")):
        if seconds >= size:
            return f"{seconds / size:,.2f} {unit}"
    return f"{seconds:,.1f} detik"


def _button(text, action):
    button = QPushButton(text)
    button.clicked.connect(action)
    return button


class LogExplorerPage(QWidget):
    def __init__(self, host, filters, open_case) -> None:
        super().__init__()
        self.host = host
        self.filters = filters
        self.open_case = open_case
        self._profile: ProcessProfile | None = None
        self._requested = None
        self._relation_index = {}
        self._selected = None
        self._matched = []
        self._shown_variants = []
        self._page_index = 0
        self._build()
        host.theme_changed.connect(self.map.set_theme)
        host.state.dataset_changed.connect(self._dataset_changed)
        host.state.result_changed.connect(self._result_changed)
        host.operations_available.connect(self._queue_refresh)
        host.task_failed.connect(self._task_failed)
        self._dataset_changed(host.state.dataset)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(9)
        summary, summary_layout = section()
        summary_line = QHBoxLayout()
        self.scope = plain_label("", "scopeInline")
        self.filter_button = _button("Filter log", lambda: self.host.navigate("log_filters"))
        summary_line.addWidget(self.scope, 1)
        summary_line.addWidget(self.filter_button)
        summary_layout.addLayout(summary_line)
        self.status = plain_label("", "helpText")
        summary_layout.addWidget(self.status)
        self.retry = _button("Muat ulang peta", self._retry)
        summary_layout.addWidget(self.retry, 0, Qt.AlignmentFlag.AlignLeft)
        root.addWidget(summary)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("explorationTabs")
        self.tabs.addTab(self._build_map(), "Peta alur")
        self.tabs.addTab(self._build_variants(), "Varian")
        root.addWidget(self.tabs, 1)

    def _build_map(self) -> QWidget:
        self.map_splitter = InspectorSplitter(collapse_at=860)
        self.map_splitter.toggle.setText("Detail")
        canvas, canvas_layout = section()
        toolbar = QHBoxLayout()
        self.node_limit = QComboBox()
        self.node_limit.setAccessibleName("Jumlah aktivitas pada peta")
        for limit in (12, 20, 32, 48):
            self.node_limit.addItem(f"{limit} aktivitas", limit)
        self.node_limit.setCurrentIndex(1)
        self.arc_limit = QComboBox()
        self.arc_limit.setAccessibleName("Jumlah jalur pada peta")
        for limit in (24, 48, 80, 160):
            self.arc_limit.addItem(f"{limit} jalur", limit)
        self.edge_metric = QComboBox()
        self.edge_metric.setAccessibleName("Ukuran untuk mengurutkan jalur")
        self.edge_metric.addItem("Frekuensi", "frequency")
        self.edge_metric.addItem("Jeda rata-rata", "wait")
        self.map = FlowMapView()
        self.map.set_theme(self.host.theme)
        for control in (self.node_limit, self.arc_limit, self.edge_metric):
            control.currentIndexChanged.connect(self._render_map)
            toolbar.addWidget(control)
        toolbar.addStretch(1)
        for text, handler, label in (
            ("−", lambda: self.map.zoom_by(0.82), "Perkecil peta"),
            ("+", lambda: self.map.zoom_by(1.22), "Perbesar peta"),
            ("Pas", self.map.fit_map, "Paskan peta ke layar"),
        ):
            button = _button(text, handler)
            button.setAccessibleName(label)
            button.setToolTip(label)
            toolbar.addWidget(button)
        toolbar.addWidget(self.map_splitter.toggle)
        canvas_layout.addLayout(toolbar)
        canvas_layout.addWidget(self.map, 1)
        self.map_caption = plain_label("", "helpText")
        canvas_layout.addWidget(self.map_caption)
        self.map_splitter.addWidget(canvas)
        self.map_splitter.setStretchFactor(0, 1)

        panel, details = section("Rincian peta")
        self.picker = QComboBox()
        self.picker.setAccessibleName("Pilih aktivitas atau jalur")
        self.picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.picker.setMinimumContentsLength(13)
        self.picker.currentIndexChanged.connect(self._pick)
        details.addWidget(self.picker)
        self.selection_title = plain_label("", "analysisHeading")
        self.selection_data = plain_label("", "helpText")
        details.addWidget(self.selection_title)
        details.addWidget(self.selection_data)
        self.selection_button = _button("Tambahkan ke filter", self._filter_selection)
        self.filter_start = _button("Filter titik awal", lambda: self._add_rule(FilterRule("start", self._selected[1:])))
        self.filter_end = _button("Filter titik akhir", lambda: self._add_rule(FilterRule("end", self._selected[1:])))
        for button in (self.selection_button, self.filter_start, self.filter_end):
            details.addWidget(button)
        details.addStretch(1)
        details_scroll = QScrollArea()
        details_scroll.setObjectName("logWorkspaceScroll")
        details_scroll.setWidgetResizable(True)
        details_scroll.setWidget(panel)
        self.map_splitter.attach(details_scroll)
        self.map.selection_changed.connect(self._select_from_map)
        return self.map_splitter

    def _build_variants(self) -> QWidget:
        content, layout = section()
        toolbar = QHBoxLayout()
        self.variant_search = QLineEdit()
        self.variant_search.setPlaceholderText("Cari aktivitas di dalam varian")
        self.variant_search.setAccessibleName("Cari varian proses")
        self.variant_search.textChanged.connect(self._search_variants)
        toolbar.addWidget(self.variant_search, 1)
        self.variant_counter = plain_label("", "helpText")
        toolbar.addWidget(self.variant_counter)
        layout.addLayout(toolbar)
        self.variant_table = DataTable(("Peringkat", "Case", "Cakupan", "Rata-rata (hari)", "Urutan aktivitas"))
        self.variant_table.setAccessibleName("Varian proses pada log aktif")
        for index, col_width in enumerate((69, 65, 72, 126)):
            self.variant_table.setColumnWidth(index, col_width)
        self.variant_table.selectionModel().currentRowChanged.connect(lambda *_: self._variant_detail())
        layout.addWidget(self.variant_table, 1)
        actions = QHBoxLayout()
        self.previous = _button("Sebelumnya", lambda: self._page_variants(-1))
        self.next = _button("Berikutnya", lambda: self._page_variants(1))
        self.variant_page = plain_label("", "helpText")
        actions.addWidget(self.previous)
        actions.addWidget(self.variant_page)
        actions.addWidget(self.next)
        actions.addStretch(1)
        self.open_button = _button("Buka contoh case", self._open_example)
        self.variant_button = _button("Filter varian ini", self._filter_variant)
        self.variant_button.setObjectName("primaryAction")
        actions.addWidget(self.open_button)
        actions.addWidget(self.variant_button)
        layout.addLayout(actions)
        self.variant_trace = QPlainTextEdit()
        self.variant_trace.setReadOnly(True)
        self.variant_trace.setAccessibleName("Urutan aktivitas varian terpilih")
        self.variant_trace.setMaximumHeight(64)
        layout.addWidget(self.variant_trace)
        return content

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._queue_refresh()

    def _queue_refresh(self, available: bool = True) -> None:
        if available and self.isVisible():
            QTimer.singleShot(0, self, self._refresh)

    def _refresh(self) -> None:
        dataset = self.host.state.dataset
        if not self.isVisible() or self.host.busy or dataset is None or dataset is self._requested:
            return
        if self.host.run_task(PAGE_KEY, "Hitung peta proses dan varian", lambda active: profile_log(active.log), remember=False):
            self._requested = dataset
            self.status.setText("Menghitung relasi dan varian dari log aktif…")

    def _retry(self) -> None:
        self._requested = None
        self._refresh()

    def _dataset_changed(self, dataset) -> None:
        self._profile = None
        self._requested = None
        self._relation_index = {}
        self.tabs.hide()
        self.retry.hide()
        self.filter_button.setEnabled(dataset is not None)
        self.map.set_profile(None, 0, 0)
        self._matched = []
        self._shown_variants = []
        self.variant_table.set_rows(())
        self.variant_trace.clear()
        if dataset is None:
            self.scope.setText("Belum ada log aktif")
            self.status.setText("Impor XES untuk menghitung peta alur dan varian.")
        else:
            self.scope.setText(f"{dataset.metadata['case_count']:,} case   /   {dataset.metadata['event_count']:,} event")
            self.status.setText("Menunggu analisis log aktif…")
        self._queue_refresh()

    def _task_failed(self, key: str, message: str) -> None:
        if key == PAGE_KEY:
            self.status.setText(message)
            self.retry.show()

    def _result_changed(self, key: str) -> None:
        if key != PAGE_KEY:
            return
        profile = self.host.state.result(key)
        if profile is None:
            return
        self._profile = profile
        self._relation_index = {(link.source, link.target): link for link in profile.relations}
        self.status.setText(f"{len(profile.activities):,} aktivitas   /   {len(profile.relations):,} relasi   /   {len(profile.variants):,} varian")
        self.tabs.show()
        self.retry.hide()
        self._render_map()
        self._search_variants()

    def _render_map(self) -> None:
        profile = self._profile
        if profile is None:
            return
        metric = self.edge_metric.currentData()
        self.map.set_profile(profile, self.node_limit.currentData(), self.arc_limit.currentData(), metric)
        self.map_caption.setText(
            f"Tampil {len(self.map.activities)}/{len(profile.activities)} aktivitas dan "
            f"{len(self.map.relations)}/{len(profile.relations)} jalur menurut {self.edge_metric.currentText().lower()}."
        )
        self.picker.blockSignals(True)
        self.picker.clear()
        self.picker.addItem("Pilih aktivitas atau jalur", None)
        for name in self.map.activities:
            self.picker.addItem(name, ("activity", name))
        for link in self.map.relations:
            self.picker.addItem(f"{link.source} → {link.target}", ("relation", link.source, link.target))
        self.picker.blockSignals(False)
        self._show_selection(None)

    def _pick(self) -> None:
        self._show_selection(self.picker.currentData())

    def _select_from_map(self, key) -> None:
        for index in range(1, self.picker.count()):
            if tuple(self.picker.itemData(index)) == key:
                self.picker.setCurrentIndex(index)
                self._show_selection(key)
                self.map_splitter.set_inspector_visible(True)
                return

    def _show_selection(self, key) -> None:
        self._selected = tuple(key) if key else None
        self.map.highlight(self._selected)
        self.selection_button.setVisible(key is not None)
        self.filter_start.hide()
        self.filter_end.hide()
        if not key:
            self.selection_title.setText("Belum ada pilihan")
            self.selection_data.setText("Pilih aktivitas atau jalur. Ketebalan jalur mengikuti ukuran yang dipilih.")
        elif key[0] == "activity":
            name = key[1]
            self.selection_title.setText(name)
            starts, ends = self._profile.starts[name], self._profile.ends[name]
            self.selection_data.setText(f"{self._profile.activities[name]:,} event\n{starts:,} case dimulai di sini\n{ends:,} case berakhir di sini")
            self.filter_start.setVisible(starts > 0)
            self.filter_end.setVisible(ends > 0)
        else:
            relation = self._relation_index[tuple(key[1:])]
            self.selection_title.setText(f"{relation.source} → {relation.target}")
            self.selection_data.setText(
                f"{relation.frequency:,} kemunculan berturut\nJeda rata-rata {_duration(relation.mean_wait_seconds)}"
            )

    def _filter_selection(self) -> None:
        if self._selected:
            kind, *values = self._selected
            self._add_rule(FilterRule("contains" if kind == "activity" else "direct", tuple(values)))

    def _add_rule(self, rule: FilterRule) -> None:
        if not self.host.busy:
            self.filters.stage_rule(rule)
            self.host.navigate("log_filters")

    def _search_variants(self) -> None:
        query = self.variant_search.text().strip().casefold()
        variants = self._profile.variants if self._profile else ()
        self._matched = [(rank, variant) for rank, variant in enumerate(variants, 1)
                         if not query or any(query in name.casefold() for name in variant.sequence)]
        self._page_index = 0
        self._render_variant_page()

    def _page_variants(self, delta: int) -> None:
        self._page_index += delta
        self._render_variant_page()

    def _render_variant_page(self) -> None:
        first = self._page_index * ROWS_PER_PAGE
        self._shown_variants = self._matched[first:first + ROWS_PER_PAGE]
        dataset = self.host.state.dataset
        total = (dataset.metadata["case_count"] or 1) if dataset else 1
        self.variant_table.set_rows([
            (rank, f"{variant.cases:,}", f"{variant.cases / total:.1%}", f"{variant.mean_days:,.3f}",
             " → ".join(variant.sequence))
            for rank, variant in self._shown_variants
        ])
        self.previous.setEnabled(first > 0)
        self.next.setEnabled(first + ROWS_PER_PAGE < len(self._matched))
        self.variant_counter.setText(f"{len(self._matched):,} varian")
        self.variant_page.setText(
            f"{first + 1:,}–{first + len(self._shown_variants):,}" if self._shown_variants else "0"
        )
        if self._shown_variants:
            self.variant_table.selectRow(0)
        self._variant_detail()

    def _selected_variant(self):
        row = self.variant_table.currentIndex().row()
        return self._shown_variants[row][1] if 0 <= row < len(self._shown_variants) else None

    def _variant_detail(self) -> None:
        variant = self._selected_variant()
        self.variant_trace.setPlainText(" → ".join(variant.sequence) if variant else "")
        self.open_button.setEnabled(variant is not None)
        self.variant_button.setEnabled(variant is not None)

    def _filter_variant(self) -> None:
        variant = self._selected_variant()
        if variant:
            self._add_rule(FilterRule("variant", variant.sequence))

    def _open_example(self) -> None:
        variant = self._selected_variant()
        if variant:
            self.open_case(variant.example_case, None)
