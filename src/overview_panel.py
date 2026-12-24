"""Side panel that shows the progress of the project and the list of curves."""
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from .project import AXIS_POINT_COUNT
from .theme import CURVE_COLORS


class OverviewPanel(QWidget):
    new_curve_requested = Signal()

    def __init__(self, project):
        super().__init__()
        self.project = project
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        self.title = self._label(layout, "heading")
        self.steps = [self._label(layout) for _ in range(4)]

        self._label(layout, "section").setText("Active curve")
        row = QHBoxLayout()
        self.curve_box = QComboBox()
        self.curve_box.textActivated.connect(project.select_curve)
        new_button = QPushButton("New curve")
        new_button.clicked.connect(self.new_curve_requested)
        row.addWidget(self.curve_box, 1)
        row.addWidget(new_button)
        layout.addLayout(row)

        self.curve_info = self._label(layout, "muted")
        layout.addStretch()

        project.changed.connect(self.refresh)
        self.refresh()

    def _label(self, layout, name=""):
        label = QLabel()
        label.setObjectName(name)
        label.setWordWrap(True)
        label.setIndent(0)
        layout.addWidget(label)
        return label

    def refresh(self):
        project = self.project
        image = project.image_path
        self.title.setText(Path(image).name if image else "No image open")

        point_total = sum(len(points) for points in project.curves.values())
        axis_total = len(project.axis_points)
        saved = project.file_path is not None and not project.is_dirty
        steps = [
            (bool(image), "Open a graph image"),
            (axis_total == AXIS_POINT_COUNT,
             f"Mark the axis points ({axis_total}/{AXIS_POINT_COUNT})"),
            (point_total > 0, f"Mark the curve points ({point_total})"),
            (saved, "Save the project"),
        ]
        for label, (done, text) in zip(self.steps, steps):
            label.setText(f"{'✓' if done else '○'}   {text}")

        self.curve_box.clear()
        for index, name in enumerate(project.curves):
            swatch = QPixmap(12, 12)
            swatch.fill(QColor(CURVE_COLORS[index % len(CURVE_COLORS)]))
            self.curve_box.addItem(QIcon(swatch), name)
        self.curve_box.setCurrentText(project.active_curve)
        count = len(project.curves[project.active_curve])
        self.curve_info.setText(f"{count} point{'' if count == 1 else 's'} on this curve")
