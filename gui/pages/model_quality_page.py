"""Soundness and four PM4Py quality metrics for the displayed discovery run."""

from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QBoxLayout, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QPlainTextEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from gui.pages.process_discovery_page import PAGE_KEY, QUALITY_KEY, model_context, secondary_button
from gui.styles import LIGHT, Theme
from gui.widgets.workbench import plain_label, section
from modules.export_csv import export_model_evaluation
from modules.process_discovery import (
    METRICS, RETRYABLE_SOUNDNESS, SOUNDNESS_LABELS, SOUNDNESS_TIMEOUT_SECONDS,
    ModelEvaluation, evaluate_model, retry_soundness,
)


class ScoreTrack(QWidget):
    """A neutral 0–1 scale, charted from the metric value when available."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(5)
        self._theme = LIGHT
        self._value = None

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def set_value(self, value: float | None) -> None:
        self._value = value
        self.setVisible(value is not None and 0 <= value <= 1)
        self.update()

    def paintEvent(self, event) -> None:
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), QColor(self._theme.inset))
            if self._value is not None:
                painter.fillRect(0, 0, round(self.width() * self._value), self.height(), QColor(self._theme.chart))


class ModelQualityPage(QScrollArea):
    progress_changed = Signal(str)

    def __init__(self, host) -> None:
        super().__init__()
        self.setObjectName("modelQualityScroll")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.host = host
        self._evaluation = None
        self._running = False
        self._retry_stop = None
        page = QWidget()
        page.setObjectName("modelQuality")
        self.setWidget(page)
        root = QVBoxLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        header, heading = section()
        self.model_title = plain_label("", "sectionTitle")
        self.context_label = plain_label("", "helpText")
        self.status_label = plain_label("", "discoveryMetrics")
        heading.addWidget(self.model_title)
        heading.addWidget(self.context_label)
        actions = QHBoxLayout()
        self.back_button = secondary_button("Buka Process Discovery", lambda: host.navigate(PAGE_KEY))
        actions.addWidget(self.back_button)
        actions.addStretch()
        self.export_button = secondary_button("Ekspor CSV", self._export)
        self.run_button = QPushButton("Jalankan evaluasi")
        self.run_button.setObjectName("primaryAction")
        self.run_button.clicked.connect(self._run)
        actions.addWidget(self.export_button)
        actions.addWidget(self.run_button)
        heading.addLayout(actions)
        heading.addWidget(self.status_label)
        root.addWidget(header)

        self._results_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._results_layout.setSpacing(10)
        self.soundness, correctness = section("Soundness")
        self.soundness_label = plain_label("", "soundnessValue")
        correctness.addWidget(self.soundness_label)
        correctness.addWidget(plain_label(
            "Memeriksa apakah model bisa mencapai marking akhir dari keadaan yang dapat dijangkau, "
            "serta memeriksa deadlock dan transisi yang tidak dapat dijalankan.", "helpText",
        ))
        self.soundness_error = plain_label("", "discoveryError")
        correctness.addWidget(self.soundness_error)
        self.retry_button = secondary_button("Ulangi soundness tanpa batas waktu", self._retry_soundness)
        self.stop_button = secondary_button("Hentikan pemeriksaan", self._stop_retry)
        correctness.addWidget(self.retry_button, alignment=Qt.AlignmentFlag.AlignLeft)
        correctness.addWidget(self.stop_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.diagnostics = QPlainTextEdit()
        self.diagnostics.setReadOnly(True)
        self.diagnostics.setAccessibleName("Diagnostik soundness PM4Py")
        self.diagnostics.setMaximumHeight(120)
        self.diagnostics.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.diagnostic_button = secondary_button("Lihat diagnostik PM4Py", self._toggle_diagnostics)
        self.diagnostic_button.setCheckable(True)
        correctness.addWidget(self.diagnostic_button, alignment=Qt.AlignmentFlag.AlignLeft)
        correctness.addWidget(self.diagnostics)
        correctness.addStretch(1)
        self._results_layout.addWidget(self.soundness, 2)

        self.cards_widget = QWidget()
        cards = QGridLayout(self.cards_widget)
        cards.setContentsMargins(0, 0, 0, 0)
        cards.setSpacing(9)
        self.metric_labels = {}
        for index, (key, (name, description)) in enumerate(METRICS.items()):
            card, layout = section()
            line = QHBoxLayout()
            line.addWidget(plain_label(name, "analysisHeading"), 1)
            value = plain_label("", "analysisValue")
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            line.addWidget(value)
            detail = plain_label("", "metricCaption")
            track = ScoreTrack()
            track.set_theme(host.theme)
            host.theme_changed.connect(track.set_theme)
            layout.addLayout(line)
            layout.addWidget(track)
            layout.addWidget(plain_label(description, "helpText"))
            layout.addWidget(detail)
            layout.addStretch()
            self.metric_labels[key] = (value, detail, track)
            cards.addWidget(card, index // 2, index % 2)
        cards.setColumnStretch(0, 1)
        cards.setColumnStretch(1, 1)
        self._results_layout.addWidget(self.cards_widget, 4)
        root.addLayout(self._results_layout)
        root.addStretch()

        host.state.result_changed.connect(self._result_changed)
        host.state.dataset_changed.connect(self._dataset_changed)
        host.task_started.connect(self._task_started)
        host.task_failed.connect(self._task_failed)
        host.shutdown_requested.connect(self._stop_retry)
        host.operations_available.connect(self._sync)
        self.progress_changed.connect(self._show_progress, Qt.ConnectionType.QueuedConnection)
        self._render()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_results_layout"):
            direction = QBoxLayout.Direction.LeftToRight if self.width() >= 880 else QBoxLayout.Direction.TopToBottom
            self._results_layout.setDirection(direction)

    def _model(self):
        discovery = self.host.state.result(PAGE_KEY)
        return discovery[0] if discovery else None

    def _sync(self, ready: bool) -> None:
        self.run_button.setEnabled(ready and self._model() is not None)
        self.export_button.setEnabled(ready and self._evaluation is not None)
        retrying = self._retry_stop is not None
        soundness = self._evaluation.metrics["soundness"] if self._evaluation else None
        self.retry_button.setVisible(not retrying and soundness is not None and soundness["outcome"] in RETRYABLE_SOUNDNESS)
        self.retry_button.setEnabled(ready)
        self.stop_button.setVisible(retrying)
        self.stop_button.setEnabled(retrying and not self._retry_stop.is_set())

    def _dataset_changed(self, _dataset) -> None:
        self._stop_retry()
        self._retry_stop = None
        self._render()

    @Slot(str)
    def _result_changed(self, key: str) -> None:
        if key in (PAGE_KEY, QUALITY_KEY):
            self._render()

    def _render(self) -> None:
        self._running = False
        model = self._model()
        outcome = self.host.state.result(QUALITY_KEY)
        self._evaluation = outcome if outcome and outcome.model is model else None
        self.model_title.setText(model.name if model else "Belum ada model aktif")
        self.context_label.setText(model_context(model) if model else "")
        self.context_label.setVisible(model is not None)
        self.status_label.setText(
            "Soundness dan metrik belum dievaluasi untuk model ini."
            if model else "Jalankan discovery pada dataset aktif sebelum mengevaluasi kualitas."
        )
        self.run_button.setVisible(model is not None)
        self.export_button.setVisible(self._evaluation is not None)
        self.soundness.setVisible(self._evaluation is not None)
        self.cards_widget.setVisible(self._evaluation is not None)
        if self._evaluation:
            self._render_metrics(self._evaluation)
        self._sync(not self.host.busy)

    def _render_metrics(self, result: ModelEvaluation) -> None:
        soundness = result.metrics["soundness"]
        status = soundness["status"]
        self.soundness_label.setText(SOUNDNESS_LABELS[soundness["outcome"]])
        self.soundness_label.setProperty("status", status)
        self.soundness_label.style().unpolish(self.soundness_label)
        self.soundness_label.style().polish(self.soundness_label)
        self.soundness_error.setText(soundness.get("error") or "")
        self.soundness_error.setVisible(bool(soundness.get("error")))
        self.diagnostics.setPlainText(soundness.get("diagnostics") or "")
        self.diagnostics.hide()
        self.diagnostic_button.setChecked(False)
        self.diagnostic_button.setText("Lihat diagnostik PM4Py")
        self.diagnostic_button.setVisible(bool(soundness.get("diagnostics")))
        for key, (value, detail, track) in self.metric_labels.items():
            metric = result.metrics[key]
            value.setText(f"{metric['value']:.6f}" if metric["status"] == "OK" else "N/A")
            detail.setText("Dihitung oleh PM4Py" if metric["status"] == "OK" else metric["error"])
            track.set_value(metric["value"] if metric["status"] == "OK" else None)
        self.status_label.setText(f"{result.completion_label} · {result.duration_seconds:.2f} detik.")
        precision = self.metric_labels["precision"][1]
        if result.metrics["precision"]["status"] == "OK":
            precision.setText("Diestimasi dari prefiks yang dapat direplay. Tafsirkan bersama fitness dan soundness.")

    @Slot(bool)
    def _toggle_diagnostics(self, checked: bool) -> None:
        self.diagnostics.setVisible(checked)
        self.diagnostic_button.setText("Tutup diagnostik PM4Py" if checked else "Lihat diagnostik PM4Py")

    @Slot()
    def _run(self) -> None:
        model = self._model()
        if model is not None:
            self.host.run_task(
                QUALITY_KEY, f"Evaluasi {model.name}",
                lambda _: evaluate_model(model, self.progress_changed.emit), remember=False,
            )

    def _retry_soundness(self) -> None:
        result = self._evaluation
        if not result or self.host.busy or result.metrics["soundness"]["outcome"] not in RETRYABLE_SOUNDNESS:
            return
        dataset = self.host.state.dataset
        stop = Event()

        def publish(updated):
            self._retry_stop = None
            self.host.state.save_result(dataset, QUALITY_KEY, updated)

        if self.host.run_task(
            QUALITY_KEY, f"Pemeriksaan ulang soundness {result.model.name}",
            lambda _: retry_soundness(result, stop.is_set), remember=False, on_result=publish,
        ):
            self._retry_stop = stop
            self.status_label.setText("Memeriksa soundness tanpa batas waktu. Empat skor tetap tersedia.")
            self._sync(False)

    def _stop_retry(self) -> None:
        if self._retry_stop is not None:
            self._retry_stop.set()
            self.stop_button.setEnabled(False)
            self.status_label.setText("Menghentikan pemeriksaan soundness…")

    @Slot()
    def open_evaluation(self) -> None:
        self.host.navigate(QUALITY_KEY)
        if self._evaluation is None and not self.host.busy:
            self._run()

    @Slot(str)
    def _task_started(self, key: str) -> None:
        if key == QUALITY_KEY:
            self._running = True
            self.status_label.setText("Menyiapkan pemeriksaan model…")

    @Slot(str)
    def _show_progress(self, message: str) -> None:
        if self._running and self.host.busy:
            if "soundness" in message:
                message = f"Memeriksa soundness · batas pemeriksaan {SOUNDNESS_TIMEOUT_SECONDS} detik."
            self.status_label.setText(message)
            self.host.feedback.display(message, "busy")

    @Slot(str, str)
    def _task_failed(self, key: str, message: str) -> None:
        if key == QUALITY_KEY:
            self._running = False
            self._retry_stop = None
            self.status_label.setText(f"Evaluasi gagal. {message}")

    @Slot()
    def _export(self) -> None:
        result = self._evaluation
        if self.host.busy or result is None:
            return
        default_name = f"kualitas_{result.model.name.lower().replace(' ', '_')}.csv"
        filename, _ = QFileDialog.getSaveFileName(self, "Simpan hasil evaluasi", default_name, "CSV (*.csv)")
        if filename:
            path = Path(filename)
            if path.suffix.lower() != ".csv":
                path = path.with_suffix(".csv")
            self.host.run_export(QUALITY_KEY, f"Simpan {path.name}", lambda: export_model_evaluation(result, path))
