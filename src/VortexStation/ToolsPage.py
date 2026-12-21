"""One card per onboard tool."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget


class ToolsPage(QWidget):
    def __init__(self, tools):
        super().__init__()
        self._grid = QGridLayout(self)
        self._grid.setAlignment(Qt.AlignTop)
        self._cards = []
        self.setTools(tools)

    def setTools(self, tools):
        self.tools = tools
        for card in self._cards:
            card["box"].deleteLater()
        self._cards = [self._buildCard(i, tool) for i, tool in enumerate(tools.tools)]
        self.refresh()

    def _buildCard(self, index, tool):
        box = QGroupBox(tool["name"])
        column = QVBoxLayout(box)
        value = QLabel()
        slider = QSlider(Qt.Horizontal, minimum=-100, maximum=100)
        slider.setTracking(False)      # one command when released, not hundreds while dragging
        slider.valueChanged.connect(lambda v: self._set(index, v / 100))
        row = QHBoxLayout()
        for text, key in (("Off / close", "off"), ("On / open", "on")):
            button = QPushButton(text)
            button.clicked.connect(lambda _, v=tool[key]: self._set(index, v))
            row.addWidget(button)
        column.addWidget(QLabel(f"PX4 actuator output {tool['output']}"))
        column.addWidget(value)
        column.addWidget(slider)
        column.addLayout(row)
        self._grid.addWidget(box, index // 3, index % 3)
        return {"box": box, "value": value, "slider": slider}

    def _set(self, index, value):
        self.tools.set(index, value)
        self.refresh()

    def refresh(self):
        for card, value in zip(self._cards, self.tools.values):
            card["value"].setText(f"Last command {value:+.2f}")
            card["slider"].blockSignals(True)
            card["slider"].setValue(round(value * 100))
            card["slider"].blockSignals(False)
