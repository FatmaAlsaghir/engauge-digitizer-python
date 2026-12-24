"""Draws the project's points on top of the graph image."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPen
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsLineItem,
                               QGraphicsSimpleTextItem)

from .theme import AXIS_COLOR, CURVE_COLORS

RADIUS = 5


class MarkerLayer:
    def __init__(self, scene):
        self.scene = scene
        self.items = []

    def forget(self):
        """Call after the image panel has cleared the scene and deleted our items."""
        self.items = []

    def draw(self, project):
        for item in self.items:
            self.scene.removeItem(item)
        self.items = []

        for number, (x, y) in enumerate(project.axis_points, start=1):
            self._add_axis_marker(x, y, number)
        for index, points in enumerate(project.curves.values()):
            color = CURVE_COLORS[index % len(CURVE_COLORS)]
            for x, y in points:
                self._add_curve_marker(x, y, color)

    def _add_curve_marker(self, x, y, color):
        circle = QGraphicsEllipseItem(-RADIUS, -RADIUS, 2 * RADIUS, 2 * RADIUS)
        circle.setBrush(QColor(color))
        circle.setPen(QPen(QColor("white"), 1.5))
        self._place(circle, x, y)

    def _add_axis_marker(self, x, y, number):
        pen = QPen(QColor(AXIS_COLOR), 2.5)
        for line in ((-9, 0, 9, 0), (0, -9, 0, 9)):
            item = QGraphicsLineItem(*line)
            item.setPen(pen)
            self._place(item, x, y)
        label = QGraphicsSimpleTextItem(f"A{number}")
        label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        label.setBrush(QColor(AXIS_COLOR))
        self._place(label, x, y)
        # The label ignores the zoom, so this offset is always in screen pixels.
        label.setTransform(label.transform().translate(8, -24))

    def _place(self, item, x, y):
        item.setPos(x, y)
        # Markers keep the same size on screen at every zoom level.
        item.setFlag(item.GraphicsItemFlag.ItemIgnoresTransformations)
        item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.scene.addItem(item)
        self.items.append(item)
