"""Run with python -m unittest discover -s tests -p test_member5.py."""
import csv
import math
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

from src.curve_data import draw_curves, export_table, y_at_x
from src.curve_fit import find_equation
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

    def test_y_at_x_interpolates_between_neighbours(self):
        rows = [(4, 8), (0, 0), (2, 10)]  # Unsorted, as after adding points by hand.
        for x, y in ((0, 0), (1, 5), (2, 10), (3, 9), (4, 8)):
            self.assertEqual(y_at_x(rows, x), [y])
        parabola = [(-3.251974148, -17.52961712), (-2.999011901, -17.83718236)]
        self.assertAlmostEqual(y_at_x(parabola, -3)[0], -17.83598, places=5)

    def test_y_at_x_never_extrapolates(self):
        for x in (-0.01, 4.01):
            with self.assertRaisesRegex(ValueError, "covers 0 to 4"):
                y_at_x([(0, 0), (4, 8)], x)
        with self.assertRaises(ValueError):
            y_at_x([], 1)
        # The table rounds this end value up to 4.009433396.
        self.assertEqual(y_at_x([(0, 0), (4.00943339585, 8)], 4.009433396), [8])

    def test_y_at_x_on_log_axes_and_repeated_x(self):
        self.assertAlmostEqual(y_at_x([(1, 0), (100, 2)], 10, log_x=True)[0], 1)
        self.assertAlmostEqual(y_at_x([(0, 1), (2, 100)], 1, log_y=True)[0], 10)
        self.assertEqual(y_at_x([(2, 45), (2, 15), (10, 30)], 2), [45, 15])

    def test_read_y_field_follows_calibration_edits_and_curve(self):
        panel = self.panel
        panel.x_field.setText("6")
        self.assertEqual(panel.y_result.text(), "Y (px) ≈ 22.5")
        self.project.set_calibration(TRANSFORM)
        panel.x_field.setText("3,0")
        self.assertEqual(panel.y_result.text(), "Y ≈ 40")
        self.model.setData(self.model.index(0, 1), "44")
        self.assertEqual(panel.y_result.text(), "Y ≈ 44")
        panel.x_field.setText("-1")
        self.assertEqual(panel.y_result.text(), "Y ≈ 10  or  70")
        panel.x_field.setText("8")
        self.assertIn("covers -1 to 3", panel.y_result.text())
        panel.x_field.setText("abc")
        self.assertIn("Enter a number", panel.y_result.text())
        self.project.reset()
        self.assertFalse(panel.x_field.isEnabled())
        self.assertNotIn("≈", panel.y_result.text())

    def add_second_curve(self):
        self.project.add_curve("Sıcaklık, $a$")
        self.project.add_curve_point(0, 0)
        self.project.add_curve_point(20, 10)

    def test_read_y_shows_every_curve(self):
        self.add_second_curve()
        self.project.add_curve("Empty")
        self.assertTrue(self.panel.x_field.isEnabled())
        self.panel.x_field.setText("6")
        self.assertEqual(self.panel.y_result.text(),
                         "Curve 1:  Y (px) ≈ 22.5\nSıcaklık, $a$:  Y (px) ≈ 3")
        self.panel.x_field.setText("15")  # Only the second curve reaches this far.
        first, second = self.panel.y_result.text().splitlines()
        self.assertIn("covers 2 to 10", first)
        self.assertIn("≈ 7.5", second)
        self.panel.x_field.setText("abc")
        self.assertEqual(len(self.panel.y_result.text().splitlines()), 1)

    def test_export_holds_every_curve_even_if_the_active_one_is_empty(self):
        self.project.set_calibration(TRANSFORM)
        self.add_second_curve()
        self.project.add_curve("Empty")
        self.assertFalse(self.panel.copy_button.isEnabled())
        self.model.sort(0)
        for suffix, sep in ((".csv", ","), (".txt", "\t")):
            path = self.folder / ("all" + suffix)
            with patch("src.data_panel.destination", return_value=path):
                self.panel.export(suffix[1:])
            with path.open(encoding="utf-8", newline="") as stream:
                header, *rows = csv.reader(stream, delimiter=sep)
            self.assertEqual(header, ["Curve", "X", "Y"])
            self.assertEqual([(name, float(x), float(y)) for name, x, y in rows],
                             [("Curve 1", -1, 10), ("Curve 1", -1, 70), ("Curve 1", 3, 40),
                              ("Sıcaklık, $a$", -2, 100), ("Sıcaklık, $a$", 8, 80)])
        self.assertIn("with 2 curves", self.panel.status.text())

    def test_graph_draws_every_curve_with_its_name(self):
        figure = Figure()
        curves = {"_first": [(10, 4), (2, 5)], "$x_": [(3, 1)]}
        axes = draw_curves(figure, curves, {"_first": "#7c3aed", "$x_": "#0891b2"})
        self.assertEqual([line.get_color() for line in axes.lines], ["#7c3aed", "#0891b2"])
        self.assertEqual([text.get_text() for text in axes.get_legend().get_texts()],
                         list(curves))
        figure.savefig(self.folder / "names.png")  # Must not fail on the lone "$".

    def test_read_y_uses_the_log_scale_of_the_calibration(self):
        p = self.project
        p.reset(SAMPLE_IMAGE)
        p.set_calibration({"pixel_to_data": [[0.01, 0, 0], [0, 0.01, 0]],
                           "x_scale": "log", "y_scale": "linear"})
        p.add_curve_point(0, 0)
        p.add_curve_point(200, 200)
        self.panel.x_field.setText("10")
        self.assertEqual(self.panel.y_result.text(), "Y ≈ 1")

    def test_find_equation_recognises_each_kind(self):
        cases = (
            ("Line", lambda x: 2 * x - 1, "y ≈ 2x - 1"),
            ("Parabola", lambda x: x * x + 5 * x - 12, "y ≈ x² + 5x - 12"),
            ("Parabola", lambda x: -3 * x * x, "y ≈ -3x²"),
            ("Cubic", lambda x: x ** 3 - 20 * x, "y ≈ x³ - 20x"),
            ("Exponential", lambda x: 2 * math.exp(-0.5 * x), "y ≈ 2·e^(-0.5x)"),
            ("Logarithm", lambda x: 3 * math.log(x) + 1, "y ≈ 3·ln(x) + 1"),
        )
        for name, function, equation in cases:
            fit = find_equation([(x / 4, function(x / 4)) for x in range(2, 40)])
            self.assertEqual((fit.name, fit.equation), (name, equation))
            self.assertAlmostEqual(fit.r_squared, 1)

    def test_find_equation_tolerates_reading_noise(self):
        noise = (0.04, -0.05, 0.02, -0.03, 0.05)
        rows = [(x / 4, (x / 4) ** 2 + 5 * x / 4 - 12 + noise[x % 5]) for x in range(-36, 17)]
        self.assertEqual(find_equation(rows[::-1]).name, "Parabola")
        flat = [(x, 5 + noise[x % 5]) for x in range(20)]
        self.assertEqual(find_equation(flat, pixel_height=0.1).name, "Line")
        self.assertEqual(find_equation([(x, 5) for x in range(9)]).equation, "y ≈ 5")

    def test_find_equation_suggests_round_numbers_only_if_they_fit(self):
        def fit(a, b, c):
            return find_equation([(x / 4, a * (x / 4) ** 2 + b * x / 4 + c)
                                  for x in range(-36, 17)])

        read = fit(1.025, 5.137, -11.97)  # Read from a drawing of x² + 5x - 12.
        self.assertEqual(read.equation, "y ≈ 1.025x² + 5.137x - 11.97")
        self.assertEqual(read.rounded, "y = x² + 5x - 12")
        self.assertGreater(read.rounded_error, 0)
        self.assertEqual(fit(1.505, 0, 2.49).rounded, "y = 1.5x² + 2.5")
        self.assertEqual(fit(1.25, 5, -12).rounded, "")

    def test_find_equation_keeps_digits_far_from_zero(self):
        fit = find_equation([(x, (x - 2010) ** 2 + 3) for x in range(2000, 2021)])
        self.assertEqual((fit.name, fit.equation), ("Parabola", "y ≈ x² - 4020x + 4040103"))

    def test_find_equation_admits_when_nothing_fits(self):
        waves = [(x / 5, math.sin(x / 5)) for x in range(60)]
        circle = [(math.cos(t / 5), math.sin(t / 5)) for t in range(31)]
        for rows in (waves, circle):
            with self.assertRaisesRegex(ValueError, "No simple equation"):
                find_equation(rows)
        with self.assertRaisesRegex(ValueError, "At least 4"):
            find_equation([(0, 0), (1, 1), (2, 2)])

    def test_find_equation_button(self):
        panel, p = self.panel, self.project
        panel.fit.click()
        self.assertIn("Calibrate", panel.fit_result.text())
        p.reset(SAMPLE_IMAGE)
        self.assertTrue(panel.fit_result.isHidden())
        self.assertFalse(panel.fit.isEnabled())
        p.set_calibration(TRANSFORM)
        p.replace_curve_points([(x, 50 - x) for x in range(0, 50, 5)])
        panel.fit.click()
        self.assertIn("Line:  y ≈ 4x + 8", panel.fit_result.text())
        p.replace_curve_points([(x, 50 - 2 * x) for x in range(0, 25, 5)])
        self.assertIn("Line:  y ≈ 8x + 16", panel.fit_result.text())

    def test_graph_x_order_and_y_direction(self):
        for pixels in (True, False):
            axes = draw_curves(Figure(), {"Example": [(10, 4), (2, 5)]},
                               {"Example": "#7c3aed"}, pixels)
            self.assertEqual(list(axes.lines[0].get_xdata()), [2, 10])
            self.assertEqual(list(axes.lines[0].get_ydata()), [5, 4])
            self.assertEqual(axes.yaxis_inverted(), pixels)
            self.assertEqual(axes.get_title(), "Example")
            self.assertIsNone(axes.get_legend())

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
