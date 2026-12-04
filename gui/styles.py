"""Visual styles for the shared Qt shell and controls."""

STYLESHEET = """
QMainWindow, QWidget#workspace { background: #edf2f3; color: #152d3a; }
QFrame#sidebar { background: #152d35; }
QLabel#brand { color: #ffffff; font-size: 23px; font-weight: 700; }
QLabel#brandSubtitle { color: #b7cbd5; font-size: 13px; }
QListWidget#navigation {
    background: transparent; border: none; color: #dce9ef; font-size: 14px;
    outline: none;
}
QListWidget#navigation::item { padding: 7px 10px; margin-bottom: 2px; border-radius: 5px; }
QListWidget#navigation::item:hover { background: #213e4c; }
QListWidget#navigation::item:selected {
    background: #dbeeed; color: #153d44;
}
QListWidget#navigation::item:focus { border: 1px solid #77b9ba; }
QLabel#pageTitle { color: #152d3a; font-size: 24px; font-weight: 700; }
QFrame#datasetBar, QFrame#surface, QScrollArea#importScroll {
    background: white; border: 1px solid #dfe7ec; border-radius: 6px;
}
QLabel#datasetCaption { color: #49616e; font-weight: 600; }
QLabel#datasetName { color: #152d3a; }
QLabel#sectionTitle { color: #152d3a; font-size: 17px; font-weight: 600; }
QLabel#helpText { color: #49616e; }
QScrollArea#importScroll { background: #edf2f3; border: none; }
QWidget#importOverviewPage { background: #edf2f3; }
QPushButton#primaryAction {
    background: #1c617e; color: white; border: 1px solid #1c617e;
    border-radius: 4px; padding: 6px 12px;
}
QPushButton#primaryAction:hover {
    background: #174f67;
}
QPushButton#primaryAction:focus {
    border: 1px solid #87cbe4;
}
QPushButton#primaryAction:disabled {
    background: #e1e9ed; color: #526771; border-color: #e1e9ed;
}
QStatusBar { background: white; border-top: 1px solid #dfe7ec; }
QLabel#feedback { color: #49616e; }
QLabel#feedback[tone="busy"] { color: #1c617e; }
QLabel#feedback[tone="success"] { color: #236043; }
QLabel#feedback[tone="error"] { color: #a3262c; }
QProgressBar { border: 1px solid #bdcfd8; border-radius: 4px; }
QProgressBar::chunk { background: #1c617e; }
QFrame#discoverySettings {
    background: #ffffff; border: 1px solid #dfe7ec; border-radius: 6px;
}
QWidget#processDiscovery QLabel#discoveryField { color: #49616e; font-weight: 600; }
QWidget#processDiscovery QLabel#discoveryMetrics { color: #193442; font-weight: 600; }
QWidget#processDiscovery QLabel#discoveryQuality { color: #1c617e; font-weight: 600; }
QWidget#processDiscovery QLabel#discoveryError { color: #a3262c; }
QWidget#discoverySummary { background: #ffffff; }
QWidget#processDiscovery QTabBar::tab {
    background: #f3f6f8; color: #49616e; padding: 6px 13px;
    border-bottom: 2px solid #dfe7ec;
}
QWidget#processDiscovery QTabBar::tab:selected {
    background: #ffffff; color: #152d3a; border-bottom-color: #1c617e;
}
QWidget#processDiscovery QTabBar::tab:focus { color: #1c617e; }
QPushButton#discoveryButton {
    background: #ffffff; color: #193442; border: 1px solid #bdcfd8;
    border-radius: 4px; padding: 4px 8px;
}
QPushButton#discoveryButton:hover { background: #edf5f8; }
QPushButton#discoveryButton:focus { border-color: #1c617e; }
QFrame#analysisSection, QFrame#analysisLead {
    background: #ffffff; border: 1px solid #d7e3e5; border-radius: 8px;
}
QFrame#analysisLead { background: #f8fbfa; border-top: 2px solid #66a9a4; }
QFrame#metricStrip { background: #eaf4f3; border-radius: 5px; }
QFrame#metricDivider { background: #d1e5e4; border: 0; }
QLabel#analysisHeading { color: #173941; font-size: 15px; font-weight: 700; }
QLabel#analysisValue { color: #153d44; font-size: 21px; font-weight: 700; }
QLabel#metricCaption { color: #3f6167; font-size: 12px; font-weight: 600; }
QLabel#eventLabel {
    color: #174b4d; background: #eaf4f3; padding: 5px 9px;
    border: 1px solid #cfe2e1; border-radius: 5px; font-weight: 600;
}
QWidget[analysisWorkspace="true"] QPushButton {
    color: #17434b; background: #ffffff; border: 1px solid #b9ccd2;
    border-radius: 4px; padding: 5px 9px;
}
QWidget[analysisWorkspace="true"] QPushButton:hover { background: #eaf4f3; }
QWidget[analysisWorkspace="true"] QPushButton:focus { border-color: #177675; }
QWidget[analysisWorkspace="true"] QPushButton:disabled { background: #eef3f4; color: #536c75; border-color: #dbe5e8; }
QWidget[analysisWorkspace="true"] QPushButton#primaryAction {
    background: #165e62; color: #ffffff; border-color: #165e62;
}
QWidget[analysisWorkspace="true"] QPushButton#primaryAction:hover { background: #104c50; }
QWidget[analysisWorkspace="true"] QPushButton#primaryAction:focus { border-color: #79c4bf; }
QWidget[analysisWorkspace="true"] QPushButton#primaryAction:disabled {
    background: #e2eeed; color: #536c75; border-color: #d3e1e1;
}
QWidget[analysisWorkspace="true"] QLineEdit {
    color: #152d3a; background: #ffffff; border: 1px solid #b9ccd2;
    border-radius: 4px; padding: 4px 7px;
}
QWidget[analysisWorkspace="true"] QLineEdit:focus { border-color: #177675; }
QWidget[analysisWorkspace="true"] QTableView {
    color: #152d3a; background: #ffffff; alternate-background-color: #f5f8f8;
    border: 1px solid #d8e4e6; gridline-color: #ebf0f1;
    selection-background-color: #d6ece9; selection-color: #13383d;
}
QWidget[analysisWorkspace="true"] QHeaderView::section {
    color: #244c55; background: #eaf2f3; border: none;
    border-bottom: 1px solid #d7e3e5; padding: 4px 7px; font-weight: 600;
}
QWidget[analysisWorkspace="true"] QTabWidget::pane {
    background: #edf2f3; border: 0; border-top: 1px solid #cadcdf;
}
QWidget[analysisWorkspace="true"] QTabBar::tab {
    background: #e3edef; color: #355860; padding: 6px 10px; margin-right: 3px;
    border-bottom: 2px solid transparent;
}
QWidget[analysisWorkspace="true"] QTabBar::tab:selected {
    background: #ffffff; border-bottom-color: #177675; color: #153d44;
}
QWidget[analysisWorkspace="true"] QTabBar::tab:focus { border-bottom-color: #177675; }
QWidget[analysisWorkspace="true"] QSplitter::handle { background: #d8e6e8; }
"""
