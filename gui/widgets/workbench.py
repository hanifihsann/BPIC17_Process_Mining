"""Shared layout for the Stage 1 evidence and analysis pages."""

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout


def plain_label(text: str = "", role: str = "") -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if role:
        label.setObjectName(role)
    return label


def section(title: str = "") -> tuple[QFrame, QVBoxLayout]:
    panel = QFrame()
    panel.setObjectName("analysisSection")
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(14, 11, 14, 12)
    layout.setSpacing(7)
    if title:
        layout.addWidget(plain_label(title, "analysisHeading"))
    return panel, layout


def analysis_intro(title: str, description: str = "") -> tuple[QFrame, QVBoxLayout]:
    panel, layout = section(title)
    panel.setObjectName("analysisLead")
    if description:
        layout.addWidget(plain_label(description, "helpText"))
    return panel, layout


def metric_strip(metrics: Sequence[tuple[str, QLabel]]) -> QFrame:
    strip = QFrame()
    strip.setObjectName("metricStrip")
    layout = QHBoxLayout(strip)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    for index, (caption, value) in enumerate(metrics):
        if index:
            divider = QFrame()
            divider.setObjectName("metricDivider")
            divider.setFixedWidth(1)
            layout.addWidget(divider)
        block = QVBoxLayout()
        block.setContentsMargins(12, 7, 12, 8)
        block.setSpacing(2)
        value.setObjectName("analysisValue")
        value.setTextFormat(Qt.TextFormat.PlainText)
        value.setAccessibleName(caption)
        block.addWidget(plain_label(caption, "metricCaption"))
        block.addWidget(value)
        layout.addLayout(block, 1)
    return strip
