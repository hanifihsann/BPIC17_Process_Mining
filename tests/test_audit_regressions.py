"""Regression coverage for audit findings and general-purpose event logs."""

import csv
import multiprocessing
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("TQDM_DISABLE", "1")

import pm4py
from PySide6.QtWidgets import QApplication, QGraphicsPathItem

from gui.pages.exercise_117_page import Exercise117Page
from gui.widgets.petri_net_view import PetriNetView
from modules.data_loader import load_xes
from modules.exercise_117 import analyze_117
from modules.export_csv import export_model_evaluation, export_summary_to_csv
from modules.overview import calculate_overview
from modules.process_discovery import MINERS, _soundness_result, discover_model, evaluate_model, prepare_log


SCENARIOS = {
    "sequence": [("A", "B", "C")],
    "choice": [("A", "B", "D"), ("A", "C", "D")],
    "parallel": [("A", "B", "C", "D"), ("A", "C", "B", "D")],
    "self_loop": [("A", "B", "B", "C"), ("A", "B", "C")],
    "short_loop": [("A", "B", "C"), ("A", "B", "A", "B", "C")],
    "optional": [("A", "B", "C"), ("A", "C")],
    "unicode": [("Mulai <uji>", "Pilih & verifikasi", "Selesai ✓")],
    "singleton": [("A",)],
}
TIMESTAMP = "2026-01-02T00:00:00+00:00"


def write_log(path: Path, traces, *, typed_key=None) -> None:
    log = ET.Element("log")
    for case_id, names in enumerate(traces):
        trace = ET.SubElement(log, "trace")
        ET.SubElement(trace, "string", key="concept:name", value=f"Case {case_id}")
        ET.SubElement(trace, "string", key="extra:trace", value="audit")
        for index, name in enumerate(names):
            event = ET.SubElement(trace, "event")
            ET.SubElement(event, "int" if typed_key == "concept:name" else "string", key="concept:name", value=name)
            tag, val = ("int", "1234") if typed_key == "time:timestamp" else ("date", TIMESTAMP)
            ET.SubElement(event, tag, key="time:timestamp", value=val)
            ET.SubElement(event, "string", key="lifecycle:transition", value="start" if index == 0 else "complete")
            ET.SubElement(event, "int", key="extra:event", value=str(index))
    ET.ElementTree(log).write(path, encoding="utf-8", xml_declaration=True)


class GeneralPurposeAuditTests(unittest.TestCase):
    def test_general_logs_preserve_order_boundaries_attrs_and_repeated_events(self):
        with tempfile.TemporaryDirectory() as directory:
            for scenario, traces in SCENARIOS.items():
                with self.subTest(scenario=scenario):
                    xes = Path(directory, f"{scenario}.xes")
                    write_log(xes, traces)
                    log, metadata = load_xes(xes)
                    overview = calculate_overview(log, metadata)
                    self.assertTrue(metadata["validation"]["valid"])
                    self.assertEqual(overview["activity_frequency"], Counter(name for trace in traces for name in trace))
                    self.assertEqual(overview["case_count"], len(traces))
                    self.assertEqual(overview["event_count"], sum(map(len, traces)))
                    self.assertEqual(overview["mean_cycle_time_days"], 0)
                    self.assertEqual(log[0].attributes["extra:trace"], "audit")
                    self.assertEqual([event["extra:event"] for event in log[0]], list(range(len(traces[0]))))
                    self.assertEqual(pm4py.get_start_activities(log), Counter(trace[0] for trace in traces))
                    self.assertEqual(pm4py.get_end_activities(log), Counter(trace[-1] for trace in traces))
                    self.assertEqual(set(pm4py.get_variants(log)), set(traces))
                    all_events = prepare_log(log, "all")
                    self.assertEqual(
                        [tuple(event["concept:name"] for event in trace) for trace in all_events.log], traces,
                    )
                    model = discover_model(all_events, MINERS[2])
                    self.assertTrue(model.initial and model.final)
                    fitness = pm4py.fitness_token_based_replay(all_events.log, model.net, model.initial, model.final)
                    self.assertAlmostEqual(fitness["log_fitness"], 1.0)
                    self.assertEqual({t.label for t in model.net.transitions if t.label is not None},
                                     set(overview["activity_frequency"]))

    def test_xes_bad_types_empty_and_malformed(self):
        with tempfile.TemporaryDirectory() as directory:
            xes = Path(directory, "sample.xes")
            for key in ("concept:name", "time:timestamp"):
                with self.subTest(key=key):
                    write_log(xes, [("1234",)], typed_key=key)
                    _, metadata = load_xes(xes)
                    self.assertFalse(metadata["validation"]["valid"])
                    self.assertEqual(metadata["validation"]["invalid_value_counts"][key], 1)
            write_log(xes, [])
            _, metadata = load_xes(xes)
            self.assertFalse(metadata["validation"]["valid"])
            write_log(xes, [("A",)])
            xes.write_bytes(xes.read_bytes().removesuffix(b"</log>"))
            with self.assertRaises(RuntimeError):
                load_xes(xes)

    def test_complete_scope_limit_counts_cases_and_does_not_modify_input(self):
        with tempfile.TemporaryDirectory() as directory:
            xes = Path(directory, "mixed.xes")
            write_log(xes, [("A", "B", "B"), ("C",), ("D", "E")])
            log, _ = load_xes(xes)
            kept = prepare_log(log, "complete", case_limit=2)
            self.assertEqual((kept.metadata["case_count"], kept.metadata["event_count"]), (1, 2))
            self.assertEqual([event["concept:name"] for event in kept.log[0]], ["B", "B"])
            self.assertEqual([len(trace) for trace in log], [3, 1, 2])


class SoundnessAndViewAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            xes = Path(directory, "sequence.xes")
            write_log(xes, SCENARIOS["sequence"])
            log, _ = load_xes(xes)
        cls.model = discover_model(prepare_log(log, "all"), MINERS[2])

    def test_timeout_reaps_process_and_csv_distinguishes_timeout(self):
        children = {process.pid for process in multiprocessing.active_children()}
        result = evaluate_model(self.model, soundness_timeout=0.001)
        self.assertEqual({process.pid for process in multiprocessing.active_children()}, children)
        self.assertEqual(result.metrics["soundness"]["outcome"], "TIMEOUT")
        self.assertEqual(result.completion_label, "Evaluasi selesai sebagian")
        self.assertEqual(result.metrics["fitness"]["value"], 1.0)
        with tempfile.TemporaryDirectory() as directory:
            path = export_model_evaluation(result, Path(directory, "quality.csv"))
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = {row["Metrik"]: row for row in csv.DictReader(stream)}
            self.assertEqual(rows["soundness"]["Outcome"], "TIMEOUT")
            self.assertEqual(rows["soundness"]["Nilai"], "")

    def test_soundness_error_distinct_from_not_sound(self):
        args = self.model.net, self.model.initial, self.model.final
        with patch("pm4py.check_soundness", side_effect=RuntimeError("audit fixture")), self.assertLogs(
            "modules.process_discovery", "ERROR"
        ):
            error = _soundness_result(*args)
        self.assertEqual((error["outcome"], error["value"]), ("ERROR", None))
        self.assertEqual(_soundness_result(*args)["outcome"], "SOUND")

    def test_117_empty_group_is_distinguished_from_zero_day_mean(self):
        with tempfile.TemporaryDirectory() as directory:
            xes = Path(directory, "bpic17-shape.xes")
            write_log(xes, [("O_Cancelled", "O_Accepted"), ("O_Refused",)])
            log, _ = load_xes(xes)
            result = analyze_117(log)
            page = Exercise117Page()
            try:
                page._populate_results(result)
                self.assertEqual(page.summary_table.item(2, 6).text(), "0.0000")
                self.assertEqual(page.summary_table.item(4, 6).text(), "N/A")
            finally:
                page.close()
            out = export_summary_to_csv(result, Path(directory, "summary.csv"))
            with out.open(encoding="utf-8-sig", newline="") as stream:
                rows = {row["Kode"]: row for row in csv.DictReader(stream)}
            self.assertEqual(rows["11.7 C"]["Rata-rata Cycle Time (Hari)"], "0.0000")
            self.assertEqual(rows["11.7 E"]["Rata-rata Cycle Time (Hari)"], "N/A")

    def test_qt_scene_matches_sequence_net_directions_and_markings(self):
        model = self.model
        self.assertEqual((len(model.net.places), len(model.net.transitions), len(model.net.arcs)), (4, 3, 6))
        self.assertEqual((list(model.initial.values()), list(model.final.values())), ([1], [1]))
        nodes = {node["id"]: node for node in model.diagram["nodes"]}
        labels = {name: index for index, name in enumerate(("A", "B", "C"))}
        paths = {node_id: [] for node_id, node in nodes.items() if node["kind"] == "place"}
        for source, target in model.diagram["edges"]:
            if source in paths:
                paths[source].append(("out", labels[nodes[target]["label"]]))
            else:
                paths[target].append(("in", labels[nodes[source]["label"]]))
        self.assertEqual({tuple(sorted(edge)) for edge in paths.values()},
                         {(("out", 0),), (("in", 0), ("out", 1)), (("in", 1), ("out", 2)), (("in", 2),)})
        view = PetriNetView(model.diagram)
        try:
            self.assertEqual(sum(isinstance(item, QGraphicsPathItem) for item in view.scene().items()), len(model.net.arcs))
            for source, target in model.diagram["edges"]:
                self.assertEqual(model.diagram["arc_weights"][source, target], 1)
        finally:
            view.close()


if __name__ == "__main__":
    unittest.main()
