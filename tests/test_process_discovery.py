"""Regression checks for Stage 2 mining, shared state, and Petri-net controls."""

import csv
import os
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pm4py
from pm4py.objects.log.obj import Event, EventLog, Trace
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QFileDialog

from gui.app_state import ActiveDataset
from gui.main_window import MainWindow
from gui.pages.model_comparison_page import PAGE_KEY as COMPARISON
from gui.pages.process_discovery_page import PAGE_KEY, QUALITY_KEY, ModelPanel
from main import setup_feature_pages
from modules.process_discovery import (
    MINERS, _soundness_result, discover_model, discover_process_models, evaluate_model, prepare_log, retry_soundness,
)


def fixture() -> EventLog:
    log = EventLog()
    for number, end in enumerate(("C", "D")):
        events = [
            Event({"concept:name": "A", "lifecycle:transition": "schedule"}),
            Event({"concept:name": "A", "lifecycle:transition": "complete"}),
            Event({"concept:name": "B", "lifecycle:transition": "complete"}),
            Event({"concept:name": end, "lifecycle:transition": "complete"}),
        ]
        log.append(Trace(events, attributes={"concept:name": str(number)}))
    log.append(Trace(
        [Event({"concept:name": "Pending", "lifecycle:transition": "start"})],
        attributes={"concept:name": "2"},
    ))
    for trace in log:
        for event in trace:
            event["time:timestamp"] = datetime(2017, 1, 1, tzinfo=timezone.utc)
    return log


