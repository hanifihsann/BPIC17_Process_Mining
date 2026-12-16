"""Studio workspace navigation and shared dataset/task integration."""

import logging
import platform
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThread, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QCloseEvent, QShortcut
from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QScrollArea,
    QStackedWidget,
    QTabBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from gui.app_state import ActiveDataset, AppState
from gui.import_overview_page import ImportOverviewPage
from gui.pages.dashboard_page import DashboardPage
from gui.styles import DARK, LIGHT, SPACING, Theme, stylesheet
from gui.widgets import DatasetBar, FeedbackBar, TaskControls
from gui.widgets.studio_chrome import WorkspaceRail, studio_icon
from gui.workers import TaskThread
from modules.process_discovery import ModelEvaluation


LOGGER = logging.getLogger(__name__)

FEATURES = {
    "log_filters": ("Filter", "Eksplorasi log"),
    "log_explorer": ("Peta dan varian", "Eksplorasi log"),
    "process_discovery": ("Process Discovery", "Tahap 2"),
    "model_quality": ("Model Quality", "Tahap 2"),
    "model_comparison": ("Bandingkan model", "Analisis proses"),
    "exercise_117": ("Exercise 11.7", "Anggota 2"),
    "exercise_115_118": ("Exercise 11.15 & 11.18", "Anggota 3"),
    "exercise_1122": ("Exercise 11.22", "Anggota 4"),
    "case_explorer": ("Case Explorer", "Anggota 4"),
    "export": ("Export Results", "Anggota 2"),
}

WORKSPACES = (
    ("home", "Home", ("dashboard",)),
    ("data", "Data", ("import", "overview", "case_explorer", "log_explorer", "log_filters")),
    ("process", "Proses", ("process_discovery", "model_quality", "model_comparison")),
    ("preset", "BPIC17", ("exercise_117", "exercise_115_118", "exercise_1122")),
    ("export", "Ekspor", ("export",)),
)
PAGES = {
    "dashboard": "Dashboard",
    "import": "Import Dataset",
    "overview": "Overview",
    **{key: title for key, (title, _) in FEATURES.items()},
    "about": "About",
}


@dataclass(frozen=True, slots=True)
class FeatureTask:
    page_key: str
    description: str
    operation: Callable[[ActiveDataset], Any]
    publish: bool = True
    remember: bool = True
    on_result: Callable[[Any], None] | None = None


@dataclass(frozen=True, slots=True)
class RunningTask:
    task: FeatureTask
    dataset: ActiveDataset
    thread: TaskThread


def _package_version(package: str) -> str:
    try:
        return version(package)
    except PackageNotFoundError:
        return "Belum terpasang"


def _surface() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("surface")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(10)
    return frame, layout


def _placeholder(owner: str) -> QWidget:
    page, layout = _surface()
    title = QLabel("Menunggu integrasi")
    title.setObjectName("sectionTitle")
    message = QLabel(f"Panel ini akan tersedia setelah modul {owner} siap diintegrasikan.")
    message.setObjectName("helpText")
    message.setWordWrap(True)
    layout.addWidget(title)
    layout.addWidget(message)
    layout.addStretch()
    return page


def _about() -> QWidget:
    page, layout = _surface()
    title = QLabel("Process Intelligence Studio")
    title.setObjectName("sectionTitle")
    description = QLabel("Aplikasi desktop untuk menelusuri event log XES, menemukan model proses, "
                         "dan mengukur kualitas Petri net. Proyek Data Mining mencakup preset BPIC17 "
                         "serta eksperimen Sepsis Cases.")
    description.setWordWrap(True)
    description.setObjectName("helpText")
    layout.addWidget(title)
    layout.addWidget(description)
    tips = QLabel("Ctrl+1 sampai Ctrl+5 membuka workspace. Ctrl+O memilih file XES. F1 membuka halaman ini.")
    tips.setObjectName("helpText")
    tips.setWordWrap(True)
    layout.addWidget(tips)

    versions = QFormLayout()
    versions.addRow("Python", QLabel(platform.python_version()))
    for package in ("PySide6", "PM4Py", "pandas", "PuLP"):
        versions.addRow(package, QLabel(_package_version(package)))
    layout.addLayout(versions)
    layout.addStretch()
    return page


