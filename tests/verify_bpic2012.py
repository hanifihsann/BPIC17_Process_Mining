"""Run the BPIC2012 practical through the desktop app with the real XES."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QFileDialog

from gui.main_window import MainWindow
from gui.pages.model_comparison_page import PAGE_KEY as COMPARISON
from main import setup_feature_pages
from modules.bpic2012 import SUBLOG_NAME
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
        index = filters.exercise.findData(code)
        assert index >= 0, code
        filters.exercise.setCurrentIndex(index)
        filters.apply_button.click()
        wait_until(lambda: not window.busy, code, timeout_ms=180_000)
        dataset = window.state.dataset
        meta = dataset.metadata
        evidence = meta["exercise_evidence"]
        assert meta["exercise_code"] == code
        got = (meta["case_count"], meta["event_count"], len(dataset.overview["activity_frequency"]),
               meta["variant_count"], len(evidence.values))
        assert got == EXPECTED[code], (code, got)
        assert filters.case_table.model().rowCount() == got[0]
        assert filters.answer_table.model().rowCount() == got[-1]
        if code == "A.2":
            assert evidence.values == ("W_Wijzigen contractgegevens",)
        if code == "A.3":
            assert not filters.case_table.isColumnHidden(3)
            assert filters.case_table.model().index(0, 3).data().startswith("AMOUNT_REQ = ")
        if code == "A.4":
            assert evidence.values == ("177083", "180310", "198310")
        print(code, *got, evidence.summary, flush=True)

    try:
        load(path)
        assert window.state.dataset.metadata["event_count"] == 262200
        original = window.state.source_dataset
        apply("A.1")
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(sublog), "XES")) as dialog:
            filters.export_button.click()
            assert dialog.call_args.args[2] == SUBLOG_NAME
        wait_until(lambda: not window.busy, "Ekspor A.1")
        assert sublog.is_file()
        before = sublog.stat()
        for code in ("A.2", "A.3", "A.4", "A.6", "A.7"):
            apply(code)
            assert window.state.source_dataset is original
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(sublog), "XES")):
            filters.export_button.click()
        assert sublog.stat().st_mtime_ns == before.st_mtime_ns
        assert not window.busy

        load(sublog)
        apply("A.5")
        load(sublog)
        window.navigate(COMPARISON)
        comparison.discover_button.click()
        wait_until(lambda: not window.busy, "B discovery")
        assert tuple(comparison._models) == MINERS
        for name, (model, panel_geometry, analysis) in comparison._models.items():
            assert model.prepared.metadata["event_count"] == EXPECTED["A.1"][1]
            numbers = {key: model.diagram[key] for key in ("places", "visible_transitions", "silent_transitions", "arcs")}
            assert panel_geometry and analysis is not None
            assert analysis.jointly_enabled and not analysis.truncated
            print("B", name, numbers, [(item.first, item.second, item.relation) for item in analysis.pairs],
                  analysis.jointly_enabled, analysis.truncated, flush=True)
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
