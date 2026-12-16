"""Verify general XES exploration and working-log changes through GUI entry points."""

import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("TQDM_DISABLE", "1")

from pm4py.objects.log.obj import Event, EventLog, Trace
from PySide6.QtWidgets import QApplication

from gui.app_state import ActiveDataset
from gui.main_window import MainWindow
from gui.pages.process_discovery_page import PAGE_KEY, model_scope
from main import setup_feature_pages
from modules.data_loader import load_xes
from modules.log_workspace import FilterRule, export_xes, filter_cases, profile_log, restore_xes_offsets, variant_frequencies
from modules.overview import calculate_overview
from tests.verify_bpic17 import wait_until


def example_log() -> EventLog:
    log = EventLog(attributes={"concept:name": "Dispatch"})
    base = datetime(2026, 1, 10, tzinfo=timezone.utc)
    examples = (
        ("north", "normal", ("Receive", "Check", "Ship"), (0, 2, 24)),
        ("south", "rush", ("Receive", "Ship"), (0, 0)),
        ("returns", "rush", ("Return", "Receive", "Receive", "Ship"), (48, 48, 50, 54)),
        ("west", "normal", ("Receive", "Check", "Ship"), (24, 26, 48)),
    )
    for case, priority, sequence, offsets in examples:
        events = [
            Event({
                "concept:name": name, "time:timestamp": base + timedelta(hours=hours),
                "org:resource": "warehouse" if name == "Ship" else "front desk",
            })
            for name, hours in zip(sequence, offsets, strict=True)
        ]
        log.append(Trace(events, attributes={"concept:name": case, "priority": priority}))
    return log


