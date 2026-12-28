"""Run with python -m unittest discover -s tests -p test_member3.py -v"""
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.calibration import (LINEAR, LOG, CalibrationError, data_to_pixel, looks_sideways,
                             make_calibration, pixel_to_data)
from src.calibration_panel import CalibrationPanel, read_number
from src.main_window import SAMPLE_IMAGE, MainWindow
from src.project import Project, read_project_file

app = QApplication.instance() or QApplication([])

# The sample image: X runs from 0 to 10 and Y from 0 to 10.
POINTS = [(80, 500), (940, 500), (80, 100)]
VALUES = [(0, 0), (10, 0), (0, 10)]


class CalibrationTests(unittest.TestCase):
    def assert_pair(self, actual, expected, places=7):
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b, places=places)

    def test_linear(self):
        calibration = make_calibration(POINTS, VALUES)
        self.assert_pair(pixel_to_data(calibration, 510, 300), (5, 5))
        for point, value in zip(POINTS, VALUES):
            self.assert_pair(pixel_to_data(calibration, *point), value)

    def test_points_do_not_have_to_be_on_the_axes(self):
        calibration = make_calibration([(166, 460), (854, 420), (510, 140)],
                                       [(1, 1), (9, 2), (5, 9)])
        self.assert_pair(pixel_to_data(calibration, 80, 500), (0, 0))

    def test_log_axes(self):
        calibration = make_calibration(POINTS, [(1, 0.01), (100, 0.01), (1, 1)], LOG, LOG)
        self.assert_pair(pixel_to_data(calibration, 510, 300), (10, 0.1))

    def test_rotated_image(self):
        def rotate(x, y, angle=math.radians(15)):
            return (x * math.cos(angle) - y * math.sin(angle),
                    x * math.sin(angle) + y * math.cos(angle))

        calibration = make_calibration([rotate(*p) for p in POINTS], VALUES)
        self.assert_pair(pixel_to_data(calibration, *rotate(510, 300)), (5, 5))

    def test_inverse(self):
        for x_scale, y_scale in ((LINEAR, LINEAR), (LOG, LINEAR), (LOG, LOG)):
            calibration = make_calibration([(82, 503), (938, 470), (70, 95)],
                                           [(1, 2), (1000, 2), (1, 50)], x_scale, y_scale)
            data = pixel_to_data(calibration, 321, 234)
            self.assert_pair(data_to_pixel(calibration, *data), (321, 234))

    def test_very_different_units(self):
        calibration = make_calibration(POINTS, [(0, 0), (1e-9, 0), (0, 1e12)])
        x, y = pixel_to_data(calibration, 510, 300)
        self.assertAlmostEqual(x / 5e-10, 1)
        self.assertAlmostEqual(y / 5e11, 1)

    def test_unusable_input(self):
        cases = [
            ([(0, 0), (50, 0), (100, 0)], VALUES, LINEAR),        # points on one line
            ([(0, 0), (0, 0), (100, 50)], VALUES, LINEAR),        # same point twice
            (POINTS, [(1, 0), (1, 5), (1, 9)], LINEAR),           # X never changes
            (POINTS, [(0, 0), (1, 1), (2, 2)], LINEAR),           # values on one line
            (POINTS, [(0, 1), (10, 1), (1, 10)], LOG),            # zero on a log axis
            (POINTS, [(math.nan, 0), (10, 0), (0, 10)], LINEAR),
            (POINTS[:2], VALUES[:2], LINEAR),
        ]
        for points, values, scale in cases:
            with self.subTest(points=points, values=values):
                with self.assertRaises(CalibrationError):
                    make_calibration(points, values, scale, scale)

    def test_damaged_stored_calibration(self):
        for stored in ({}, {"x1": 0}, {"pixel_to_data": [[1, 2, 3], [2, 4, 6]]},
                       {"pixel_to_data": "abc"},
                       {"pixel_to_data": [[1, 0, 0], [0, 1, 0]], "x_scale": "cubic"}):
            with self.subTest(stored=stored), self.assertRaises(CalibrationError):
                pixel_to_data(stored, 1, 1)

    def test_looks_sideways(self):
        def sideways(values, points=POINTS, scale=LINEAR):
            return looks_sideways(make_calibration(points, values, scale, scale))

        self.assertFalse(sideways(VALUES))
        self.assertFalse(sideways([(0, 10), (10, 10), (0, 0)]))  # Reversed, not sideways
        self.assertFalse(sideways([(0, 0), (1000, 0), (0, 0.001)]))
        self.assertFalse(sideways([(1, 1), (100, 1), (1, 1000)], scale=LOG))
        self.assertTrue(sideways([(0, 0), (0, 10), (10, 0)]))  # A2 and A3 swapped
        self.assertTrue(sideways([(1, 1), (1, 1000), (100, 1)], scale=LOG))
        # Only the point in the bottom left corner has a wrong value.
        corners = [(80, 100), (80, 500), (940, 500)]
        self.assertFalse(sideways([(-3, 10), (-3, -10), (7, -10)], corners))
        self.assertTrue(sideways([(-3, 10), (7, 10), (7, -10)], corners))
        # A tilted scan is fine, an image on its side is reported.
        for angle, expected in ((15, False), (-30, False), (90, True), (-90, True)):
            c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            points = [(x * c - y * s, x * s + y * c) for x, y in POINTS]
            self.assertEqual(sideways(VALUES, points), expected)
        self.assertFalse(looks_sideways({"x1": 0}))

    def test_read_number(self):
        self.assertEqual(read_number(" 2,5 "), 2.5)
        self.assertEqual(read_number("-1e-3"), -0.001)
        for text in ("", "abc", "nan", "inf", "1.000,5"):
            with self.assertRaises(CalibrationError):
                read_number(text)


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.project = Project()
        self.project.reset(SAMPLE_IMAGE)
        self.panel = CalibrationPanel(self.project)
        self.addCleanup(self.panel.deleteLater)

    def add_points(self):
        for point in POINTS:
            self.project.add_axis_point(*point)

    def type(self, row, x, y):
        for field, value in zip(self.panel.fields[row], (x, y)):
            field.clear()
            QTest.keyClicks(field, str(value))

    def form(self):
        return [tuple(field.text() for field in pair) for pair in self.panel.fields]

    def calibrate(self):
        self.add_points()
        for row, value in enumerate(VALUES):
            self.type(row, *value)
        self.panel.apply_button.click()

    def test_fields_wait_for_their_points(self):
        self.assertFalse(self.panel.fields[0][0].isEnabled())
        self.project.add_axis_point(*POINTS[0])
        self.assertTrue(self.panel.fields[0][0].isEnabled())
        self.assertFalse(self.panel.fields[1][0].isEnabled())
        self.assertFalse(self.panel.apply_button.isEnabled())

    def test_calibrate_undo_redo(self):
        self.calibrate()
        self.assertAlmostEqual(self.project.pixel_to_data(510, 300)[0], 5)
        self.assertIn("✓", self.panel.status.text())
        self.project.undo()
        self.assertEqual(self.project.calibration, {})
        self.assertEqual(self.form()[1], ("10", "0"))  # Typed values are not lost.
        self.project.redo()
        self.assertIn("✓", self.panel.status.text())

    def test_calibrating_twice_adds_no_extra_undo_step(self):
        self.calibrate()
        self.panel.apply_button.click()
        self.project.undo()
        self.assertEqual(self.project.calibration, {})

    def test_values_stay_with_their_point_when_another_is_erased(self):
        self.calibrate()
        self.project.remove_nearest(*POINTS[0], 1)
        self.assertEqual(self.form(), [("10", "0"), ("0", "10"), ("", "")])
        self.assertIn("still to mark: 1", self.panel.status.text())
        self.project.undo()
        self.assertEqual(self.form()[0], ("0", "0"))
        self.assertIn("✓", self.panel.status.text())

    def test_curve_points_do_not_disturb_typing(self):
        self.add_points()
        self.type(0, "1,", "")
        self.project.add_curve_point(200, 200)
        self.assertEqual(self.form()[0], ("1,", ""))

    def test_unapplied_edits_are_reported(self):
        self.calibrate()
        self.type(1, 20, 0)
        self.assertIn("Press Calibrate", self.panel.status.text())
        self.assertAlmostEqual(self.project.pixel_to_data(940, 500)[0], 10)

    def test_sideways_axes_are_reported_but_still_calibrate(self):
        self.add_points()
        self.project.set_calibration(make_calibration(POINTS, [(0, 0), (0, 10), (10, 0)]))
        self.assertIn("✓", self.panel.status.text())
        self.assertIn("turned on their side", self.panel.status.text())
        self.project.set_calibration(make_calibration(POINTS, VALUES))
        self.assertNotIn("⚠", self.panel.status.text())

    def test_errors_change_nothing(self):
        self.add_points()
        self.type(0, 0, 0)
        self.panel.apply_button.click()
        self.assertIn("X value of A2", self.panel.status.text())
        self.type(1, "ten", 0)
        self.type(2, 0, 10)
        self.panel.apply_button.click()
        self.assertIn("ten", self.panel.status.text())
        self.assertEqual(self.project.calibration, {})

    def test_new_image_clears_the_form(self):
        self.calibrate()
        self.project.reset("other.png")
        self.add_points()
        self.assertEqual(self.form(), [("", "")] * 3)

    def test_project_file_round_trip(self):
        self.add_points()
        for row, value in enumerate([(1, 0), (1000, 0), (1, 10)]):
            self.type(row, *value)
        self.panel.scale_boxes[0].setCurrentText(LOG)
        self.panel.apply()
        expected = self.project.pixel_to_data(300, 200)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.gstudio"
            self.project.save(path)
            self.project.reset()
            self.project.restore(read_project_file(path), path)
        self.assertEqual(self.project.pixel_to_data(300, 200), expected)
        self.assertEqual(self.form()[1], ("1000", "0"))
        self.assertEqual(self.panel.scale_boxes[0].currentText(), LOG)
        self.assertIn("✓", self.panel.status.text())

    def test_calibration_written_by_another_module(self):
        self.add_points()
        self.project.set_calibration(
            {"pixel_to_data": [[1 / 86, 0, -80 / 86], [0, -0.025, 12.5]]})
        self.assertIn("✓", self.panel.status.text())
        self.assertEqual(float(self.form()[1][0]), 10)
        self.project.set_calibration({"x1": 0})
        self.assertIn("not valid", self.panel.status.text())


class WindowTests(unittest.TestCase):
    def test_click_enter_values_and_convert(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = QSettings(str(Path(folder) / "t.ini"), QSettings.Format.IniFormat)
            window = MainWindow(settings)
            window.show()
            window.open_image(SAMPLE_IMAGE)
            app.processEvents()
            window.select_tool("axis")
            canvas = window.image_panel.canvas
            for point in POINTS:
                QTest.mouseClick(canvas.viewport(), Qt.MouseButton.LeftButton,
                                 pos=canvas.mapFromScene(QPointF(*point)))
            panel = window.findChild(CalibrationPanel)
            for pair, value in zip(panel.fields, VALUES):
                for field, number in zip(pair, value):
                    QTest.keyClicks(field, str(number))
            QTest.keyClick(panel.fields[2][1], Qt.Key.Key_Return)
            x, y = window.project.pixel_to_data(510, 300)
            self.assertAlmostEqual(x, 5, delta=0.05)
            self.assertAlmostEqual(y, 5, delta=0.05)
            json.dumps(window.project.calibration)
            window.project.reset()
            window.close()


if __name__ == "__main__":
    unittest.main()
