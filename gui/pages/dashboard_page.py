"""Session dashboard with an onboarding workflow and actual log distributions."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from gui.app_state import ActiveDataset
from gui.styles import BRAND_MUTED, SPACING
from gui.widgets.feedback import ElidedLabel
from gui.widgets.log_charts import DURATION_LABELS, LogChart
from gui.widgets.workbench import plain_label, section


class WorkflowMark(QWidget):
    """A quiet, non-data illustration of a branching process."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(128, 132)
        self.setAccessibleDescription("Ilustrasi alur proses")

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(self.width() / 2, self.height() / 2)
        scale = min(self.width() / 230, self.height() / 135)
        painter.scale(scale, scale)
        painter.setPen(QPen(QColor("#83baac"), 1.3))
        for y in (-43, 0, 43):
            path = QPainterPath(QPointF(-69, 0))
            path.cubicTo(QPointF(-35, 0), QPointF(-35, y), QPointF(-10, y))
            path.lineTo(QPointF(10, y))
            path.cubicTo(QPointF(40, y), QPointF(40, 0), QPointF(67, 0))
            painter.drawPath(path)
            painter.setBrush(QColor("#28524b"))
            painter.drawRoundedRect(QRectF(-18, y - 10, 36, 20), 4, 4)
        painter.setBrush(QColor("#28524b"))
        painter.setPen(QPen(QColor(BRAND_MUTED), 1.6))
        painter.drawEllipse(QPointF(-80, 0), 10, 10)
        painter.drawEllipse(QPointF(78, 0), 10, 10)
        painter.drawEllipse(QPointF(78, 0), 6, 6)
        painter.end()


