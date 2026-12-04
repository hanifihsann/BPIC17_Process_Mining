"""Capture and check Studio using a real XES in both themes and several window sizes."""

from __future__ import annotations

import argparse
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QFileDialog

from gui.main_window import MainWindow
from main import setup_feature_pages
from modules.process_discovery import MINERS
from tests.verify_bpic17 import wait_until


def verify(xes: Path, output: Path, *, layout_only: bool) -> None:
    app = QApplication([])
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    started = perf_counter()
    window = MainWindow()
    setup_feature_pages(window)
    window.resize(1366, 768)
    window.show()
    app.processEvents()
    print(f"Shell ready after {perf_counter() - started:.3f} s, Qt scale {window.devicePixelRatio():g}", flush=True)

    def capture(name: str) -> None:
        app.processEvents()
        assert window.grab().save(str(output / f"{name}.png")), name

    def visible(widget) -> None:
        assert widget.isVisible() and widget.parentWidget().rect().contains(widget.geometry()), widget

    discovery = window._page_widgets["process_discovery"]
    explorer = window._page_widgets["case_explorer"]
    quality = window._page_widgets["model_quality"]
    try:
        capture("dashboard_empty")
        window.navigate("import")
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(xes), "XES")):
            window.import_page.select_button.click()
        assert window.busy
        wait_until(lambda: not window.busy, "Import dataset")
        dataset = window.state.dataset
        assert dataset is not None
        capture("import")
        window.navigate("dashboard")
        capture("dashboard_light")
        window.theme_button.click()
        capture("dashboard_dark")
        window.navigate("overview")
        capture("overview_dark")
        window.navigate("case_explorer")
        wait_until(lambda: not explorer.is_indexing(), "Index cases")
        explorer.open_case(dataset.log[0].attributes["concept:name"])
        explorer.inspector.set_inspector_visible(True)
        assert "Timestamp" in explorer._event_attributes.toPlainText()
        capture("case_dark")
        window.theme_button.click()
        capture("case_light")

        window.navigate("process_discovery")
        discovery.algorithm.setCurrentIndex(discovery.algorithm.findData(MINERS[2]))
        discovery.run_button.click()
        wait_until(lambda: not window.busy, "Discover Inductive")
        model, _ = window.state.result("process_discovery")
        assert model.initial and model.final
        for width, height in ((1366, 768), (1600, 900), (1920, 1080), (780, 540)):
            window.resize(width, height)
            app.processEvents()
            if app.platformName() == "offscreen":
                assert (window.width(), window.height()) == (width, height), window.size()
            for control in (discovery.run_button, discovery._panel.save_button, discovery.evaluate_button):
                visible(control)
            assert window.dataset_bar.name_label.text(), "Nama dataset tidak terlihat pada header"
            print(f"Window {window.width()}x{window.height()}, canvas {discovery._panel.view.viewport().size()}", flush=True)
            capture(f"discovery_{width}")
        window.resize(1366, 768)
        window.theme_button.click()
        capture("discovery_dark")
        view = discovery._panel.view
        view.reset_zoom()
        discovery._panel._enlarge()
        dialog = discovery._panel._dialog
        assert dialog.isVisible() and dialog.isModal()
        dialog.close()
        capture("discovery_zoomed")
        path = output / "inductive.svg"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "SVG (*.svg)")):
            discovery._panel.save_button.click()
        wait_until(lambda: not window.busy, "Export SVG")
        assert QSvgRenderer(str(path)).isValid()

        if not layout_only:
            discovery.algorithm.setCurrentIndex(discovery.algorithm.findData(MINERS[0]))
            discovery.run_button.click()
            wait_until(lambda: not window.busy, "Discover Alpha")
            capture("discovery_alpha")
            discovery.evaluate_button.click()
            wait_until(lambda: not window.busy, "Evaluate Alpha")
            outcome = window.state.result("model_quality")
            assert outcome and outcome.model.name == MINERS[0]
            assert quality.soundness_label.isVisible()
            capture("quality_dark")
            window.theme_button.click()
            capture("quality_light")
            window.resize(780, 540)
            capture("quality_compact")
    finally:
        wait_until(lambda: not window.busy and not explorer.is_indexing(), "Close Studio")
        window.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xes", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--layout-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    verify(args.xes.resolve(), args.output, layout_only=args.layout_only)


if __name__ == "__main__":
    main()
