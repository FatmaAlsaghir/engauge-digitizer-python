import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.main_window import SAMPLE_IMAGE, MainWindow
from src.project import Project, ProjectError, read_project_file

app = QApplication.instance() or QApplication([])


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.project = Project()
        self.project.reset(SAMPLE_IMAGE)

    def test_undo_and_redo(self):
        self.project.add_curve_point(10, 20)
        self.project.undo()
        self.assertEqual(self.project.curves, {"Curve 1": []})
        self.assertFalse(self.project.is_dirty)
        self.project.redo()
        self.assertEqual(self.project.curves, {"Curve 1": [(10, 20)]})

    def test_axis_point_limit(self):
        for x in range(3):
            self.project.add_axis_point(x, 0)
        with self.assertRaises(ProjectError):
            self.project.add_axis_point(9, 9)

    def test_axis_change_clears_calibration(self):
        self.project.add_axis_point(1, 1)
        self.project.set_calibration({"x1": 0})
        self.project.remove_nearest(1, 1, 5)
        self.assertEqual(self.project.calibration, {})
        self.project.undo()
        self.assertEqual(self.project.calibration, {"x1": 0})

    def test_remove_only_nearby_points(self):
        self.project.add_curve_point(100, 100)
        self.assertFalse(self.project.remove_nearest(200, 200, 10))
        self.assertTrue(self.project.remove_nearest(104, 103, 10))

    def test_curve_names(self):
        for name in ("Curve 1", "   "):
            with self.assertRaises(ProjectError):
                self.project.add_curve(name)

    def test_save_and_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ölçüm.gstudio"
            self.project.add_curve("Sıcaklık")
            self.project.add_curve_point(1.5, 2.5)
            self.project.save(path)
            self.assertFalse(self.project.is_dirty)
            state = read_project_file(path)
            self.assertEqual(state["curves"]["Sıcaklık"], [(1.5, 2.5)])
            self.assertEqual(Path(state["image"]), SAMPLE_IMAGE.resolve())

    def test_broken_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.gstudio"
            for content in ("hello", "[]", "{}", json.dumps({"version": 99})):
                path.write_text(content, "utf-8")
                with self.assertRaises(ProjectError):
                    read_project_file(path)
            with self.assertRaises(ProjectError):
                read_project_file(Path(folder) / "missing.gstudio")


class MainWindowTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        settings = QSettings(str(Path(self.folder.name) / "test.ini"),
                             QSettings.Format.IniFormat)
        self.window = MainWindow(settings)
        self.window.show()
        self.window.open_image(SAMPLE_IMAGE)
        app.processEvents()

    def tearDown(self):
        self.window.project.reset()  # Nothing unsaved, so no question on close.
        self.window.close()

    def click(self, x, y):
        canvas = self.window.image_panel.canvas
        QTest.mouseClick(canvas.viewport(), Qt.MouseButton.LeftButton,
                         pos=canvas.mapFromScene(QPointF(x, y)))

    def test_clicks_follow_the_active_tool(self):
        window, project = self.window, self.window.project
        self.click(300, 300)
        self.assertFalse(project.is_dirty)  # Move tool adds nothing.
        window.select_tool("axis")
        self.click(80, 500)
        window.select_tool("curve")
        self.click(500, 300)
        self.assertEqual(len(project.axis_points), 1)
        self.assertEqual(len(project.curves["Curve 1"]), 1)
        window.select_tool("erase")
        self.click(500, 300)
        self.assertEqual(project.curves["Curve 1"], [])

    def test_new_image_clears_points(self):
        self.window.project.add_curve_point(50, 50)
        with patch.object(QMessageBox, "question",
                          return_value=QMessageBox.StandardButton.Discard):
            self.window.open_image(SAMPLE_IMAGE)
        self.assertEqual(self.window.markers.items, [])

    def test_cancel_keeps_work(self):
        self.window.project.add_curve_point(50, 50)
        with patch.object(QMessageBox, "question",
                          return_value=QMessageBox.StandardButton.Cancel):
            self.window.open_image(SAMPLE_IMAGE)
            self.assertFalse(self.window.close())
        self.assertEqual(len(self.window.project.curves["Curve 1"]), 1)

    def test_bad_image_keeps_current_project(self):
        bad = Path(self.folder.name) / "bad.png"
        bad.write_bytes(b"broken")
        with patch.object(QMessageBox, "warning") as warning:
            self.window.open_image(bad)
        warning.assert_called_once()
        self.assertEqual(self.window.project.image_path, str(SAMPLE_IMAGE))

    def test_project_round_trip(self):
        path = Path(self.folder.name) / "demo.gstudio"
        self.window.project.add_axis_point(80, 500)
        self.window._write_project(path)
        self.window.open_image(SAMPLE_IMAGE)
        self.assertEqual(self.window.project.axis_points, [])
        self.window.open_project(path)
        self.assertEqual(self.window.project.axis_points, [(80, 500)])

    def test_missing_project_image(self):
        path = Path(self.folder.name) / "demo.gstudio"
        self.window.project.save(path)
        data = json.loads(path.read_text("utf-8"))
        data["image"] = "missing.png"
        path.write_text(json.dumps(data), "utf-8")
        with patch.object(QMessageBox, "warning") as warning:
            self.window.open_project(path)
        warning.assert_called_once()


if __name__ == "__main__":
    unittest.main()