class DashboardPage(QScrollArea):
    def __init__(self, host) -> None:
        super().__init__()
        self.setObjectName("dashboardScroll")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("dashboardPage")
        self.setWidget(body)
        root = QVBoxLayout(body)
        root.setContentsMargins(0, 0, 0, 0)
        self._states = QStackedWidget()
        root.addWidget(self._states)
        root.addStretch()

        def open_import() -> None:
            host.navigate("import")
            host.import_page.select_button.click()

        welcome = QWidget()
        welcome_layout = QVBoxLayout(welcome)
        welcome_layout.setContentsMargins(0, 0, 0, 0)
        welcome_layout.setSpacing(SPACING[3])
        hero = QFrame()
        hero.setObjectName("studioHero")
        ribbon = QHBoxLayout(hero)
        ribbon.setContentsMargins(23, 20, 22, 20)
        copy = QVBoxLayout()
        copy.addWidget(plain_label("Telusuri proses dari event log", "heroTitle"))
        copy.addWidget(plain_label("Lihat alur, pilih case yang relevan, dan periksa model dari log XES.", "heroText"))
        start = self._action("Impor dataset", open_import, primary=True)
        copy.addSpacing(6)
        copy.addWidget(start, alignment=Qt.AlignmentFlag.AlignLeft)
        ribbon.addLayout(copy, 3)
        ribbon.addWidget(WorkflowMark(), 2)
        welcome_layout.addWidget(hero)
        timeline, steps = section("Alur kerja pertama")
        row = QHBoxLayout()
        for caption, summary in (
            ("Impor", "Validasi atribut XES."),
            ("Eksplorasi", "Periksa peta, varian, dan filter case."),
            ("Discovery", "Bangun Petri net."),
            ("Evaluasi", "Periksa model dengan PM4Py."),
        ):
            step = QVBoxLayout()
            step.addWidget(plain_label(caption, "analysisHeading"))
            step.addWidget(plain_label(summary, "helpText"))
            row.addLayout(step, 1)
        steps.addLayout(row)
        welcome_layout.addWidget(timeline)
        self._states.addWidget(welcome)

        active = QWidget()
        layout = QVBoxLayout(active)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING[2])
        dataset = QFrame()
        dataset.setObjectName("studioHero")
        facts = QVBoxLayout(dataset)
        facts.setContentsMargins(22, 17, 22, 17)
        self._scope = plain_label("", "heroText")
        facts.addWidget(self._scope)
        self._file = ElidedLabel()
        self._file.setObjectName("heroTitle")
        self._file.setMinimumHeight(38)
        facts.addWidget(self._file)
        self._period = plain_label("", "heroText")
        facts.addWidget(self._period)
        kpis = QHBoxLayout()
        self._values = []
        for caption in ("Case", "Event", "Aktivitas unik", "Rata-rata durasi"):
            values = QVBoxLayout()
            number = plain_label("—", "heroValue")
            number.setAccessibleName(caption)
            values.addWidget(number)
            values.addWidget(plain_label(caption, "heroText"))
            kpis.addLayout(values, 1)
            self._values.append(number)
        facts.addSpacing(13)
        facts.addLayout(kpis)
        layout.addWidget(dataset)

        shortcuts, action_layout = section()
        grid = QHBoxLayout()
        grid.addWidget(self._action("Buka peta proses", lambda: host.navigate("log_explorer"), primary=True))
        grid.addWidget(self._action("Filter log", lambda: host.navigate("log_filters")))
        grid.addWidget(self._action("Buka Overview", lambda: host.navigate("overview")))
        grid.addWidget(self._action("Discovery", lambda: host.navigate("process_discovery")))
        replace = self._action("Ganti dataset", open_import)
        grid.addStretch(1)
        grid.addWidget(replace)
        action_layout.addLayout(grid)
        layout.addWidget(shortcuts)

        plots = QHBoxLayout()
        plots.setSpacing(SPACING[2])
        activity_panel, activity = section("Frekuensi aktivitas")
        self._activity = LogChart("Enam aktivitas dengan event terbanyak")
        activity.addWidget(self._activity, 1)
        activity.addWidget(plain_label("Enam aktivitas teratas · jumlah event", "helpText"))
        plots.addWidget(activity_panel, 3)
        duration_panel, duration = section("Distribusi durasi case")
        self._duration = LogChart("Distribusi durasi dalam hari menurut jumlah case", vertical=True)
        duration.addWidget(self._duration, 1)
        duration.addWidget(plain_label("Durasi dalam hari · jumlah case", "helpText"))
        plots.addWidget(duration_panel, 2)
        layout.addLayout(plots)
        self._states.addWidget(active)
        host.state.dataset_changed.connect(self._show_dataset)
        host.operations_available.connect(start.setEnabled)
        host.operations_available.connect(replace.setEnabled)
        host.theme_changed.connect(self._activity.set_theme)
        host.theme_changed.connect(self._duration.set_theme)

    @staticmethod
    def _action(text, callback, *, primary=False) -> QPushButton:
        button = QPushButton(text)
        if primary:
            button.setObjectName("primaryAction")
        button.clicked.connect(callback)
        return button

    def _show_dataset(self, dataset: ActiveDataset) -> None:
        overview = dataset.overview
        frequencies = overview.get("activity_frequency", {})
        duration = overview.get("mean_cycle_time_days")
        numbers = (
            f"{dataset.metadata['case_count']:,}", f"{dataset.metadata['event_count']:,}",
            f"{len(frequencies):,}", "—" if duration is None else f"{duration:.2f} hari",
        )
        self._file.set_message(dataset.metadata["file_name"])
        rule_count = len(dataset.metadata.get("filter_rules", ()))
        self._scope.setText(f"Cakupan kerja · {rule_count} aturan aktif" if rule_count else "Cakupan kerja · Log lengkap")
        for label, value in zip(self._values, numbers):
            label.setText(value)
        period = overview.get("time_range", {})
        start, end = period.get("start"), period.get("end")
        self._period.setText(f"{str(start)[:10]} sampai {str(end)[:10]}" if start and end else "Rentang waktu belum tersedia.")
        self._period.setToolTip(f"{start} sampai {end}" if start and end else "")
        self._activity.set_data(sorted(frequencies.items(), key=lambda pair: -pair[1])[:6])
        self._duration.set_data(zip(DURATION_LABELS, overview.get("duration_histogram", ())))
        self._states.setCurrentIndex(1)
