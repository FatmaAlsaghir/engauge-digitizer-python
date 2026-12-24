"""Embeddable image workspace. The scene always uses original image pixels."""
from PySide6.QtCore import Qt, Signal, QPointF, QRectF
from PySide6.QtGui import QImage, QPixmap, QPainter, QColor
from PySide6.QtWidgets import (QWidget, QGraphicsView, QGraphicsScene, QVBoxLayout,
    QHBoxLayout, QPushButton, QCheckBox, QLabel, QSpinBox, QColorDialog,
    QFileDialog, QMessageBox)
from .image_processing import load_image, process


class Canvas(QGraphicsView):
    picked = Signal(float, float)

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(self.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QColor('#e5ebf1'))
        self.item = None
        self.auto_fit = True
        self.start = None

    def show_pixels(self, array, fresh=False):
        h, w = array.shape[:2]
        image = QImage(array.data, w, h, array.strides[0], QImage.Format.Format_BGR888).copy()
        pixmap = QPixmap.fromImage(image)
        if fresh or self.item is None:
            self.scene().clear()
            self.item = self.scene().addPixmap(pixmap)
            self.item.setZValue(-10)
            self.setSceneRect(QRectF(0, 0, w, h))
            self.fit()
        else:
            self.item.setPixmap(pixmap)

    def fit(self):
        if self.item is not None:
            self.auto_fit = True
            self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if getattr(self, 'auto_fit', False):
            self.fit()

    def zoom(self, factor):
        if self.item is not None and 0.005 <= self.transform().m11()*factor <= 64:
            self.auto_fit = False
            self.scale(factor, factor)

    def wheelEvent(self, event):
        if event.angleDelta().y():
            self.zoom(1.2 if event.angleDelta().y() > 0 else 1/1.2)
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.start = event.position()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if self.start is not None and event.button() == Qt.MouseButton.LeftButton:
            click = (event.position()-self.start).manhattanLength() < 4
            self.start = None
            p = self.mapToScene(event.position().toPoint())
            if click and self.item is not None and self.sceneRect().contains(p):
                if p.x() < self.sceneRect().width() and p.y() < self.sceneRect().height():
                    self.picked.emit(p.x(), p.y())


class ImagePanel(QWidget):
    point_clicked = Signal(float, float)
    image_loaded = Signal(object)
    image_changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.original = self.current = self.target = None
        self.canvas = Canvas()
        layout = QVBoxLayout(self)
        top, filters = QHBoxLayout(), QHBoxLayout()
        layout.addLayout(top)
        layout.addLayout(filters)
        layout.addWidget(self.canvas, 1)
        self.status = QLabel('Open a PNG or JPEG to start')
        layout.addWidget(self.status)
        def button(row, title, callback):
            b = QPushButton(title)
            b.clicked.connect(lambda checked=False: callback())
            row.addWidget(b)
            return b
        button(top, 'Open image', self.choose).setObjectName('primary')
        top.addStretch()
        button(top, '−', lambda: self.canvas.zoom(1/1.2))
        button(top, '+', lambda: self.canvas.zoom(1.2))
        button(top, 'Fit', self.canvas.fit)
        self.gray, self.noise = QCheckBox('Grayscale'), QCheckBox('Denoise')
        for box in (self.gray, self.noise):
            filters.addWidget(box)
            box.toggled.connect(self.refresh)
        self.color = button(filters, 'Filter color', self.pick_color)
        filters.addWidget(QLabel('Hue range ±'))
        self.range = QSpinBox()
        self.range.setRange(0, 90)
        self.range.setValue(12)
        self.range.valueChanged.connect(self.refresh)
        filters.addWidget(self.range)
        filters.addStretch()
        button(filters, 'Reset filters', self.reset)
        self.canvas.picked.connect(self.report)

    def report(self, x, y):
        self.status.setText(f'Image coordinates    x = {x:.1f}    y = {y:.1f} px')
        self.point_clicked.emit(x, y)

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open graph', '', 'Images (*.png *.jpg *.jpeg *.PNG *.JPG *.JPEG)')
        if path:
            try:
                self.load(path)
            except (OSError, ValueError, RuntimeError) as exc:
                QMessageBox.warning(self, 'Open image', str(exc))

    def load(self, path):
        self.original = load_image(path)
        self.reset(fresh=True)
        h, w = self.original.shape[:2]
        self.status.setText(f'{w} × {h} px    •    Scroll to zoom, drag to pan, click to inspect')
        self.image_loaded.emit(self.original)
        self.image_changed.emit(self.current)

    def reset(self, fresh=False):
        self.target = None
        self.color.setText('Filter color')
        for widget in (self.gray, self.noise, self.range):
            widget.blockSignals(True)
        self.gray.setChecked(False)
        self.noise.setChecked(False)
        self.range.setValue(12)
        for widget in (self.gray, self.noise, self.range):
            widget.blockSignals(False)
        self.refresh(fresh=fresh)

    def pick_color(self):
        color = QColorDialog.getColor(QColor('#2563eb'), self, 'Keep this curve color')
        if color.isValid():
            self.target = (color.blue(), color.green(), color.red())
            self.color.setText(color.name())
            self.refresh()

    def refresh(self, *args, fresh=False):
        if self.original is None:
            return
        self.current = process(self.original, self.gray.isChecked(), self.noise.isChecked(),
                               self.target, self.range.value())
        self.canvas.show_pixels(self.current, fresh)
        if not fresh:
            self.image_changed.emit(self.current)
