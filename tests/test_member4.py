import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
from PySide6.QtCore import QPoint, QPointF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.image_processing import load_image
from src.main_window import MainWindow, SAMPLE_IMAGE
from src.point_extraction import trace_curve

app = QApplication.instance() or QApplication([])


def response(x):
    return 310 - 0.00062 * (x - 60) ** 2


def noisy_graph(ink, extension):
    """Known curve with labels, grid, axes, anti-aliasing and matching specks."""
    image = np.full((420, 720, 3), 255, np.uint8)
    grid, black = (190,) * 3, (15,) * 3
    for x in range(60, 680, 60):
        cv2.line(image, (x, 20), (x, 370), grid)
    for y in range(70, 380, 60):
        cv2.line(image, (60, y), (685, y), grid)
    cv2.line(image, (60, 20), (60, 370), black, 2)
    cv2.line(image, (60, 370), (685, 370), black, 2)
    curve = np.array([(x, round(response(x))) for x in range(60, 681)], np.int32)
    cv2.polylines(image, [curve], False, ink, 3, cv2.LINE_AA)
    cv2.putText(image, "t (s)", (325, 405), cv2.FONT_HERSHEY_SIMPLEX, .7, black)
    rng = np.random.default_rng(12)
    image[rng.integers(0, 420, 1500), rng.integers(0, 720, 1500)] = ink
    data = cv2.imencode(extension, image, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


class TraceTests(unittest.TestCase):
    def test_accuracy_on_noisy_graphs(self):
        for ink in [(30, 35, 215), (15, 15, 15), (165, 90, 40)]:
            for ext in [".png", ".jpg"]:
                with self.subTest(ink=ink, ext=ext):
                    image = noisy_graph(ink, ext)
                    x, y = np.array(trace_curve(image, 320, response(320))).T
                    self.assertGreater(len(x), 60)
                    self.assertTrue(np.all(np.diff(x) > 0))
                    self.assertLess(x[0], 65)
                    self.assertGreater(x[-1], 675)
                    error = np.abs(y - 0.5 - response(x - 0.5))
                    self.assertLess(error.mean(), 0.5)
                    self.assertLess(error.max(), 3)

    def test_sample_follows_selected_color_across_crossings(self):
        image = load_image(SAMPLE_IMAGE)
        original = image.copy()
        blue = trace_curve(image, 240, 180)
        orange = trace_curve(image, 550, 276)
        for points in (blue, orange):
            self.assertLess(points[0][0], 85)
            self.assertGreater(points[-1][0], 935)
        self.assertGreater(max(y for _, y in blue), 415)
        self.assertLess(min(y for _, y in blue), 185)
        for x, y in orange:
            self.assertAlmostEqual(y, 380 - (x - 80) * 190 / 860, delta=3)
        np.testing.assert_array_equal(image, original)

    def test_background_axes_noise_and_outside(self):
        image = noisy_graph((30, 35, 215), ".png")
        image[10, 10] = (30, 35, 215)
        for x, y in [(0, 0), (60, 100), (400, 370), (10, 10), (-1, 5), (720, 100)]:
            with self.subTest(x=x, y=y), self.assertRaises(ValueError):
                trace_curve(image, x, y)

    def test_gap_does_not_collect_distant_same_color_legend(self):
        image = np.full((200, 500, 3), 255, np.uint8)
        image[100:103, 30:350] = (240, 95, 30)
        image[100:103, 390:460] = (240, 95, 30)
        points = trace_curve(image, 190, 102)
        self.assertEqual(points[-1], (349.5, 101.5))
        self.assertEqual({y for _, y in points}, {101.5})


class PointToolTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        settings = QSettings(str(self.folder / "test.ini"), QSettings.Format.IniFormat)
        self.window = MainWindow(settings)
        self.project = self.window.project
        self.view = self.window.image_panel.canvas
        self.window.show()
        self.window.open_image(SAMPLE_IMAGE)
        app.processEvents()

    def tearDown(self):
        self.project.reset()
        self.window.close()

    def click(self, x, y, offset=0):
        pos = self.view.mapFromScene(QPointF(x, y)) + QPoint(offset, 0)
        self.assertTrue(self.view.viewport().rect().contains(pos))
        QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton, pos=pos)

    def zoom_and_pan(self, x, y):
        self.view.zoom(3)
        self.view.centerOn(x, y)
        app.processEvents()
        center = self.view.viewport().rect().center()
        before = self.view.horizontalScrollBar().value()
        end = center + QPoint(48, 28)
        QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton, pos=center)
        QTest.mouseMove(self.view.viewport(), end)
        QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.assertNotEqual(before, self.view.horizontalScrollBar().value())
        self.assertFalse(self.project.is_dirty)

    def test_manual_mark_duplicate_and_erase_after_pan(self):
        self.zoom_and_pan(550, 420)
        self.window.tool_actions["curve"].trigger()
        self.click(550, 420)
        self.click(550, 420)
        points = self.project.curves["Curve 1"]
        self.assertEqual(len(points), 1)
        np.testing.assert_allclose(points[0], (550, 420), atol=0.5)
        self.assertEqual(self.window.markers.items[0].pos(), QPointF(*points[0]))
        self.window.select_tool("erase")
        self.click(550, 420, offset=15)
        self.assertEqual(len(points), 1)
        self.click(550, 420, offset=8)
        self.assertFalse(points)
        self.assertFalse(self.window.markers.items)
        self.project.undo()
        self.assertEqual(len(self.window.markers.items), 1)

    def test_trace_preserves_other_data_and_round_trips(self):
        self.zoom_and_pan(240, 180)
        self.project.add_axis_point(80, 500)
        self.project.set_calibration({"x1": 0})
        self.project.add_curve_point(120, 250)
        self.project.add_curve("Blue")
        changes = []
        self.project.changed.connect(lambda: changes.append(1))
        self.window.tool_actions["trace"].trigger()
        self.click(240, 180)
        expected = trace_curve(load_image(SAMPLE_IMAGE), 240, 180)
        self.assertEqual(changes, [1])
        self.assertEqual(self.project.curves["Blue"], expected)
        self.assertEqual(len(self.window.markers.items), len(expected) + 4)
        self.assertEqual(self.project.curves["Curve 1"], [(120, 250)])
        self.assertEqual(self.project.calibration, {"x1": 0})
        self.assertEqual(self.project.axis_points, [(80, 500)])
        self.project.undo()
        self.assertFalse(self.project.curves["Blue"])
        self.project.redo()
        path = self.folder / "trace.gstudio"
        self.project.save(path)
        self.window.open_project(path)
        self.assertEqual(self.project.curves["Blue"], expected)

    def test_bad_click_and_cancel_preserve_manual_work(self):
        self.project.add_curve_point(150, 230)
        self.window.select_tool("trace")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as ask:
            self.click(300, 250)
            ask.assert_not_called()
            self.click(240, 180)
            ask.assert_called_once()
        self.assertEqual(self.project.curves["Curve 1"], [(150, 230)])
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.click(240, 180)
        self.assertGreater(len(self.project.curves["Curve 1"]), 60)
        self.project.undo()
        self.assertEqual(self.project.curves["Curve 1"], [(150, 230)])


if __name__ == "__main__":
    unittest.main()
