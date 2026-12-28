"""Run with python -m unittest discover -s tests -p test_improvements.py -v"""
import os
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QLocale, QSettings
from PySide6.QtWidgets import QApplication, QMessageBox

from src.calibration import make_calibration, reversed_axes
from src.calibration_panel import CalibrationPanel
from src.data_panel import DataPanel
from src.main_window import MainWindow, SAMPLE_IMAGE

app = QApplication.instance() or QApplication([])

# The sample image: X runs from 0 to 10 and Y from 0 to 10.
POINTS = [(80, 500), (940, 500), (80, 100)]


class WindowCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        settings = QSettings(str(self.folder / "test.ini"), QSettings.Format.IniFormat)
        self.window = MainWindow(settings)
        self.project = self.window.project
        self.calibration = self.window.findChild(CalibrationPanel)
        self.window.open_image(SAMPLE_IMAGE)

    def tearDown(self):
        self.project.reset()  # Nothing unsaved, so no question on close.
        self.window.close()


class ScaleBoxTests(WindowCase):
    def test_opening_an_image_again_restores_linear_scales(self):
        self.calibration.scale_boxes[0].setCurrentText("log")
        self.window.open_image(SAMPLE_IMAGE)
        self.assertEqual(self.calibration._scales(), ["linear", "linear"])

    def test_opening_a_project_shows_its_own_scales(self):
        for point in POINTS:
            self.project.add_axis_point(*point)
        self.project.set_calibration({"pixel_to_data": [[0.01, 0, 0], [0, -0.025, 12.5]],
                                      "x_scale": "log", "y_scale": "linear"})
        path = self.folder / "log.gstudio"
        self.project.save(path)
        self.window.open_image(SAMPLE_IMAGE)
        self.window.open_project(path)
        self.assertEqual(self.calibration._scales(), ["log", "linear"])


class ClearCurveTests(WindowCase):
    def test_clears_only_the_active_curve_and_can_be_undone(self):
        self.assertFalse(self.window.clear_action.isEnabled())
        self.project.add_axis_point(*POINTS[0])
        self.project.add_curve_point(100, 200)
        self.project.add_curve("Second")
        self.project.add_curve_point(300, 200)
        self.project.add_curve_point(310, 210)
        self.window.clear_action.trigger()
        self.assertEqual(self.project.curves["Second"], [])
        self.assertEqual(self.project.curves["Curve 1"], [(100, 200)])
        self.assertEqual(self.project.axis_points, [POINTS[0]])
        self.assertFalse(self.window.clear_action.isEnabled())
        self.project.undo()  # One step brings every point back.
        self.assertEqual(self.project.curves["Second"], [(300, 200), (310, 210)])


class CopyTests(WindowCase):
    def test_copy_uses_tabs_and_the_system_decimal_mark(self):
        data = self.window.findChild(DataPanel)
        self.assertFalse(data.copy_button.isEnabled())
        for point in POINTS:
            self.project.add_axis_point(*point)
        self.project.set_calibration({"pixel_to_data": [[0.01, 0, 0], [0, -0.025, 12.5]]})
        self.project.add_curve_point(150, 100)
        for locale, row in (("tr_TR", "1,5\t10,0"), ("en_US", "1.5\t10.0")):
            with patch.object(QLocale, "system", return_value=QLocale(locale)):
                data.copy_button.click()
            self.assertEqual(QApplication.clipboard().text(), "X\tY\n" + row)
        self.assertIn("Copied 1 points", data.status.text())


class UncalibratedWarningTests(WindowCase):
    def test_pixel_values_leave_only_after_a_yes(self):
        data = self.window.findChild(DataPanel)
        self.project.add_curve_point(150, 100)
        QApplication.clipboard().setText("old")
        buttons = QMessageBox.StandardButton
        with patch.object(QMessageBox, "question", return_value=buttons.No) as ask, \
                patch("src.data_panel.destination") as destination:
            data.copy_button.click()
            data.csv.click()
            data.txt.click()
        self.assertEqual(ask.call_count, 3)
        destination.assert_not_called()
        self.assertEqual(QApplication.clipboard().text(), "old")
        with patch.object(QMessageBox, "question", return_value=buttons.Yes):
            data.copy_button.click()
        self.assertTrue(QApplication.clipboard().text().startswith("X (px)\tY (px)"))


class ReversedAxisTests(WindowCase):
    def test_only_shrinking_axes_are_named(self):
        def named(values, points=POINTS):
            return reversed_axes(make_calibration(points, values))

        self.assertEqual(named([(0, 0), (10, 0), (0, 10)]), [])
        self.assertEqual(named([(10, 0), (0, 0), (10, 10)]), ["X"])
        self.assertEqual(named([(0, 10), (10, 10), (0, 0)]), ["Y"])
        self.assertEqual(named([(10, 10), (0, 10), (10, 0)]), ["X", "Y"])
        # The same graph photographed on its side is not reported.
        sideways = [(100, 80), (100, 940), (500, 80)]
        self.assertEqual(named([(0, 0), (10, 0), (0, 10)], sideways), [])
        self.assertEqual(reversed_axes({"x1": 0}), [])

    def test_the_panel_warns_but_still_calibrates(self):
        for point in POINTS:
            self.project.add_axis_point(*point)
        for pair, value in zip(self.calibration.fields, [("10", "0"), ("0", "0"), ("10", "10")]):
            for field, text in zip(pair, value):
                field.setText(text)
        for row in range(3):
            self.calibration._store_texts(row)
        self.calibration.apply_button.click()
        self.assertIn("✓", self.calibration.status.text())
        self.assertIn("X values decrease to the right", self.calibration.status.text())
        self.assertNotIn("Y values", self.calibration.status.text())


class OpenCvErrorTests(WindowCase):
    def test_a_far_too_large_image_gets_a_plain_message(self):
        def chunk(kind, data):
            return (struct.pack(">I", len(data)) + kind + data
                    + struct.pack(">I", zlib.crc32(kind + data)))

        header = struct.pack(">IIBBBBB", 100_000, 100_000, 8, 2, 0, 0, 0)
        huge = self.folder / "huge.png"
        huge.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                         + chunk(b"IDAT", zlib.compress(bytes(100))) + chunk(b"IEND", b""))
        self.project.add_curve_point(100, 200)
        with patch.object(QMessageBox, "question",
                          return_value=QMessageBox.StandardButton.Discard), \
                patch.object(QMessageBox, "warning") as warning:
            self.window.open_image(huge)
        warning.assert_called_once()
        self.assertIn("could not be processed", warning.call_args.args[2])
        self.assertEqual(self.project.image_path, str(SAMPLE_IMAGE))  # Work is kept.
        self.assertEqual(self.project.curves["Curve 1"], [(100, 200)])


if __name__ == "__main__":
    unittest.main()