class DiscoveryTests(unittest.TestCase):
    def test_soundness_tuple_invalid_return_and_diagnostics(self):
        model = discover_model(prepare_log(fixture(), "complete"), MINERS[2])
        args = model.net, model.initial, model.final
        with patch("pm4py.check_soundness", return_value=(False, {"diagnostic_messages": ["deadlock"]})):
            result = _soundness_result(*args)
        self.assertEqual(result["status"], "Not Sound")
        self.assertEqual(result["diagnostics"], "deadlock")
        with patch("pm4py.check_soundness", return_value=("true", {})), self.assertLogs("modules.process_discovery"):
            self.assertEqual(_soundness_result(*args)["status"], "N/A")

    def test_subset_and_invalid_model(self):
        prepared = prepare_log(fixture(), "all", "test.xes", case_limit=2)
        self.assertEqual([trace.attributes["concept:name"] for trace in prepared.log], ["0", "1"])
        self.assertEqual((prepared.metadata["case_count"], prepared.metadata["event_count"]), (2, 8))
        with patch("pm4py.discover_petri_net_alpha", return_value=(None, None, None)):
            with self.assertRaisesRegex(ValueError, "Petri net"):
                discover_model(prepared, MINERS[0])

    def test_independent_metrics_survive_soundness_timeout(self):
        prepared = prepare_log(fixture(), "complete")
        model = discover_model(prepared, MINERS[2])
        result = evaluate_model(model, soundness_timeout=0.001)
        self.assertEqual(result.metrics["soundness"]["status"], "N/A")
        self.assertIn("batas", result.metrics["soundness"]["error"])
        args = (prepared.log, model.net, model.initial, model.final)
        expected = {
            "fitness": pm4py.fitness_token_based_replay(*args)["log_fitness"],
            "precision": pm4py.precision_token_based_replay(*args),
            "generalization": pm4py.generalization_tbr(*args),
            "simplicity": pm4py.simplicity_petri_net(*args[1:]),
        }
        for key, value in expected.items():
            self.assertAlmostEqual(result.metrics[key]["value"], value)

    def test_soundness_retry_can_be_stopped_and_then_completed(self):
        model = discover_model(prepare_log(fixture(), "complete"), MINERS[2])
        result = evaluate_model(model, soundness_timeout=0.001)
        stop_after_start = iter((False, True))
        stopped = retry_soundness(result, lambda: next(stop_after_start))
        self.assertEqual(stopped.metrics["soundness"]["outcome"], "CANCELLED")
        recovered = retry_soundness(stopped, lambda: False)
        self.assertEqual(recovered.metrics["soundness"]["outcome"], "SOUND")
        self.assertEqual(result.metrics["soundness"]["outcome"], "TIMEOUT")
        self.assertIs(recovered.model, model)
        for name in ("fitness", "precision", "generalization", "simplicity"):
            self.assertIs(recovered.metrics[name], result.metrics[name])

    def test_pm4py_soundness_and_quality_metrics_are_reported(self):
        result = discover_process_models(fixture())
        required = {"soundness", "fitness", "precision", "generalization", "simplicity"}
        for model in result["models"].values():
            evaluation = model["evaluation"]
            self.assertEqual(set(evaluation), required)
            self.assertIn(evaluation["soundness"]["status"], {"Sound", "Not Sound", "N/A"})
            for name in required - {"soundness"}:
                self.assertIn(evaluation[name]["status"], {"OK", "N/A"})
                if evaluation[name]["status"] == "OK":
                    self.assertIsInstance(evaluation[name]["value"], float)

    def test_metric_failure_is_explicitly_na(self):
        with patch("pm4py.precision_token_based_replay", side_effect=RuntimeError("precision unavailable")):
            result = discover_process_models(fixture())
        for model in result["models"].values():
            metric = model["evaluation"]["precision"]
            self.assertEqual(metric["status"], "N/A")
            self.assertIsNone(metric["value"])
            self.assertIn("precision unavailable", metric["error"])

    def test_complete_filter_keeps_order_boundaries_and_original_log(self):
        log = fixture()
        original = [[dict(event) for event in trace] for trace in log]
        with patch("pm4py.discover_petri_net_alpha", wraps=pm4py.discover_petri_net_alpha) as alpha:
            result = discover_process_models(log)
        projection = alpha.call_args.args[0]
        self.assertEqual(
            [[event["concept:name"] for event in trace] for trace in projection],
            [["A", "B", "C"], ["A", "B", "D"]],
        )
        self.assertEqual([[dict(event) for event in trace] for trace in log], original)
        self.assertEqual(tuple(result["models"]), MINERS)
        self.assertEqual((result["case_count"], result["source_case_count"]), (2, 3))
        self.assertEqual((result["event_count"], result["source_event_count"]), (6, 9))
        for model in result["models"].values():
            nodes = {node["id"]: node for node in model["nodes"]}
            self.assertEqual(model["arcs"], len(model["edges"]))
            self.assertTrue(any(node["initial"] for node in nodes.values()))
            self.assertTrue(any(node["final"] for node in nodes.values()))
            self.assertTrue(all(nodes[a]["kind"] != nodes[b]["kind"] for a, b in model["edges"]))

    def test_scope_and_threshold_controls(self):
        log = fixture()
        with (
            patch("pm4py.discover_petri_net_heuristics", wraps=pm4py.discover_petri_net_heuristics) as heu,
            patch("pm4py.discover_petri_net_inductive", wraps=pm4py.discover_petri_net_inductive) as ind,
        ):
            result = discover_process_models(log, event_scope="all", dependency_threshold=0.8, noise_threshold=0.2)
        self.assertIs(heu.call_args.args[0], ind.call_args.args[0])
        self.assertEqual(heu.call_args.kwargs["dependency_threshold"], 0.8)
        self.assertEqual(ind.call_args.kwargs["noise_threshold"], 0.2)
        self.assertFalse(result["lifecycle_filtered"])
        self.assertEqual((result["case_count"], result["event_count"]), (3, 9))
        with self.assertRaisesRegex(ValueError, "antara 0 dan 1"):
            discover_process_models(log, noise_threshold=float("nan"))

    def test_auto_falls_back_and_explicit_complete_fails_clearly(self):
        log = EventLog([Trace([Event({"concept:name": "A"}), Event({"concept:name": "B"})])])
        self.assertFalse(discover_process_models(log)["lifecycle_filtered"])
        with self.assertRaisesRegex(ValueError, "Tidak ada event berstatus complete"):
            discover_process_models(log, event_scope="complete")
        with self.assertRaisesRegex(ValueError, "Dataset tidak memiliki event"):
            discover_process_models(EventLog(), event_scope="all")

    def test_preserves_other_models_when_one_fails(self):
        with (
            patch("pm4py.discover_petri_net_alpha", side_effect=RuntimeError("alpha gagal")),
            self.assertLogs("modules.process_discovery", "ERROR"),
        ):
            result = discover_process_models(fixture())
        self.assertEqual(tuple(result["models"]), MINERS[1:])
        self.assertEqual(result["errors"], {MINERS[0]: "alpha gagal"})


class DiscoveryGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def wait_for(self, condition, timeout_ms=12_000):
        if condition():
            return
        loop = QEventLoop()
        timer = QTimer(loop)

        def check():
            if condition():
                loop.quit()

        timer.timeout.connect(check)
        timer.start(10)
        QTimer.singleShot(timeout_ms, loop, loop.quit)
        loop.exec()
        self.assertTrue(condition())

    def test_discovery_can_recover_from_empty_lifecycle_scope(self):
        window = MainWindow()
        setup_feature_pages(window)
        page = window._page_widgets[PAGE_KEY]
        log = EventLog([Trace(
            [Event({"concept:name": "A"}), Event({"concept:name": "B"})],
            attributes={"concept:name": "case-1"},
        )])
        window.state.activate(ActiveDataset(log, {
            "file_name": "no-lifecycle.xes", "case_count": 1, "event_count": 2,
        }, {}))
        window.navigate(PAGE_KEY)
        try:
            page.event_scope.setCurrentIndex(page.event_scope.findData("complete"))
            with self.assertLogs("gui.workers", "ERROR"):
                page.run_button.click()
                self.wait_for(lambda: not window.busy)
            self.assertIn("Tidak ada event berstatus complete", page._empty_text.text())
            self.assertFalse(window.state.has_result(PAGE_KEY))
            page.event_scope.setCurrentIndex(page.event_scope.findData("all"))
            page.run_button.click()
            self.wait_for(lambda: not window.busy)
            self.assertTrue(window.state.has_result(PAGE_KEY))
        finally:
            explorer = window._page_widgets["case_explorer"]
            self.wait_for(lambda: not window.busy and not explorer.is_indexing())
            window.close()
            window.deleteLater()

    def test_comparison_retries_only_pending_soundness(self):
        window = MainWindow()
        setup_feature_pages(window)
        window.show()
        comparison = window._page_widgets[COMPARISON]
        log = fixture()
        window.state.activate(ActiveDataset(log, {
            "file_name": "fixture.xes", "case_count": len(log), "event_count": sum(map(len, log)),
        }, {}))
        window.navigate(COMPARISON)
        try:
            comparison.discover_button.click()
            self.wait_for(lambda: not window.busy)
            comparison.tabs.setCurrentIndex(1)
            for row in range(comparison.activity_picker.count()):
                item = comparison.activity_picker.item(row)
                if item.text() in {"A", "B"}:
                    item.setSelected(True)
            comparison.relate_button.click()
            self.wait_for(lambda: not window.busy)
            self.assertEqual(comparison.relations.model().index(0, 0).data(), "A / B")

            def force_timeout(model, progress):
                result = evaluate_model(model, progress)
                if model.name != MINERS[2]:
                    return result
                soundness = {
                    "status": "N/A", "outcome": "TIMEOUT", "value": None,
                    "diagnostics": None, "error": "Timeout pengujian",
                }
                return replace(result, metrics={**result.metrics, "soundness": soundness})

            with patch("gui.pages.model_comparison_page.evaluate_model", side_effect=force_timeout):
                comparison.evaluate_button.click()
                self.wait_for(lambda: not window.busy, timeout_ms=60_000)
            self.assertTrue(comparison.retry_button.isVisible())
            comparison.retry_button.click()
            comparison.stop_button.click()
            self.wait_for(lambda: not window.busy, timeout_ms=30_000)
            self.assertTrue(comparison.retry_button.isVisible())
            self.assertTrue(comparison.stop_button.isHidden())
            before = comparison._evaluations.copy()
            with patch("gui.pages.model_comparison_page.retry_soundness", wraps=retry_soundness) as retry:
                comparison.retry_button.click()
                self.assertTrue(comparison.stop_button.isVisible())
                self.wait_for(lambda: not window.busy, timeout_ms=30_000)
                retry.assert_called_once()
                self.assertIs(retry.call_args.args[0], before[MINERS[2]])
            self.assertTrue(comparison.retry_button.isHidden())
            self.assertEqual(comparison.quality.model().index(0, 3).data(), "Sound")
            self.assertIs(comparison._evaluations[MINERS[0]], before[MINERS[0]])
            self.assertIs(comparison._evaluations[MINERS[2]].metrics["fitness"], before[MINERS[2]].metrics["fitness"])
        finally:
            explorer = window._page_widgets["case_explorer"]
            self.wait_for(lambda: not window.busy and not explorer.is_indexing())
            window.close()
            window.deleteLater()

    def test_discovery_canvas_quality_exports_algorithms_and_dataset_change(self):
        window = MainWindow()
        setup_feature_pages(window)
        window.show()
        page = window._page_widgets[PAGE_KEY]
        quality = window._page_widgets[QUALITY_KEY]

        def activate(log, filename):
            window.state.activate(ActiveDataset(log, {
                "file_name": filename, "case_count": len(log),
                "event_count": sum(len(trace) for trace in log),
            }, {}))

        try:
            window.navigate(PAGE_KEY)
            self.assertFalse(page.run_button.isEnabled())
            activate(fixture(), "fixture.xes")
            page.event_scope.setCurrentIndex(page.event_scope.findData("complete"))
            page.run_button.click()
            self.assertTrue(window.busy)
            self.assertFalse(page.event_scope.isEnabled())
            self.wait_for(lambda: not window.busy)
            alpha = window.state.result(PAGE_KEY)[0]
            self.assertEqual(alpha.name, MINERS[0])
            self.assertEqual(alpha.prepared.metadata["event_count"], 6)
            self.assertFalse(window.state.has_result(QUALITY_KEY))
            panel = page.findChild(ModelPanel)
            self.assertIsNotNone(panel)
            self.app.processEvents()
            choices = panel.activity
            self.assertEqual(choices.currentIndex(), -1)
            choices.setCurrentIndex(choices.findText("B"))
            choices.textActivated.emit("B")
            self.assertEqual(panel.view.transform().m11(), 1.0)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "petri-net"
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "PNG")):
                    panel.save_button.click()
                self.wait_for(lambda: not window.busy)
                image = QImage(str(path.with_suffix(".png")))
                self.assertFalse(image.isNull())
                self.assertGreater(image.width(), 100)
                path = Path(tmp) / "petri-vector"
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "SVG (*.svg)")):
                    panel.save_button.click()
                self.wait_for(lambda: not window.busy)
                self.assertTrue(QSvgRenderer(str(path.with_suffix(".svg"))).isValid())
                window.theme_button.click()
                self.assertEqual(panel.view.transform().m11(), 1.0)
                self.assertIs(window.state.result(PAGE_KEY)[0], alpha)

                window.navigate(QUALITY_KEY)
                quality.run_button.click()
                self.wait_for(lambda: not window.busy, timeout_ms=85_000)
                outcome = window.state.result(QUALITY_KEY)
                self.assertIs(outcome.model, alpha)
                self.assertIn(outcome.metrics["soundness"]["status"], {"Sound", "Not Sound"})
                path = Path(tmp) / "quality.csv"
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "CSV")):
                    quality.export_button.click()
                self.wait_for(lambda: not window.busy)
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                self.assertEqual(len(rows), 5)
                self.assertTrue(all(row["Miner"] == MINERS[0] for row in rows))
                self.assertIs(window.state.result(QUALITY_KEY), outcome)

            window.navigate(PAGE_KEY)
            page.algorithm.setCurrentIndex(page.algorithm.findData(MINERS[2]))
            self.assertIsNone(window.state.result(PAGE_KEY))
            self.assertIsNone(window.state.result(QUALITY_KEY))
            self.assertFalse(quality.run_button.isEnabled())
            page.run_button.click()
            self.wait_for(lambda: not window.busy)
            inductive = window.state.result(PAGE_KEY)[0]
            self.assertIs(inductive.prepared, alpha.prepared)
            self.assertEqual(inductive.parameters, {"noise_threshold": 0.0})
            activate(fixture(), "replacement.xes")
            self.assertIsNone(window.state.result(PAGE_KEY))
            self.assertIsNone(window.state.result(QUALITY_KEY))
            self.assertTrue(quality.export_button.isHidden())
        finally:
            explorer = window._page_widgets["case_explorer"]
            self.wait_for(lambda: not window.busy and not explorer.is_indexing())
            window.close()
            window.deleteLater()


if __name__ == "__main__":
    unittest.main()
