"""Run with python -m unittest discover -s tests -p test_member5.py."""
import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QTimer, QSettings
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QPushButton
from matplotlib.figure import Figure

from src.curve_data import draw_curve, export_table
from src.data_panel import DataPanel
from src.main_window import MainWindow, SAMPLE_IMAGE
from src.project import Project, read_project_file

APP = QApplication.instance() or QApplication([])
TRANSFORM = {"pixel_to_data": [[0.5, 0, -2], [0, -2, 100]]}


class DataTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.project = p = Project()
        p.reset(SAMPLE_IMAGE)
        self.panel = DataPanel(p)
        self.addCleanup(self.panel.deleteLater)
        self.model = self.panel.model
        p.add_curve_point(10, 30)
        p.add_curve_point(2, 45)
        p.add_curve_point(2, 15)

    def test_pixel_labels_and_reset(self):
        self.assertEqual(self.model.labels, ("X (px)", "Y (px)"))
        self.assertTrue(self.panel.csv.isEnabled())
        self.project.reset()
        self.assertFalse(self.model.points())
        for button in (self.panel.csv, self.panel.txt, self.panel.plot):
            self.assertFalse(button.isEnabled())

    def test_numeric_stable_sort_edit_and_undo(self):
        self.model.sort(0)
        self.assertEqual(self.model.points(), [(2, 45), (2, 15), (10, 30)])
        self.assertTrue(self.model.setData(self.model.index(1, 0), "11,5"))
        self.assertEqual(self.project.curves["Curve 1"], [(10, 30), (2, 45), (11.5, 15)])
        self.project.undo()
        self.assertEqual(self.model.points()[1], (2, 15))
        self.project.redo()
        self.model.sort(1, Qt.SortOrder.DescendingOrder)
        self.assertEqual(self.model.points(), [(2, 45), (10, 30), (11.5, 15)])

    def test_invalid_edits_do_not_pollute_history(self):
        for text in ("", "nan", "abc", "inf", "1e500", "2,3,4"):
            self.assertFalse(self.model.setData(self.model.index(0, 0), text))
        self.project.undo()
        self.assertEqual(self.model.rowCount(), 2)

    def test_calibrated_edit_round_trip_and_axis_reset(self):
        p = self.project
        p.add_axis_point(0, 0)
        p.set_calibration(TRANSFORM)
        self.assertEqual(self.model.points(), [(3, 40), (-1, 10), (-1, 70)])
        self.model.sort(1)
        self.assertTrue(self.model.setData(self.model.index(0, 1), "-4"))
        self.assertEqual(p.curves["Curve 1"][1], (2, 52))
        path = self.folder / "sample.gstudio"
        p.save(path)
        p.reset()
        p.restore(read_project_file(path), path)
        self.assertEqual(self.model.points()[0], (-1, -4))
        p.remove_nearest(0, 0, 1)
        self.assertTrue(self.model.pixels)
        self.assertIn((2, 52), self.model.points())

    def test_forward_only_conversion_is_read_only(self):
        self.project.pixel_to_data = lambda x, y: (x + y, y - x)
        self.project.set_calibration({"ready": True})
        self.assertEqual(self.model.points()[0], (40, 20))
        self.assertFalse(self.model.setData(self.model.index(0, 1), "4"))
        self.assertTrue(self.panel.csv.isEnabled())

    def test_invalid_calibration_never_exports_pixels_as_data(self):
        for values in ({"x1": 1}, {"pixel_to_data": [[1, 2, 3], [2, 4, 6]]}):
            self.project.set_calibration(values)
            self.assertFalse(self.panel.csv.isEnabled())
            self.assertTrue(self.model.error)

    def test_switch_curves(self):
        self.project.add_curve("Second")
        self.project.add_curve_point(3, 7)
        self.assertEqual(self.model.points(), [(3, 7)])
        self.project.select_curve("Curve 1")
        self.assertEqual(self.model.rowCount(), 3)

    def test_demo_uses_sample_axis_scale(self):
        path = SAMPLE_IMAGE.parents[1] / "demo_member5.gstudio"
        self.project.restore(read_project_file(path), path)
        self.assertEqual(Path(self.project.image_path), SAMPLE_IMAGE.resolve())
        self.assertEqual(self.model.labels, ("X", "Y"))
        self.assertAlmostEqual(self.model.points()[0][0], 0)
        self.assertAlmostEqual(self.model.points()[0][1], 5)
        self.assertAlmostEqual(self.model.points()[-1][0], 10)
        self.assertAlmostEqual(max(y for x, y in self.model.points()), 8)

    def test_csv_txt_use_view_order_and_full_precision(self):
        self.project.set_calibration(TRANSFORM)
        self.model.setData(self.model.index(0, 0), "1.234567890123")
        self.model.sort(1)
        for suffix, sep in ((".csv", ","), (".txt", "\t")):
            path = self.folder / ("ölçüm" + suffix)
            with patch("src.data_panel.destination", return_value=path):
                self.panel.export(suffix[1:])
            with path.open(encoding="utf-8", newline="") as stream:
                header, *rows = csv.reader(stream, delimiter=sep)
            self.assertEqual(header, ["X", "Y"])
            self.assertEqual([tuple(map(float, row)) for row in rows], self.model.points())
            self.assertAlmostEqual(float(rows[1][0]), 1.234567890123, places=13)

    def test_failed_export_keeps_previous_file(self):
        path = self.folder / "output.csv"
        path.write_text("old")
        with self.assertRaises(ValueError):
            export_table(path, [(3, float("nan"))], ("X", "Y"))
        self.assertEqual(path.read_text(), "old")
        self.assertEqual(list(self.folder.iterdir()), [path])

    def test_graph_x_order_and_y_direction(self):
        for pixels in (True, False):
            axes = draw_curve(Figure(), [(10, 4), (2, 5)], "Example", pixels)
            self.assertEqual(list(axes.lines[0].get_xdata()), [2, 10])
            self.assertEqual(list(axes.lines[0].get_ydata()), [5, 4])
            self.assertEqual(axes.yaxis_inverted(), pixels)

    def test_window_to_preview_and_png(self):
        settings = QSettings(str(self.folder / "test.ini"), QSettings.Format.IniFormat)
        window = MainWindow(settings)
        self.addCleanup(window.deleteLater)
        window.open_image(SAMPLE_IMAGE)
        window.select_tool("curve")
        window.handle_click(40, 60)
        window.handle_click(70, 50)
        panel = window.findChild(DataPanel)
        self.assertEqual(panel.model.points(), [(40, 60), (70, 50)])
        output = self.folder / "curve.png"

        def save():
            dialog = APP.activeModalWidget()
            try:
                dialog.findChild(QPushButton, "primary").click()
            finally:
                dialog.accept()

        with patch("src.data_panel.destination", return_value=output):
            QTimer.singleShot(0, save)
            panel.preview()
        self.assertFalse(QImage(str(output)).isNull())