class MainWindow(QMainWindow):
    """Host one import panel and coordinate tasks across feature pages."""

    operations_available = Signal(bool)
    task_started = Signal(str)
    task_failed = Signal(str, str)
    theme_changed = Signal(object)
    shutdown_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Process Intelligence Studio")
        self.setMinimumSize(780, 540)
        available = self.screen().availableGeometry()
        self.resize(
            max(self.minimumWidth(), min(1200, available.width() - 40)),
            max(self.minimumHeight(), min(800, available.height() - 48)),
        )
        self.state = AppState(self)
        self.import_page = ImportOverviewPage()
        self._page_widgets: dict[str, QWidget] = {}
        self._task_controls: dict[str, TaskControls] = {}
        self._preset_requirements: dict[str, tuple[str, ...]] = {}
        self._last_tasks: dict[str, FeatureTask] = {}
        self._pending_import: str | None = None
        self._task: RunningTask | None = None
        self._close_requested = False
        self._active_page = ""
        self._active_workspace = ""
        self._visited = {}
        self.theme = LIGHT

        self._build_ui()
        self._apply_theme(LIGHT)
        self.import_page.load_started.connect(self._import_started)
        self.import_page.status_changed.connect(self._import_status)
        self.import_page.dataset_loaded.connect(self._dataset_loaded)
        self.import_page.dataset_validation_failed.connect(self._validation_failed)
        self.import_page.load_failed.connect(self._load_failed)
        self.import_page.overview_requested.connect(lambda: self.navigate("overview"))
        self.import_page.discovery_requested.connect(lambda: self.navigate("process_discovery"))
        self.state.dataset_changed.connect(self._active_dataset_changed)
        self.feedback.display("Siap. Pilih file XES untuk mulai.")
        self.navigate("dashboard")

    @property
    def busy(self) -> bool:
        return self._pending_import is not None or self._task is not None

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(root)

        header = QWidget()
        header.setObjectName("studioTop")
        top = QHBoxLayout(header)
        top.setContentsMargins(15, 8, 15, 8)
        top.setSpacing(SPACING[2])
        self.brand_mark = QLabel()
        self.brand_mark.setFixedSize(27, 26)
        self.brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand = QLabel("Process Intelligence Studio")
        brand.setObjectName("studioBrand")
        top.addWidget(self.brand_mark)
        top.addWidget(brand)
        top.addStretch(1)
        self.dataset_bar = DatasetBar()
        self.dataset_bar.setMaximumWidth(570)
        top.addWidget(self.dataset_bar, 3)
        self.theme_button = QToolButton()
        self.theme_button.setObjectName("studioTool")
        self.theme_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.theme_button.clicked.connect(self._toggle_theme)
        top.addWidget(self.theme_button)
        help_button = QToolButton()
        help_button.setObjectName("studioTool")
        help_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        help_button.setText("Bantuan")
        help_button.setToolTip("Bantuan dan About · F1")
        help_button.setShortcut("F1")
        help_button.clicked.connect(lambda: self.navigate("about"))
        top.addWidget(help_button)
        layout.addWidget(header)

        body = QHBoxLayout()
        body.setSpacing(0)
        self.rail = WorkspaceRail(WORKSPACES)
        self.rail.workspace_requested.connect(self._open_workspace)
        body.addWidget(self.rail)
        layout.addLayout(body, 1)

        workspace = QWidget()
        workspace.setObjectName("workspace")
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(20, 8, 20, 13)
        workspace_layout.setSpacing(8)
        self.navigation = QTabBar()
        self.navigation.setObjectName("workspaceTabs")
        self.navigation.setAccessibleName("Tab workspace aktif")
        self.navigation.setExpanding(False)
        self.navigation.setDrawBase(False)
        self.navigation.currentChanged.connect(self._tab_changed)
        self.page_title = QLabel()
        self.page_title.setObjectName("pageTitle")
        self.preset_notice = QLabel()
        self.preset_notice.setObjectName("presetNotice")
        self.preset_notice.setWordWrap(True)
        self.preset_notice.setTextFormat(Qt.TextFormat.PlainText)
        self.stack = QStackedWidget()
        workspace_layout.addWidget(self.navigation)
        workspace_layout.addWidget(self.page_title)
        workspace_layout.addWidget(self.preset_notice)
        workspace_layout.addWidget(self.stack, 1)
        body.addWidget(workspace, 1)

        self.import_scroll = QScrollArea()
        self.import_scroll.setObjectName("importScroll")
        self.import_scroll.setWidgetResizable(True)
        self.import_page.file_label.setWordWrap(True)
        self.import_page.file_label.setTextFormat(Qt.TextFormat.PlainText)
        self.import_page.time_range_label.setWordWrap(True)
        self.import_scroll.setWidget(self.import_page)
        self.stack.addWidget(self.import_scroll)
        self._add_page("dashboard", DashboardPage(self))
        for key, (_, owner) in FEATURES.items():
            self._add_page(key, _placeholder(owner))
        self._add_page("about", _about())

        self.feedback = FeedbackBar()
        self.setStatusBar(self.feedback)
        help_menu = self.menuBar().addMenu("&Bantuan")
        help_menu.addAction("About", lambda: self.navigate("about"))
        self.menuBar().hide()
        open_shortcut = QShortcut("Ctrl+O", self)
        open_shortcut.activated.connect(self._open_file)

    def _open_file(self) -> None:
        if not self.busy:
            self.navigate("import")
            self.import_page.select_button.click()

    def _toggle_theme(self) -> None:
        self._apply_theme(DARK if self.theme is LIGHT else LIGHT)

    def _apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.setPalette(theme.palette())
        self.setStyleSheet(stylesheet(theme))
        self.brand_mark.setPixmap(studio_icon("process", theme.accent).pixmap(24, 24))
        next_theme = "Terang" if theme is DARK else "Gelap"
        self.theme_button.setText(next_theme)
        self.theme_button.setToolTip(f"Ganti ke tema {next_theme.lower()}")
        self.theme_button.setAccessibleName(self.theme_button.toolTip())
        self.theme_changed.emit(theme)

    def _add_page(self, page_key: str, page: QWidget) -> None:
        self._page_widgets[page_key] = page
        self.stack.addWidget(page)

    def navigate(self, page_key: str) -> None:
        """Open a page by its stable integration key."""
        group, pages = next(
            ((group, pages) for group, _, pages in WORKSPACES if page_key in pages),
            ("about", ("about",)),
        )
        self._active_page = page_key
        if group != "about":
            self._visited[group] = page_key
        self.rail.select(group)
        was_blocked = self.navigation.blockSignals(True)
        if group != self._active_workspace:
            while self.navigation.count():
                self.navigation.removeTab(0)
            for page in pages:
                index = self.navigation.addTab(PAGES[page])
                self.navigation.setTabData(index, page)
            self._active_workspace = group
        self.navigation.setCurrentIndex(pages.index(page_key))
        self.navigation.setVisible(len(pages) > 1)
        self.navigation.blockSignals(was_blocked)
        self._show_page(page_key)

    @Slot(int)
    def _tab_changed(self, index: int) -> None:
        if index >= 0:
            self.navigate(self.navigation.tabData(index))

    @Slot(str)
    def _open_workspace(self, key: str) -> None:
        default_page = next(pages[0] for group, _, pages in WORKSPACES if group == key)
        self.navigate(self._visited.get(key, default_page))

    def _show_page(self, page_key: str) -> None:
        self.page_title.setText(PAGES[page_key])
        self._adapt_chrome()
        self._show_preset_notice()
        if page_key in ("import", "overview"):
            self.import_page.show_section(page_key)
            self.stack.setCurrentWidget(self.import_scroll)
            self.import_scroll.verticalScrollBar().setValue(0)
            return
        self.stack.setCurrentWidget(self._page_widgets[page_key])

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "page_title"):
            self._adapt_chrome()

    def _adapt_chrome(self) -> None:
        self.rail.adapt(self.width())
        self.dataset_bar.set_compact(self.width() < 990)
        self.page_title.setVisible(self.height() >= 620 or self.navigation.count() < 2)

    def install_page(
        self, page_key: str, page: QWidget, controls: TaskControls | None = None
    ) -> None:
        """Replace a feature placeholder with a PIC-owned widget while idle."""
        if page_key not in FEATURES:
            raise ValueError(f"Halaman fitur tidak dikenal: {page_key}")
        if self.busy or self._close_requested:
            raise RuntimeError("Tunggu proses selesai sebelum memasang halaman.")
        previous = self._page_widgets[page_key]
        was_visible = self.stack.currentWidget() is previous
        self._task_controls.pop(page_key, None)
        self._last_tasks.pop(page_key, None)
        self.state.clear_result(page_key)
        self.stack.removeWidget(previous)
        previous.deleteLater()
        self._add_page(page_key, page)
        if controls is not None:
            self._task_controls[page_key] = controls
            controls.reset_requested.connect(partial(self.reset_result, page_key))
            controls.rerun_requested.connect(partial(self.rerun_task, page_key))
        if was_visible:
            self.stack.setCurrentWidget(page)
        self._sync_controls()

    def run_task(
        self, page_key: str, description: str, operation: Callable[[ActiveDataset], Any], *, remember: bool = True,
        on_result: Callable[[Any], None] | None = None,
    ) -> bool:
        """Run one registered feature operation using the current dataset."""
        return self._start_task(FeatureTask(
            page_key, description, operation, publish=on_result is None, remember=remember, on_result=on_result,
        ))

    def register_preset(self, page_key: str, activities: tuple[str, ...]) -> None:
        self._preset_requirements[page_key] = activities
        self._sync_controls()

    def preset_issue(self, page_key: str) -> str:
        dataset = self.state.dataset
        requirements = self._preset_requirements.get(page_key)
        if dataset is None or requirements is None or "activity_frequency" not in dataset.overview:
            return ""
        available = {label.strip().casefold() for label in dataset.overview["activity_frequency"]}
        missing = [label for label in requirements if label.casefold() not in available]
        if missing:
            return f"Preset BPIC17 memerlukan aktivitas berikut di log aktif: {', '.join(missing)}."
        return ""

    def _show_preset_notice(self) -> None:
        message = self.preset_issue(self._active_page)
        self.preset_notice.setVisible(bool(message))
        self.preset_notice.setText(message)

    def run_export(self, page_key: str, description: str, operation: Callable[[], Any]) -> bool:
        """Use the shared worker and feedback while retaining the displayed result."""
        return self._start_task(FeatureTask(page_key, description, lambda _: operation(), publish=False))

    def rerun_task(self, page_key: str) -> bool:
        """Repeat the last requested operation for this dataset and page."""
        task = self._last_tasks.get(page_key)
        return self._start_task(task) if task is not None else False

    def reset_result(self, page_key: str) -> None:
        """Clear the page's result and retain its operation for re-run."""
        if self.busy or self._close_requested or not self.state.has_result(page_key):
            return
        self.state.clear_result(page_key)
        self._sync_controls()
        self.feedback.display(f"Hasil {PAGES[page_key]} direset.")

    def _start_task(self, task: FeatureTask) -> bool:
        if self.busy or self._close_requested:
            return False
        if task.page_key not in FEATURES:
            raise ValueError(f"Halaman fitur tidak dikenal: {task.page_key}")
        dataset = self.state.dataset
        if dataset is None:
            self.feedback.display("Impor dataset XES sebelum menjalankan proses.", "error")
            return False
        issue = self.preset_issue(task.page_key)
        if issue:
            self.feedback.display(issue, "error")
            return False

        thread = TaskThread(partial(task.operation, dataset), task.description, self)
        thread.finished.connect(self._task_finished, Qt.ConnectionType.QueuedConnection)
        self._task = RunningTask(task, dataset, thread)
        if task.publish:
            if task.remember:
                self._last_tasks[task.page_key] = task
            self.state.clear_result(task.page_key)
        self.feedback.display(f"{task.description} sedang berjalan…", "busy")
        self._sync_controls()
        if task.publish or task.on_result:
            self.task_started.emit(task.page_key)
        thread.start()
        return True

    @Slot()
    def _task_finished(self) -> None:
        if self._task is None:
            return
        task = self._task.task
        dataset = self._task.dataset
        thread = self._task.thread
        if dataset is not self.state.dataset:
            self.feedback.display("Dataset aktif berubah. Hasil proses sebelumnya diabaikan.")
        elif thread.error is not None:
            self.feedback.display(f"{task.description} gagal. {thread.error}", "error")
            if task.publish or task.on_result:
                self.task_failed.emit(task.page_key, thread.error)
        else:
            if task.publish:
                self.state.save_result(dataset, task.page_key, thread.result)
            if task.on_result is not None:
                task.on_result(thread.result)
            if isinstance(thread.result, ModelEvaluation) and thread.result.completion_label != "Evaluasi selesai":
                self.feedback.display(f"{thread.result.completion_label} · {thread.result.model.name}.")
            else:
                self.feedback.display(f"{task.description} selesai.", "success")
        self._task = None
        thread.deleteLater()
        self._operation_finished()

    @Slot(str)
    def _import_started(self, path: str) -> None:
        self._pending_import = path
        self.feedback.display(f"Mengimpor {Path(path).name}…", "busy")
        self._sync_controls()

    @Slot(str)
    def _import_status(self, message: str) -> None:
        if self._pending_import is not None and not self._close_requested:
            self.feedback.display(message, "busy")

    @Slot(object, object, object)
    def _dataset_loaded(self, log: Any, metadata: dict[str, Any], overview: dict[str, Any]) -> None:
        if not self._close_requested:
            self.state.activate(ActiveDataset(log, metadata, overview))
        self._finish_import(f"{metadata['file_name']} siap digunakan.", "success")

    @Slot(object)
    def _active_dataset_changed(self, dataset: ActiveDataset) -> None:
        self._last_tasks.clear()
        self.dataset_bar.set_dataset(dataset)
        self.import_page.show_working_overview(dataset.overview)
        self._show_preset_notice()
        self._sync_controls()

    @Slot(object, object, object)
    def _validation_failed(
        self, _log: Any, _metadata: dict[str, Any], validation: dict[str, Any]
    ) -> None:
        errors = validation.get("errors") or ["Atribut atau nilai wajib tidak valid."]
        self._load_failed(" ".join(errors))

    @Slot(str)
    def _load_failed(self, message: str) -> None:
        filename = Path(self._pending_import).name if self._pending_import else "XES"
        dataset = self.state.dataset
        context = "Belum ada dataset aktif."
        if dataset is not None:
            context = f"Dataset aktif tetap {dataset.metadata['file_name']}."
        LOGGER.warning("Impor %s gagal: %s", filename, message)
        self._finish_import(f"Impor {filename} gagal. {context} {message}", "error")

    def _finish_import(self, message: str, tone: str) -> None:
        # The panel reports its outcome before cleaning up its child QThread.
        # Keep the import button disabled until the panel can accept a new import.
        self.import_page.select_button.setEnabled(False)
        thread = self.import_page.findChild(QThread)
        if thread is None:
            self._report_import_finished(message, tone)
        else:
            thread.destroyed.connect(lambda: self._report_import_finished(message, tone))

    def _report_import_finished(self, message: str, tone: str) -> None:
        self._pending_import = None
        self.feedback.display(message, tone)
        self._operation_finished()

    def _sync_controls(self) -> None:
        ready = not self.busy and not self._close_requested
        self.import_page.select_button.setEnabled(ready)
        for key, controls in self._task_controls.items():
            controls.set_availability(
                run=ready and self.state.dataset is not None and not self.preset_issue(key),
                reset=ready and self.state.has_result(key),
                rerun=ready and key in self._last_tasks,
            )
        self.operations_available.emit(ready)

    def _operation_finished(self) -> None:
        self._sync_controls()
        if self._close_requested and not self.busy:
            QTimer.singleShot(0, self.close)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt API name
        if self.busy:
            self._close_requested = True
            self.shutdown_requested.emit()
            self.feedback.display("Menunggu proses selesai sebelum menutup aplikasi…", "busy")
            self._sync_controls()
            event.ignore()
            return
        self.import_page.close()
        super().closeEvent(event)
