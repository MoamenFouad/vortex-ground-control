STYLE = """
QWidget { background: #0d1520; color: #e6edf3; font-size: 13px; }
QGroupBox { border: 1px solid #22303d; border-radius: 6px; margin-top: 16px; padding-top: 4px; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; color: #8b9bab; }
QPushButton { background: #1b2938; border: 1px solid #2d4052; border-radius: 4px; padding: 5px 8px; }
QPushButton:hover { background: #24374a; }
QPushButton:checked, QPushButton#saveButton { background: #0277bd; border-color: #4fc3f7; }
QPushButton#armButton { background: #7a4a00; border-color: #ffb300; }
QPushButton:disabled { background: #111b26; color: #55646f; border-color: #1b2938; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit { background: #111d2a; border: 1px solid #2d4052; border-radius: 4px; padding: 3px; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #6b7f91; border-radius: 3px; background: #111d2a; }
QCheckBox::indicator:checked { background: #4fc3f7; }
QTabBar::tab { background: #111b26; padding: 7px 22px; }
QTabBar::tab:selected { background: #1b2938; border-bottom: 2px solid #4fc3f7; }
QTabWidget::pane { border: 1px solid #22303d; }
QScrollArea { border: none; }
QLabel#viewsHint { color: #8b9bab; }
QLabel[chip="true"] { background: #1b2938; border-radius: 4px; padding: 5px 10px; font-weight: bold; }
QLabel[chip="true"][state="good"] { background: #14532d; }
QLabel[chip="true"][state="bad"] { background: #6b1f24; }
QLabel[chip="true"][state="warn"] { background: #8a5a00; }
"""
