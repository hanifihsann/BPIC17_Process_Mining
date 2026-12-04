"""Studio theme tokens shared by Qt stylesheets and painted widgets."""

from dataclasses import asdict, dataclass
from pathlib import Path
from string import Template

from PySide6.QtGui import QColor, QPalette


@dataclass(frozen=True, slots=True)
class Theme:
    canvas: str
    surface: str
    inset: str
    alternate: str
    ink: str
    muted: str
    border: str
    accent: str
    on_accent: str
    accent_hover: str
    selection: str
    focus: str
    chart: str
    good: str
    warning: str
    bad: str
    caution: str

    def palette(self) -> QPalette:
        palette = QPalette()
        for role, value in {
            QPalette.ColorRole.Window: self.canvas, QPalette.ColorRole.WindowText: self.ink,
            QPalette.ColorRole.Base: self.surface, QPalette.ColorRole.AlternateBase: self.alternate,
            QPalette.ColorRole.Text: self.ink, QPalette.ColorRole.Button: self.surface,
            QPalette.ColorRole.ButtonText: self.ink, QPalette.ColorRole.PlaceholderText: self.muted,
            QPalette.ColorRole.Highlight: self.selection, QPalette.ColorRole.HighlightedText: self.ink,
            QPalette.ColorRole.ToolTipBase: self.surface, QPalette.ColorRole.ToolTipText: self.ink,
            QPalette.ColorRole.Link: self.accent,
        }.items():
            palette.setColor(role, QColor(value))
        return palette


LIGHT = Theme("#f3f5fa", "#ffffff", "#e9edf6", "#f8f9fc", "#151e35", "#47556f", "#cbd4e4",
              "#493cc5", "#ffffff", "#382ca5", "#e5e3ff", "#6453e5", "#6151d5",
              "#17654b", "#814e0b", "#a82a3f", "#fff1d7")
DARK = Theme("#111a2a", "#19253a", "#233148", "#1d2a40", "#f1f4ff", "#b3c0d8", "#40506a",
             "#a99cff", "#171332", "#c0b7ff", "#383369", "#b7abff", "#a599ff",
             "#84e6be", "#ffcf84", "#ffabb0", "#412e24")

RAIL = "#10182a"
RAIL_TEXT = "#c8d1e7"
RAIL_ACTIVE = "#29244d"
RAIL_HOVER = "#202d46"
RAIL_ACCENT = "#b9aaff"
RAIL_LINE = "#33415d"
BRAND_BG = "#171e3d"
BRAND_TEXT = "#f8f8ff"
BRAND_MUTED = "#c1cbed"
SPACING = (4, 8, 12, 16, 24, 32)
RADIUS = 8
DISPLAY_SIZE = 32
PAGE_SIZE = 26
_ICONS = Path(__file__).with_name("assets")

