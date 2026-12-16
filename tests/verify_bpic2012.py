"""Run the BPIC2012 practical through the desktop app with the real XES."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication, QFileDialog

from gui.main_window import MainWindow
from gui.pages.model_comparison_page import PAGE_KEY as COMPARISON
from main import setup_feature_pages
from modules.process_discovery import MINERS
from tests.verify_bpic17 import wait_until


EXPECTED = {
    "A.1": (13087, 60849, 10, 17, 2807),
    "A.2": (13087, 164506, 23, 4336, 1),
    "A.3": (4370, 97740, 24, 1908, 925),
    "A.4": (2246, 99925, 21, 2067, 3),
    "A.5": (7635, 26454, 6, 4, 1916),
    "A.6": (2940, 54772, 24, 1037, 666),
    "A.7": (5941, 26897, 6, 5, 5941),
}
RULES = {
    "A.1": (("activity_prefix", ("A_",)),),
    "A.2": (("lifecycle", ("COMPLETE",)),),
    "A.3": (("trace_number", ("AMOUNT_REQ", "10000", "20000")),),
    "A.4": (("contains", ("A_APPROVED",)),),
    "A.5": (("start", ("A_SUBMITTED",)), ("end", ("A_DECLINED",))),
    "A.6": (("start_local_date", ((2011, 11, 1), (2011, 11, 30))),),
    "A.7": (("top_variants", (5,)),),
}
QUERIES = {
    "A.1": ("contains", "A_CANCELLED"), "A.2": ("missing", None),
    "A.3": ("contains", "A_APPROVED"), "A.4": ("excludes", "O_ACCEPTED"),
    "A.5": ("contains", "A_PREACCEPTED"), "A.6": ("after", (2011, 11, 30)),
    "A.7": ("contains", "A_DECLINED"),
}
FOCUS = {"A_APPROVED", "A_REGISTERED", "A_ACTIVATED"}
SUBLOG_NAME = "BPIC2012_A.xes"


def verify(path: Path, directory: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    setup_feature_pages(window)
    window.show()
    filters = window._page_widgets["log_filters"]
    comparison = window._page_widgets[COMPARISON]
    sublog = directory / SUBLOG_NAME

    def load(source: Path) -> None:
        window.navigate("import")
        window.import_page.load_file(str(source))
        wait_until(lambda: not window.busy, "Impor XES", timeout_ms=180_000)
        assert Path(window.state.dataset.metadata["file_path"]) == source.resolve()

    def apply(code: str) -> None:
        window.navigate("log_filters")
        if filters.restore_button.isEnabled():
            filters.restore_button.click()
        for kind, values in RULES[code]:
            filters.kind.setCurrentIndex(filters.kind.findData(kind))
            if kind in {"activity_prefix", "lifecycle"}:
                filters.event_value.setText(values[0])
            elif kind == "trace_number":
                filters.numeric_attribute.setCurrentText(values[0])
                filters.numeric_low.setText(values[1])
                filters.numeric_high.setText(values[2])
            elif kind == "start_local_date":
                filters.start_date.setDate(QDate(*values[0]))
                filters.end_date.setDate(QDate(*values[1]))
            elif kind == "top_variants":
                filters.variant_limit.setValue(values[0])
            else:
                filters.activity.setCurrentText(values[0])
            filters.add_button.click()
        assert filters.rules.count() == len(RULES[code])
        assert filters.apply_button.isEnabled()
        filters.apply_button.click()
        wait_until(lambda: not window.busy, code, timeout_ms=180_000)
        dataset = window.state.dataset
        meta = dataset.metadata
        query, value = QUERIES[code]
        filters.review_tabs.setCurrentIndex(2)
        filters.analysis_kind.setCurrentIndex(filters.analysis_kind.findData(query))
        if query == "after":
            filters.analysis_date.setDate(QDate(*value))
        elif value is not None:
            filters.analysis_activity.setCurrentText(value)
        filters.analysis_button.click()
        wait_until(lambda: not window.busy, f"Analisis {code}", timeout_ms=180_000)
        assert window.state.dataset is dataset
        table = filters.analysis_table.model()
        got = (meta["case_count"], meta["event_count"], len(dataset.overview["activity_frequency"]),
               meta["variant_count"], table.rowCount())
        assert got == EXPECTED[code], (code, got)
        assert filters.case_table.model().rowCount() == got[0]
        if code == "A.2":
            assert table.index(0, 0).data() == "W_Wijzigen contractgegevens"
        if code == "A.3":
            assert not filters.case_table.isColumnHidden(3)
            assert filters.case_table.model().index(0, 3).data().startswith("AMOUNT_REQ = ")
            assert "21.17%" in filters.analysis_summary.text()
        if code == "A.4":
            assert [table.index(row, 0).data() for row in range(table.rowCount())] == ["177083", "180310", "198310"]
        if code == "A.6":
            assert table.index(0, 1).data().startswith("2011-12-")
        if code == "A.7":
            assert "100.00%" in filters.analysis_summary.text()
        print(code, *got, filters.analysis_summary.text(), flush=True)

    try:
        load(path)
        assert window.state.dataset.metadata["event_count"] == 262200
        original = window.state.source_dataset
        apply("A.1")
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(sublog), "XES")) as dialog:
            filters.export_button.click()
            assert dialog.call_args.args[2].endswith("-aktif.xes")
        wait_until(lambda: not window.busy, "Ekspor A.1")
        assert sublog.is_file()
        before = sublog.stat()
        for code in ("A.2", "A.3", "A.4", "A.6", "A.7"):
            apply(code)
            assert window.state.source_dataset is original
        assert sublog.stat().st_mtime_ns == before.st_mtime_ns
        assert not window.busy

        load(sublog)
        apply("A.5")
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(sublog), "XES")):
            filters.export_button.click()
        assert sublog.stat().st_mtime_ns == before.st_mtime_ns
        assert "file sumber" in filters.message.text()
        load(sublog)
        window.navigate(COMPARISON)
        comparison.discover_button.click()
        wait_until(lambda: not window.busy, "B discovery")
        assert tuple(comparison._models) == MINERS
        for name, (model, panel_geometry) in comparison._models.items():
            assert model.prepared.metadata["event_count"] == EXPECTED["A.1"][1]
            numbers = {key: model.diagram[key] for key in ("places", "visible_transitions", "silent_transitions", "arcs")}
            assert panel_geometry and model.initial and model.final
            print("B", name, numbers, flush=True)
        comparison.tabs.setCurrentIndex(1)
        assert not comparison.relate_button.isEnabled()
        for row in range(comparison.activity_picker.count()):
            item = comparison.activity_picker.item(row)
            if item.text() in FOCUS:
                item.setSelected(True)
        assert len(comparison.activity_picker.selectedItems()) == len(FOCUS)
        comparison.relate_button.click()
        wait_until(lambda: not window.busy, "B relasi")
        relations = comparison.relations.model()
        assert relations.rowCount() == 4
        for column in range(1, 4):
            for row in range(3):
                assert relations.index(row, column).data() == "Paralel · keduanya dapat aktif bersama"
            assert relations.index(3, column).data() == "Dapat aktif bersama"
            panel = comparison.petronets.widget(column - 1)
            assert set(panel.view._active_labels) == FOCUS
        comparison.evaluate_button.click()
        wait_until(lambda: not window.busy, "C evaluasi", timeout_ms=600_000)
        assert comparison.quality.model().rowCount() == 5
        assert comparison.quality.model().index(0, 3).data() == "Sound"
        assert comparison.quality.model().index(1, 3).data() == "1.000000"
        assert "Alpha Miner" in comparison.diagnostics.toPlainText()
        assert tuple(comparison._evaluations) == MINERS
        for name, evaluation in comparison._evaluations.items():
            assert evaluation.model is comparison._models[name][0]
            assert all(metric["status"] == "OK" for key, metric in evaluation.metrics.items() if key != "soundness")
            print("C", name, {key: value["value"] for key, value in evaluation.metrics.items()}, flush=True)
    finally:
        explorer = window._page_widgets["case_explorer"]
        wait_until(lambda: not window.busy and not explorer.is_indexing(), "Pembersihan", timeout_ms=600_000)
        window.close()
        app.processEvents()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xes", type=Path)
    parser.add_argument("--output", type=Path, help="Save BPIC2012_A.xes in this directory")
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        if (args.output / SUBLOG_NAME).exists():
            parser.error(f"{SUBLOG_NAME} already exists in the output directory")
        verify(args.xes.resolve(), args.output.resolve())
    else:
        with TemporaryDirectory(prefix="studio-bpic2012-") as directory:
            verify(args.xes.resolve(), Path(directory))


if __name__ == "__main__":
    main()
