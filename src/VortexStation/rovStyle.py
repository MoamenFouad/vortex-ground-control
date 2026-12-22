"""Look of the ROV window. Colours come from the ROV: deep water, white foam, yellow float."""
WATER, DEEP, EDGE = "#0a2a30", "#061b20", "#1d454c"
FOAM, HAZE = "#eef5f1", "#9dbab8"
FLOAT, CORAL, KELP = "#ffc629", "#ff6b5e", "#63d9a3"      # active, danger, good

ROV_STYLE = f"""
QWidget {{ background: {WATER}; color: {FOAM}; font-size: 13px; }}
QToolTip {{ background: {FOAM}; color: {DEEP}; border: none; padding: 4px; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {HAZE}; padding: 9px 16px 7px 16px; font-size: 14px; border-bottom: 3px solid transparent; }}
QTabBar::tab:hover {{ color: {FOAM}; }}
QTabBar::tab:selected {{ color: {FOAM}; border-bottom: 3px solid {FLOAT}; }}
QTabBar::tab:focus {{ color: {FLOAT}; }}

QPushButton {{ background: #123a41; border: 1px solid {EDGE}; border-radius: 3px; padding: 5px 8px; min-height: 17px; }}
QPushButton:hover {{ background: #18484f; }}
QPushButton:pressed {{ background: {DEEP}; }}
QPushButton:focus {{ border: 1px solid {FOAM}; }}
QPushButton:checked, QPushButton#saveButton {{ background: {FLOAT}; border-color: {FLOAT}; color: {DEEP}; font-weight: bold; }}
QPushButton:disabled {{ background: transparent; border-color: #163b42; color: #5d8083; }}
QPushButton#disarmButton {{ background: {CORAL}; border-color: {CORAL}; color: {DEEP}; font-weight: bold; min-height: 32px; }}
QPushButton#disarmButton:pressed {{ background: {FOAM}; }}
QPushButton#disarmButton:disabled {{ background: transparent; border-color: #163b42; color: #5d8083; }}
QPushButton#armButton {{ min-height: 32px; }}
QPushButton#gainDownButton, QPushButton#gainUpButton {{ min-width: 16px; font-weight: bold; }}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{ background: {DEEP}; border: 1px solid {EDGE}; border-radius: 3px; padding: 3px; selection-background-color: {FLOAT}; selection-color: {DEEP}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {FLOAT}; }}
QPlainTextEdit#log {{ border: none; color: {HAZE}; font-size: 12px; }}
QComboBox QAbstractItemView {{ background: {DEEP}; selection-background-color: {FLOAT}; selection-color: {DEEP}; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {HAZE}; border-radius: 2px; background: {DEEP}; }}
QCheckBox::indicator:checked {{ background: {FLOAT}; border-color: {FLOAT}; }}
QSlider::groove:horizontal {{ height: 4px; background: {DEEP}; }}
QSlider::handle:horizontal {{ width: 14px; margin: -6px 0; border-radius: 7px; background: {FLOAT}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {EDGE}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QGroupBox {{ border: none; border-top: 1px solid {EDGE}; margin-top: 20px; padding-top: 6px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 0; color: {HAZE}; }}

QLabel[chip="true"] {{ padding: 4px 9px; border-radius: 3px; }}
QLabel[chip="true"][state="good"] {{ color: {KELP}; }}
QLabel[chip="true"][state="bad"] {{ background: {CORAL}; color: {DEEP}; font-weight: bold; }}
QLabel[chip="true"][state="warn"] {{ background: {FLOAT}; color: {DEEP}; font-weight: bold; }}
QLabel[muted="true"], QLabel#viewsHint {{ color: {HAZE}; }}
QLabel#depthLabel {{ font-size: 46px; font-weight: 300; }}
"""