class LogWorkspaceTests(unittest.TestCase):
    def test_event_projection_numeric_range_and_top_variants(self):
        log = example_log()
        for trace, amount in zip(log, ("10000", "20000", "20000.01", "unknown"), strict=True):
            trace.attributes["AMOUNT_REQ"] = amount
            for event in trace:
                event["lifecycle:transition"] = "COMPLETE" if event["concept:name"] == "Ship" else "START"
        projected = filter_cases(log, (FilterRule("activity_prefix", ("S",)), FilterRule("lifecycle", ("complete",))))
        self.assertEqual([len(trace) for trace in projected], [1, 1, 1, 1])
        self.assertEqual(projected[0].attributes["AMOUNT_REQ"], "10000")
        self.assertEqual([len(trace) for trace in log], [3, 2, 4, 3])
        ranged = filter_cases(log, (FilterRule("trace_number", ("AMOUNT_REQ", "10000", "20000")),))
        self.assertEqual([trace.attributes["concept:name"] for trace in ranged], ["north", "south"])
        top = filter_cases(log, (FilterRule("top_variants", ("1",)),))
        self.assertEqual(list(variant_frequencies(top).values()), [2])

    def test_case_start_uses_written_offset_and_keeps_later_events(self):
        xes = """<log><trace><string key="concept:name" value="boundary"/>
          <event><string key="concept:name" value="A"/><date key="time:timestamp" value="2011-11-01T00:15:00+01:00"/></event>
          <event><string key="concept:name" value="B"/><date key="time:timestamp" value="2011-12-01T00:15:00+01:00"/></event>
          </trace></log>"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "boundary.xes")
            path.write_text(xes, encoding="utf-8")
            raw, _ = load_xes(path)
            local = restore_xes_offsets(raw, path)
            rules = (FilterRule("start_local_date", ("2011-11-01", "2011-11-30")),)
            self.assertEqual(len(filter_cases(raw, rules)), 0)
            selected = filter_cases(local, rules)
            self.assertEqual([event["concept:name"] for event in selected[0]], ["A", "B"])
            self.assertEqual(selected[0][1]["time:timestamp"].day, 1)
            self.assertEqual(raw[0][1]["time:timestamp"].day, 30)

    def test_case_rules_preserve_trace_contents_and_order(self):
        log = example_log()
        cases = {
            ("contains", ("Check",)): ["north", "west"],
            ("excludes", ("Check",)): ["south", "returns"],
            ("start", ("Return",)): ["returns"],
            ("end", ("Ship",)): ["north", "south", "returns", "west"],
            ("direct", ("Receive", "Ship")): ["south", "returns"],
            ("eventual", ("Receive", "Ship")): ["north", "south", "returns", "west"],
            ("eventual", ("Receive", "Receive")): ["returns"],
            ("duration", ("0.9", "1.01")): ["north", "west"],
            ("time", ("2026-01-12", "2026-01-12")): ["returns", "west"],
            ("event_attribute", ("org:resource", "warehouse")): ["north", "south", "returns", "west"],
            ("trace_attribute", ("priority", "rush")): ["south", "returns"],
            ("variant", ("Receive", "Check", "Ship")): ["north", "west"],
        }
        for (kind, values), expected in cases.items():
            with self.subTest(kind=kind, values=values):
                result = filter_cases(log, (FilterRule(kind, values),))
                self.assertEqual([trace.attributes["concept:name"] for trace in result], expected)
                for trace in result:
                    self.assertTrue(any(trace is original for original in log))
                self.assertEqual(result.attributes, log.attributes)
        stack = (FilterRule("trace_attribute", ("priority", "rush")), FilterRule("start", ("Return",)))
        selected = filter_cases(log, stack)
        self.assertEqual([event["concept:name"] for event in selected[0]], ["Return", "Receive", "Receive", "Ship"])
        self.assertEqual([len(trace) for trace in log], [3, 2, 4, 3])

    def test_profile_and_filtered_xes_round_trip(self):
        log = example_log()
        result = profile_log(log)
        self.assertEqual((len(result.variants), result.activities["Receive"]), (3, 5))
        self.assertEqual((result.starts["Receive"], result.ends["Ship"]), (3, 4))
        self.assertEqual(result.variants[0].sequence, ("Receive", "Check", "Ship"))
        self.assertEqual(result.variants[0].cases, 2)
        counts = {(edge.source, edge.target): (edge.frequency, edge.mean_wait_seconds) for edge in result.relations}
        self.assertEqual(counts["Receive", "Receive"], (1, 7200))
        self.assertEqual(counts["Receive", "Ship"], (2, 7200))
        selected = filter_cases(log, (FilterRule("trace_attribute", ("priority", "rush")),))
        with tempfile.TemporaryDirectory() as directory:
            xes_path = export_xes(selected, Path(directory, "working-log.xes"))
            reread, meta = load_xes(xes_path)
            self.assertTrue(meta["validation"]["valid"])
            self.assertEqual((meta["case_count"], meta["event_count"]), (2, 6))
            self.assertEqual([trace.attributes["priority"] for trace in reread], ["rush", "rush"])
            self.assertEqual(profile_log(reread), profile_log(selected))


class LogWorkspaceGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_map_filter_and_restore_update_shared_dataset(self):
        window = MainWindow()
        setup_feature_pages(window)
        log = example_log()
        source = ActiveDataset(log, {"file_name": "Dispatch.xes", "case_count": 4, "event_count": 12},
                               calculate_overview(log))
        window.show()
        try:
            window.state.activate(source)
            window.navigate("log_explorer")
            wait_until(lambda: window.state.has_result("log_explorer"), "Eksplorasi log", timeout_ms=8000)
            explorer = window._page_widgets["log_explorer"]
            filters = window._page_widgets["log_filters"]
            self.assertEqual(explorer.variant_table.model().rowCount(), 3)
            explorer._select_from_map(("relation", "Receive", "Ship"))
            explorer.selection_button.click()
            self.assertEqual(window._active_page, "log_filters")
            self.assertEqual(filters.rules.count(), 1)
            filters.apply_button.click()
            wait_until(lambda: not window.busy, "Filter")
            self.assertIs(window.state.source_dataset, source)
            self.assertIsNot(window.state.dataset, source)
            self.assertEqual(window.state.dataset.metadata["case_count"], 2)
            self.assertEqual(window.import_page.total_cases_label.text(), "2")
            self.assertFalse(window.state.has_result("log_explorer"))
            self.assertEqual(filters.review_tabs.currentIndex(), 1)
            rows = filters.case_table.model()
            self.assertEqual([rows.index(row, 0).data() for row in range(rows.rowCount())], ["south", "returns"])
            active = window.state.dataset
            filters.review_tabs.setCurrentIndex(2)
            filters.analysis_kind.setCurrentIndex(filters.analysis_kind.findData("contains"))
            filters.analysis_activity.setCurrentText("Ship")
            filters.analysis_button.click()
            wait_until(lambda: not window.busy, "Analisis log Dispatch")
            self.assertIn("2 dari 2", filters.analysis_summary.text())
            self.assertIs(window.state.dataset, active)
            filters.review_tabs.setCurrentIndex(1)
            filters.case_search.setText("north")
            self.assertEqual(rows.rowCount(), 0)
            self.assertFalse(filters.open_case_button.isEnabled())
            filters.case_search.setText("RETURNS")
            self.assertEqual(rows.rowCount(), 1)
            self.assertEqual(rows.index(0, 1).data(), "4")
            filters.open_case_button.click()
            case_explorer = window._page_widgets["case_explorer"]
            wait_until(lambda: case_explorer.current_case_id == "returns", "Buka case hasil filter")
            self.assertEqual(window._active_page, "case_explorer")
            self.assertEqual(case_explorer.event_table.rowCount(), 4)

            window.navigate(PAGE_KEY)
            discovery = window._page_widgets[PAGE_KEY]
            discovery.run_button.click()
            wait_until(lambda: not window.busy, "Discovery")
            model, _ = window.state.result(PAGE_KEY)
            self.assertEqual(model.prepared.metadata["event_count"], 6)
            self.assertTrue(model.prepared.metadata["working_filters"])
            self.assertIn("Log terfilter", model_scope(model))

            window.navigate("log_filters")
            filters.stage_rule(FilterRule("start", ("Tidak muncul",)))
            active = window.state.dataset
            filters.apply_button.click()
            wait_until(lambda: not window.busy, "Filter kosong")
            self.assertIs(window.state.dataset, active)
            self.assertIn("Tidak ada case", filters.message.text())
            self.assertEqual(rows.index(0, 0).data(), "returns")

            filters.restore_button.click()
            self.assertIs(window.state.dataset, source)
            self.assertFalse(window.state.has_result(PAGE_KEY))
            self.assertEqual(window.import_page.total_cases_label.text(), "4")
            self.assertEqual(rows.rowCount(), 0)
            self.assertFalse(filters.review_tabs.isTabEnabled(1))
        finally:
            explorer_cases = window._page_widgets["case_explorer"]
            wait_until(lambda: not window.busy and not explorer_cases.is_indexing(), "Pembersihan")
            window.close()


if __name__ == "__main__":
    unittest.main()
