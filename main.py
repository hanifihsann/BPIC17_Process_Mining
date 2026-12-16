"""Entry point for Process Intelligence Studio."""

import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from gui.main_window import MainWindow
from gui.pages import install_anggota4_pages
from gui.styles import STYLESHEET


def setup_feature_pages(window: MainWindow) -> None:
    """Mount completed feature pages onto MainWindow."""
    from gui.pages.exercise_117_page import Exercise117Page
    from gui.pages.export_page import ExportPage
    from gui.pages.exercise_115_118_page import Exercise115118Page
    from gui.pages.process_discovery_page import ProcessDiscoveryPage
    from gui.pages.model_quality_page import ModelQualityPage
    from gui.pages.model_comparison_page import ModelComparisonPage
    from gui.pages.log_explorer_page import LogExplorerPage
    from gui.pages.log_filters_page import LogFiltersPage
    from modules import exercise_117, exercise_115_118, exercise_1122

    window.register_preset("exercise_117", (
        exercise_117.DEFAULT_ACCEPTED_ACTIVITY, exercise_117.DEFAULT_REFUSED_ACTIVITY,
        exercise_117.DEFAULT_CANCELLED_ACTIVITY,
    ))
    window.register_preset("exercise_115_118", (exercise_115_118.DEFAULT_ACTIVITY,))
    window.register_preset("exercise_1122", (exercise_1122.DEFAULT_CANCELLED_ACTIVITY, exercise_1122.DEFAULT_ACCEPTED_ACTIVITY))

    discovery = ProcessDiscoveryPage(window)
    quality = ModelQualityPage(window)
    discovery.evaluation_requested.connect(quality.open_evaluation)
    window.install_page("process_discovery", discovery)
    window.install_page("model_quality", quality)
    window.install_page("model_comparison", ModelComparisonPage(window))

    # Hasta: Exercises 11.15 and 11.18
    ex115118_page = Exercise115118Page()
    window.install_page(
        "exercise_115_118",
        ex115118_page,
        ex115118_page.bind_main_window(window),
    )

    # Member 2: Exercise 11.7
    ex117_page = Exercise117Page()
    ex117_page.bind_main_window(window)
    window.install_page("exercise_117", ex117_page)

    # Member 2: Export Results
    export_page = ExportPage(window.state, host_window=window)
    window.install_page("export", export_page)

    # Member 4: Case Explorer & Exercise 11.22
    _, ce_page = install_anggota4_pages(window)

    def open_in_ce(case_id, evidence):
        window.navigate("case_explorer")
        ce_page.open_case(case_id, evidence)

    ex117_page.open_case_requested.connect(open_in_ce)
    ex115118_page.open_case_requested.connect(open_in_ce)
    filters = LogFiltersPage(window, open_in_ce)
    window.install_page("log_filters", filters)
    window.install_page("log_explorer", LogExplorerPage(window, filters, open_in_ce))


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    app = QApplication(sys.argv)
    app.setApplicationName("Process Intelligence Studio")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    setup_feature_pages(window)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
