"""Reproduce Exercise 11.10 through the desktop GUI on the original Sepsis XES."""

from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

os.environ.setdefault("TQDM_DISABLE", "1")

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from gui.main_window import MainWindow
from gui.pages.process_discovery_page import PAGE_KEY, QUALITY_KEY, ModelPanel
from gui.styles import STYLESHEET
from main import setup_feature_pages
from modules.process_discovery import METRICS, MINERS, SOUNDNESS_LABELS
from tests.verify_bpic17 import wait_until


def verify(xes: Path, output: Path | None, exports: Path, subset: int, *, sweep: bool = False) -> dict:
    app = QApplication([])
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    setup_feature_pages(window)
    window.resize(1366, 768)
    window.show()
    app.processEvents()
    default_size = window.size()

    def capture(name: str) -> None:
        app.processEvents()
        if output is not None and not window.grab().save(str(output / f"{name}.png")):
            raise OSError(f"Gagal menyimpan screenshot {name}")

    discovery = window._page_widgets[PAGE_KEY]
    quality = window._page_widgets[QUALITY_KEY]
    explorer = window._page_widgets["case_explorer"]
    ticks = []
    timer = QTimer(window)
    timer.setInterval(40)
    timer.timeout.connect(lambda: ticks.append(perf_counter()))
    timer.start()
    artifacts = {}
    try:
        assert window.page_title.text() == "Dashboard"
        capture("01_dashboard_empty")
        window.rail.buttons["data"].setFocus()
        QTest.keyClick(window.rail.buttons["data"], Qt.Key.Key_Space)
        assert window.page_title.text() == "Import Dataset"
        window.navigation.setFocus()
        QTest.keyClick(window.navigation, Qt.Key.Key_Right)
        assert window.page_title.text() == "Overview"
        QTest.keyClick(window.navigation, Qt.Key.Key_Left)
        assert window.page_title.text() == "Import Dataset"
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(xes), "XES")):
            window.import_page.select_button.click()
        assert window.busy and not window.import_page.select_button.isEnabled()
        capture("02_import_loading")
        wait_until(lambda: not window.busy, "Impor Sepsis")
        dataset = window.state.dataset
        assert dataset and dataset.metadata["validation"]["valid"], window.feedback.message_label.toolTip()
        assert (dataset.metadata["case_count"], dataset.metadata["event_count"]) == (1050, 15214)
        assert len(dataset.overview["activity_frequency"]) == 16
        assert window.import_page.activity_count_label.text() == "16"
        capture("03_import_valid")
        window.navigate("dashboard")
        capture("04_dashboard_sepsis")
        window.navigate("import")
        window.import_page.overview_button.click()
        for key in ("exercise_117", "exercise_115_118", "exercise_1122"):
            window.navigate(key)
            assert window.preset_notice.isVisible()
            page = window._page_widgets[key]
            button = page.run_button if key == "exercise_117" else page.task_controls.run_button
            assert not button.isEnabled()
        capture("05_preset_context")
        window.navigate("case_explorer")
        wait_until(lambda: not explorer.is_indexing(), "Indeks Case Explorer")
        case_id = dataset.log[0].attributes["concept:name"]
        explorer.open_case(case_id)
        assert explorer.event_table.rowCount() == len(dataset.log[0])
        window.navigate("overview")
        capture("06_overview")
        window.import_page.discovery_button.click()
        assert window.stack.currentWidget() is discovery
        assert discovery.event_scope.currentData() == "all" and discovery.case_limit.value() == 0
        capture("07_discovery_empty")

        def experiment(name, prefix, first: int, noise: float = 0.0, *, inspect_view: bool = True) -> dict:
            window.navigate(PAGE_KEY)
            discovery.case_limit.setValue(first)
            discovery.algorithm.setCurrentIndex(discovery.algorithm.findData(name))
            discovery.noise_threshold.setValue(noise)
            assert not window.state.has_result(QUALITY_KEY)
            if not inspect_view:
                assert not window.state.has_result(PAGE_KEY)
            discovery.run_button.click()
            assert window.busy and not discovery.algorithm.isEnabled()
            wait_until(lambda: not window.busy, name)
            result = window.state.result(PAGE_KEY)
            assert result, window.feedback.message_label.toolTip()
            model, _ = result
            assert model.name == name and model.initial and model.final
            if name == MINERS[2]:
                assert model.parameters["noise_threshold"] == noise
            assert model.prepared.metadata["case_limit"] == first
            assert model.prepared.metadata["case_count"] == (first or 1050)
            assert model.prepared.metadata["event_scope"] == "all"
            assert len(model.prepared.log) == (first or 1050)
            assert model.diagram["arcs"] and model.diagram["places"]
            assert any(node["initial"] for node in model.diagram["nodes"])
            assert any(node["final"] for node in model.diagram["nodes"])
            panel = discovery.findChild(ModelPanel)
            capture(f"{prefix}_petri_net")
            if first == 0 and inspect_view:
                before = panel.view.transform().m11()
                panel.view.zoom_by(1.25)
                assert panel.view.transform().m11() > before
                panel.view.reset_zoom()
                assert panel.view.transform().m11() == 1.0
                panel.view.fit_model()
                assert panel.view.transform().m11() <= 1.0
                image = exports / f"{prefix}.png"
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(image), "PNG")):
                    panel.save_button.click()
                wait_until(lambda: not window.busy, "Ekspor Petri net")
                assert QImage(str(image)).width() > 100
                window.resize(1920, 1080)
                capture(f"{prefix}_petri_net_1920")
                window.resize(780, 540)
                capture(f"{prefix}_petri_net_compact")
                window.resize(default_size)
            discovery.inspector.set_inspector_visible(True)
            capture(f"{prefix}_experiment")
            evaluation_started = perf_counter()
            previous_ticks = len(ticks)
            discovery.evaluate_button.click()
            assert window.stack.currentWidget() is quality
            assert window.busy and not quality.run_button.isEnabled()
            capture(f"{prefix}_quality_loading")
            wait_until(lambda: not window.busy, "Evaluasi " + name, timeout_ms=600_000)
            evaluation_finished = perf_counter()
            assert len(ticks) > previous_ticks, "Event loop tidak memproses timer selama evaluasi."
            evaluation = window.state.result(QUALITY_KEY)
            assert evaluation and evaluation.model is model, window.feedback.message_label.toolTip()
            for key in METRICS:
                assert evaluation.metrics[key]["status"] == "OK", evaluation.metrics
            soundness = evaluation.metrics["soundness"]
            assert soundness["status"] in {"Sound", "Not Sound", "N/A"}
            if soundness["status"] == "N/A":
                assert soundness["error"]
            assert quality.soundness_label.text() == SOUNDNESS_LABELS[soundness["outcome"]]
            assert quality.status_label.text().startswith(evaluation.completion_label)
            capture(f"{prefix}_quality")
            if quality.diagnostic_button.isVisible():
                quality.diagnostic_button.click()
                assert quality.diagnostics.toPlainText()
                capture(f"{prefix}_diagnostics")
            target = exports / f"{prefix}.csv"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "CSV")):
                quality.export_button.click()
            wait_until(lambda: not window.busy, "Ekspor kualitas")
            with target.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            assert len(rows) == 5 and all(row["Miner"] == name for row in rows)
            assert rows[0]["Outcome"] == soundness["outcome"]
            assert all(row["Event digunakan"] == str(model.prepared.metadata["event_count"]) for row in rows)
            assert window.state.result(QUALITY_KEY) is evaluation
            samples = [evaluation_started, *ticks[previous_ticks:], evaluation_finished]
            artifacts[prefix] = {
                "name": name, "metadata": model.prepared.metadata, "parameters": model.parameters,
                "diagram": {key: model.diagram[key] for key in (
                    "places", "visible_transitions", "silent_transitions", "arcs", "duration_seconds",
                )},
                "evaluation": evaluation.metrics, "evaluation_seconds": evaluation.duration_seconds,
                "initial_tokens": sorted(model.initial.values()), "final_tokens": sorted(model.final.values()),
                "timer_ticks": len(samples) - 2,
                "max_timer_gap_seconds": max(b - a for a, b in zip(samples, samples[1:])),
            }
            return {"projection": model.prepared, "soundness": soundness["status"]}

        alpha = experiment(MINERS[0], "alpha_full", 0)
        inductive = experiment(MINERS[2], "inductive_full", 0)
        assert alpha["projection"] is inductive["projection"]
        if sweep:
            for noise in (0.10, 0.20, 0.30, 0.50):
                tested = experiment(MINERS[2], f"inductive_{round(noise * 100):03}", 0, noise, inspect_view=False)
                assert tested["projection"] is inductive["projection"]
        if subset and "N/A" in (alpha["soundness"], inductive["soundness"]):
            alpha_subset = experiment(MINERS[0], "alpha_subset", subset)
            inductive_subset = experiment(MINERS[2], "inductive_subset", subset)
            assert alpha_subset["projection"] is inductive_subset["projection"]
            if sweep:
                heuristics_subset = experiment(MINERS[1], "heuristics_subset", subset)
                assert heuristics_subset["projection"] is alpha_subset["projection"]
        return {"resolution": [default_size.width(), default_size.height()], "experiments": artifacts}
    finally:
        wait_until(lambda: not window.busy and not explorer.is_indexing(), "Pembersihan")
        window.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xes", type=Path)
    parser.add_argument("--artifacts", type=Path, help="Folder PNG, CSV, dan hasil JSON")
    parser.add_argument("--subset", type=int, default=10, help="Case pertama jika soundness log penuh N/A")
    parser.add_argument("--sweep", action="store_true", help="Uji lima noise threshold dan Heuristics pada subset")
    args = parser.parse_args()
    if args.artifacts:
        args.artifacts.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sepsis-verify-") as temporary:
        result = verify(args.xes.resolve(), args.artifacts, args.artifacts or Path(temporary), args.subset, sweep=args.sweep)
    report = json.dumps(result, ensure_ascii=True, indent=2)
    if args.artifacts:
        (args.artifacts / "results.json").write_text(report + "\n", encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