_QSS = Template("""
QMainWindow, QWidget#workspace, QWidget#modelQuality, QWidget#dashboardPage,
QWidget#importOverviewPage, QScrollArea#importScroll, QScrollArea#modelQualityScroll,
QScrollArea#dashboardScroll { background: $canvas; color: $ink; }
QWidget#studioTop, QFrame#surface, QFrame#analysisSection, QFrame#analysisLead,
QFrame#discoverySettings, QFrame#inspectorPanel {
    background: $surface; border: 1px solid $border; border-radius: $radius;
}
QWidget#studioTop { border: 0; border-bottom: 1px solid $border; border-radius: 0; }
QWidget#studioRail { background: $rail; }
QLabel#studioBrand { color: $ink; font-size: 16px; font-weight: 700; }
QLabel#datasetCaption, QLabel#datasetName { color: $ink; font-weight: 600; }
QLabel#datasetCounts { color: $muted; font-size: 12px; }
QLabel#datasetState { color: $muted; font-size: 11px; font-weight: 600; }
QLabel#datasetState[ready="true"] { color: $good; }
QLabel#pageTitle { color: $ink; font-size: $page_size; font-weight: 700; }
QLabel#sectionTitle, QLabel#analysisHeading { color: $ink; font-size: 16px; font-weight: 700; }
QLabel#helpText, QLabel#metricCaption, QLabel#discoveryField { color: $muted; }
QLabel#discoveryMetrics { color: $ink; font-weight: 600; }
QLabel#zoomReadout { color: $ink; }
QLabel#analysisValue { color: $ink; font-size: 22px; font-weight: 700; }
QLabel#discoveryError { color: $bad; }
QLabel#soundnessValue { color: $warning; font-size: 23px; font-weight: 700; }
QLabel#soundnessValue[status="Sound"] { color: $good; }
QLabel#soundnessValue[status="Not Sound"] { color: $bad; }
QLabel#presetNotice {
    background: $caution; color: $warning; border: 1px solid $border;
    border-radius: $radius; padding: 6px 10px;
}
QFrame#datasetBar { background: $inset; border-radius: 6px; }
QFrame#analysisLead { border-top: 2px solid $focus; }
QFrame#dropTarget { background: $surface; border: 1px dashed $focus; border-radius: $radius; }
QFrame#metricStrip { background: $inset; border-radius: 6px; }
QFrame#metricDivider { background: $border; border: 0; }
QFrame#studioHero { background: $brand_bg; border: 1px solid $brand_bg; border-radius: 10px; }
QLabel#heroTitle { color: $brand_text; font-size: $display_size; font-weight: 700; }
QLabel#heroText { color: $brand_muted; font-size: 13px; }
QLabel#heroValue { color: $brand_text; font-size: 26px; font-weight: 700; }
QLabel#eventLabel { color: $ink; background: $selection; padding: 4px 8px; border-radius: 4px; font-weight: 600; }
QScrollArea#importScroll, QScrollArea#modelQualityScroll, QScrollArea#dashboardScroll { border: none; }
QScrollArea#modelInspectorScroll { border: none; background: $canvas; }
QPushButton, QToolButton {
    background: $surface; color: $ink; border: 1px solid $border;
    border-radius: 5px; padding: 5px 9px;
}
QPushButton:hover, QToolButton:hover { background: $inset; }
QPushButton:focus, QToolButton:focus { border: 1px solid $focus; }
QPushButton:checked, QToolButton:checked { background: $selection; border-color: $focus; }
QPushButton:disabled, QToolButton:disabled { background: $inset; color: $muted; border-color: $border; }
QPushButton#primaryAction { background: $accent; color: $on_accent; border-color: $accent; font-weight: 600; }
QPushButton#primaryAction:hover { background: $accent_hover; }
QPushButton#primaryAction:focus { border-color: $focus; }
QPushButton#primaryAction:disabled { background: $inset; color: $muted; border-color: $border; }
QToolButton#studioTool { padding: 5px 7px; }
QLabel#railHeading { color: $rail_text; font-size: 12px; font-weight: 600; padding-left: 4px; }
QFrame#railDivider { border: 0; background: $rail_line; }
QToolButton#railToggle {
    background: transparent; color: $rail_text; border: 1px solid transparent; padding: 0;
}
QToolButton#railToggle:hover { background: $rail_hover; }
QToolButton#railToggle:focus { border-color: $rail_accent; }
QToolButton#railToggle:disabled { background: transparent; border-color: transparent; }
QLineEdit, QComboBox, QAbstractSpinBox, QPlainTextEdit, QTextEdit {
    background: $surface; color: $ink; border: 1px solid $border;
    border-radius: 5px; padding: 5px 8px; selection-background-color: $selection; selection-color: $ink;
}
QComboBox, QAbstractSpinBox { padding-right: 22px; }
QComboBox::drop-down, QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
    subcontrol-origin: padding; width: 20px; border: none; background: transparent;
}
QComboBox::drop-down { subcontrol-position: center right; }
QAbstractSpinBox::up-button { subcontrol-position: top right; }
QAbstractSpinBox::down-button { subcontrol-position: bottom right; }
QComboBox::down-arrow, QAbstractSpinBox::down-arrow { image: url("$down"); width: 12px; height: 12px; }
QAbstractSpinBox::up-arrow { image: url("$up"); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: $surface; color: $ink; selection-background-color: $selection; selection-color: $ink; }
QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus { border-color: $focus; }
QLineEdit:disabled { background: $inset; color: $muted; }
QTableView, QTreeWidget {
    color: $ink; background: $surface; alternate-background-color: $alternate;
    border: 1px solid $border; gridline-color: $inset;
    selection-background-color: $selection; selection-color: $ink;
}
QHeaderView::section {
    color: $muted; background: $inset; border: 0; border-bottom: 1px solid $border;
    padding: 4px 8px; font-weight: 600;
}
QTabWidget::pane { background: $canvas; border: 0; border-top: 1px solid $border; }
QTabBar::tab {
    background: transparent; color: $muted; padding: 6px 10px; margin-right: 2px;
    border-bottom: 2px solid transparent;
}
QTabBar#workspaceTabs::tab { padding: 7px 12px; font-weight: 600; }
QTabBar::tab:hover { background: $inset; color: $ink; }
QTabBar::tab:selected { background: $surface; color: $ink; border-bottom-color: $focus; }
QTabBar::tab:focus { border: 1px solid $focus; border-bottom-width: 2px; }
QSplitter::handle { background: $border; }
QGraphicsView#petriView { border: 1px solid $border; border-radius: 5px; }
QStatusBar { background: $surface; border-top: 1px solid $border; }
QLabel#feedback { color: $muted; }
QLabel#feedback[tone="busy"] { color: $accent; }
QLabel#feedback[tone="success"] { color: $good; }
QLabel#feedback[tone="error"] { color: $bad; }
QProgressBar { border: 1px solid $border; background: $inset; border-radius: 3px; }
QProgressBar::chunk { background: $chart; }
QToolTip { background: $surface; color: $ink; border: 1px solid $border; }
""")


def stylesheet(theme: Theme) -> str:
    return _QSS.substitute(asdict(theme), rail=RAIL, rail_text=RAIL_TEXT, rail_line=RAIL_LINE,
        rail_hover=RAIL_HOVER, rail_accent=RAIL_ACCENT,
        brand_bg=BRAND_BG, brand_text=BRAND_TEXT, brand_muted=BRAND_MUTED,
        up=(_ICONS / "chevron-up.svg").as_posix(), down=(_ICONS / "chevron-down.svg").as_posix(),
        radius=f"{RADIUS}px", display_size=f"{DISPLAY_SIZE}px", page_size=f"{PAGE_SIZE}px")


STYLESHEET = stylesheet(LIGHT)
