"""One card per onboard tool. Layout: ui/ToolsPage.ui, and ui/ToolCard.ui for each card."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QGroupBox, QWidget

from VortexStation.loadUi import loadUi


class ToolsPage(QWidget):
    def __init__(self, tools):
        super().__init__()
        loadUi("ToolsPage", self)
        self.toolsGrid.setAlignment(Qt.AlignTop)
        self._cards = []
        self.setTools(tools)

    def setTools(self, tools):
        self.tools = tools
        for card in self._cards:
            card.deleteLater()
        self._cards = [self._buildCard(i, tool) for i, tool in enumerate(tools.tools)]
        self.refresh()

    def _buildCard(self, index, tool):
        card = loadUi("ToolCard", QGroupBox())
        card.setTitle(tool["name"])
        card.outputLabel.setText(f"PX4 actuator output {tool['output']}")
        # Tracking is off in the .ui file: one command when released, not hundreds while dragging.
        card.slider.valueChanged.connect(lambda v: self._set(index, v / 100))
        card.offButton.clicked.connect(lambda: self._set(index, tool["off"]))
        card.onButton.clicked.connect(lambda: self._set(index, tool["on"]))
        self.toolsGrid.addWidget(card, index // 3, index % 3)
        return card

    def _set(self, index, value):
        self.tools.set(index, value)
        self.refresh()

    def refresh(self):
        for card, value in zip(self._cards, self.tools.values):
            card.valueLabel.setText(f"Last command {value:+.2f}")
            card.slider.blockSignals(True)
            card.slider.setValue(round(value * 100))
            card.slider.blockSignals(False)
