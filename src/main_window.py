"""Main window: connects the image panel, the tools, the side panels and the project."""
import logging
from pathlib import Path

import cv2
from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QKeySequence, QPalette
from PySide6.QtWidgets import (QApplication, QFileDialog, QGraphicsView, QInputDialog,
                               QMainWindow, QMessageBox, QSplitter, QTabWidget)

from .calibration_panel import CalibrationPanel
from .data_panel import DataPanel
from .image_viewer import ImagePanel
from .markers import MarkerLayer
from .overview_panel import OverviewPanel
from .point_extraction import trace_curve
from .project import Project, ProjectError, read_project_file
from .theme import DARK, LIGHT, style_sheet

APP_NAME = "Graph Studio"
SAMPLE_IMAGE = Path(__file__).parents[1] / "assets" / "member2_sample.png"
IMAGE_TYPES = (".png", ".jpg", ".jpeg")
IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.PNG *.JPG *.JPEG)"
PROJECT_TYPE = ".gstudio"
PROJECT_FILTER = f"Graph Studio project (*{PROJECT_TYPE})"
ERASE_DISTANCE = 12  # Screen pixels
# What opening an image can raise. OpenCV has its own error type.
IMAGE_ERRORS = (OSError, ValueError, RuntimeError, cv2.error)

# Tool name -> (button text, shortcut, hint for the status bar)
TOOLS = {
    "pan": ("Move", "1", "Drag to move the image, scroll to zoom."),
    "axis": ("Axis points", "2", "Click three known points on the axes."),
    "curve": ("Curve points", "3", "Click along the curve to add points."),
    "erase": ("Erase", "4", "Click a point to delete it."),
    "trace": ("Auto trace", "5", "Click a solid curve away from axes and crossings."),
}


class GraphPanel(ImagePanel):
    """Image panel whose Open button asks the main window to open the file."""
    open_requested = Signal()

    def choose(self):
        self.open_requested.emit()


class MainWindow(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings or QSettings()
        self.project = Project()
        self.tool = "pan"

        self.image_panel = GraphPanel()
        self.markers = MarkerLayer(self.image_panel.canvas.scene())
        self.side_tabs = QTabWidget()

        self._build_layout()
        self._build_actions()
        self._connect_signals()
        self._add_side_panels()

        self.set_dark_mode(self.settings.value("dark_mode", False, type=bool))
        self.select_tool("pan")
        self.refresh()

    # ----- Building the window -----------------------------------------------

    def _build_layout(self):
        self.resize(1280, 780)
        self.setMinimumSize(900, 600)
        self.setAcceptDrops(True)
        # Let the window, not the canvas, receive files dropped on the image.
        self.image_panel.canvas.setAcceptDrops(False)
        self.side_tabs.setMinimumWidth(300)

        splitter = QSplitter()
        splitter.addWidget(self.image_panel)
        splitter.addWidget(self.side_tabs)
        splitter.setStretchFactor(0, 1)  # The image gets the extra space.
        splitter.setChildrenCollapsible(False)
        splitter.setSizes([940, 340])
        self.setCentralWidget(splitter)

    def _build_actions(self):
        file_menu = self.menuBar().addMenu("&File")
        self._action(file_menu, "Open image…", self.choose_image, QKeySequence.StandardKey.Open)
        self._action(file_menu, "Open sample image", lambda: self.open_image(SAMPLE_IMAGE))
        file_menu.addSeparator()
        self._action(file_menu, "Open project…", self.choose_project, "Ctrl+Shift+O")
        self.save_action = self._action(file_menu, "Save project", self.save_project,
                                        QKeySequence.StandardKey.Save)
        self.save_as_action = self._action(file_menu, "Save project as…",
                                           self.save_project_as, "Ctrl+Shift+S")
        file_menu.addSeparator()
        self._action(file_menu, "Exit", self.close, "Ctrl+Q")

        edit_menu = self.menuBar().addMenu("&Edit")
        self.undo_action = self._action(edit_menu, "Undo", self.project.undo,
                                        QKeySequence.StandardKey.Undo)
        self.redo_action = self._action(edit_menu, "Redo", self.project.redo, "Ctrl+Y")
        edit_menu.addSeparator()
        self.clear_action = self._action(edit_menu, "Clear curve", self.project.clear_curve)
        self.clear_action.setIconText("Clear")  # Short, so the toolbar fits small windows.
        self.clear_action.setToolTip("Remove all points of the active curve (Ctrl+Z undoes it)")

        tool_menu = self.menuBar().addMenu("&Tools")
        view_menu = self.menuBar().addMenu("&View")
        self._action(view_menu, "Fit image", self.image_panel.canvas.fit, "Ctrl+0")
        self.dark_action = self._action(view_menu, "Dark mode", self.set_dark_mode, "Ctrl+D")
        self.dark_action.setCheckable(True)

        help_menu = self.menuBar().addMenu("&Help")
        self._action(help_menu, "About", self.show_about)

        toolbar = self.addToolBar("Tools")
        toolbar.setMovable(False)
        toolbar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)

        # An exclusive group guarantees that exactly one tool is active.
        self.tool_group = QActionGroup(self)
        self.tool_actions = {}
        for name, (text, shortcut, hint) in TOOLS.items():
            action = self._action(tool_menu, text,
                                  lambda checked=False, name=name: self.select_tool(name),
                                  shortcut)
            action.setCheckable(True)
            action.setToolTip(f"{hint} ({shortcut})")
            self.tool_group.addAction(action)
            self.tool_actions[name] = action
            toolbar.addAction(action)
        toolbar.addSeparator()
        toolbar.addActions([self.undo_action, self.redo_action, self.clear_action,
                            self.save_action])

    def _action(self, menu, text, callback, shortcut=None):
        action = QAction(text, self)
        action.triggered.connect(callback)
        if shortcut:
            action.setShortcut(shortcut)
        menu.addAction(action)
        return action

    def _connect_signals(self):
        self.image_panel.open_requested.connect(self.choose_image)
        self.image_panel.image_loaded.connect(lambda image: self.markers.forget())
        self.image_panel.point_clicked.connect(self.handle_click)
        self.project.changed.connect(self.refresh)

    def _add_side_panels(self):
        """Teammates add their panels here with one line each, for example:

        self.side_tabs.addTab(CalibrationPanel(self.project), "Calibration")
        """
        overview = OverviewPanel(self.project)
        overview.new_curve_requested.connect(self.create_curve)
        self.side_tabs.addTab(overview, "Overview")
        self.side_tabs.addTab(CalibrationPanel(self.project), "Calibration")
        self.side_tabs.addTab(DataPanel(self.project), "Data")

    # ----- Tools and points --------------------------------------------------

    def select_tool(self, name):
        self.tool = name
        self.tool_actions[name].setChecked(True)
        canvas = self.image_panel.canvas
        if name == "pan":
            canvas.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        else:
            canvas.setDragMode(QGraphicsView.DragMode.NoDrag)
            canvas.viewport().setCursor(Qt.CursorShape.CrossCursor)
        self.statusBar().showMessage(TOOLS[name][2])

    def handle_click(self, x, y):
        """Send a click on the image to the active tool."""
        try:
            if self.tool == "axis":
                self.project.add_axis_point(x, y)
            elif self.tool == "curve":
                self.project.add_curve_point(x, y)
            elif self.tool == "trace":
                self.trace_at(x, y)
            elif self.tool == "erase":
                zoom = self.image_panel.canvas.transform().m11()
                if not self.project.remove_nearest(x, y, ERASE_DISTANCE / zoom):
                    self.statusBar().showMessage("There is no point here.", 3000)
        except ProjectError as error:
            self.statusBar().showMessage(str(error), 5000)

    def trace_at(self, x, y):
        try:
            points = trace_curve(self.image_panel.current, x, y)
        except ValueError as error:
            self.statusBar().showMessage(str(error), 5000)
            return
        except cv2.error as error:
            self.show_error(error)
            return

        name = self.project.active_curve
        previous = self.project.curves[name]
        if previous and previous != points:
            buttons = QMessageBox.StandardButton
            answer = QMessageBox.question(
                self, "Auto trace",
                f'Replace {len(previous)} points on "{name}" with {len(points)} traced points?',
                buttons.Yes | buttons.No, buttons.No)
            if answer != buttons.Yes:
                return
        self.project.replace_curve_points(points)
        self.statusBar().showMessage(f"{len(points)} points on {name}. Undo with Ctrl+Z.", 5000)

    def create_curve(self):
        name, accepted = QInputDialog.getText(self, "New curve", "Curve name:")
        if accepted:
            try:
                self.project.add_curve(name)
            except ProjectError as error:
                self.show_error(error)

    def refresh(self):
        """Update everything that depends on the project after a change."""
        project = self.project
        self.markers.draw(project)
        has_image = project.image_path is not None
        self.save_action.setEnabled(has_image)
        self.save_as_action.setEnabled(has_image)
        self.undo_action.setEnabled(project.can_undo)
        self.redo_action.setEnabled(project.can_redo)
        self.clear_action.setEnabled(bool(project.curves[project.active_curve]))

        name = project.file_path or project.image_path
        title = f"{Path(name).name}[*] - {APP_NAME}" if name else f"{APP_NAME}[*]"
        self.setWindowTitle(title)  # Qt shows [*] as a star for unsaved changes.
        self.setWindowModified(project.is_dirty)

    # ----- Opening and saving ------------------------------------------------

    def choose_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open graph image", "", IMAGE_FILTER)
        if path:
            self.open_image(path)

    def open_image(self, path):
        if not self.confirm_unsaved_changes():
            return
        try:
            self.image_panel.load(path)
        except IMAGE_ERRORS as error:
            self.show_error(error)
            return
        self.project.reset(path)

    def choose_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open project", "", PROJECT_FILTER)
        if path:
            self.open_project(path)

    def open_project(self, path):
        if not self.confirm_unsaved_changes():
            return
        try:
            state = read_project_file(path)
            self.image_panel.load(state["image"])
        except FileNotFoundError:
            self.show_error(f"The image of this project was not found:\n{state['image']}")
            return
        except (ProjectError, *IMAGE_ERRORS) as error:
            self.show_error(error)
            return
        self.project.restore(state, path)

    def save_project(self):
        """Save to the current file. Return True only when the file was written."""
        if self.project.file_path is None:
            return self.save_project_as()
        return self._write_project(self.project.file_path)

    def save_project_as(self):
        start = self.project.file_path or Path(self.project.image_path).with_suffix(PROJECT_TYPE)
        path, _ = QFileDialog.getSaveFileName(self, "Save project", str(start), PROJECT_FILTER)
        return self._write_project(path) if path else False

    def _write_project(self, path):
        try:
            self.project.save(path)
        except ProjectError as error:
            self.show_error(error)
            return False
        self.statusBar().showMessage("Project saved.", 3000)
        return True

    def confirm_unsaved_changes(self):
        """Return True when it is safe to replace or close the current project."""
        if not self.project.is_dirty:
            return True
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self, APP_NAME, "Do you want to save your changes?",
            buttons.Save | buttons.Discard | buttons.Cancel, buttons.Save)
        if answer == buttons.Save:
            return self.save_project()
        return answer == buttons.Discard

    # ----- Appearance and messages -------------------------------------------

    def set_dark_mode(self, enabled):
        colors = DARK if enabled else LIGHT
        QApplication.setStyle("Fusion")
        # The palette colours the native parts that the style sheet does not cover.
        QApplication.setPalette(QPalette(QColor(colors["surface"]), QColor(colors["window"])))
        QApplication.instance().setStyleSheet(style_sheet(colors))
        self.image_panel.canvas.setBackgroundBrush(QColor(colors["canvas"]))
        self.dark_action.setChecked(enabled)
        self.settings.setValue("dark_mode", enabled)

    def show_error(self, error):
        logging.warning("%s", error)
        if isinstance(error, cv2.error):  # OpenCV's own text means nothing to a user.
            error = "The image could not be processed. It may be too large or damaged."
        QMessageBox.warning(self, APP_NAME, str(error))

    def show_about(self):
        QMessageBox.about(self, f"About {APP_NAME}",
                          f"{APP_NAME}\n\nTurns graph images into numbers.\n"
                          "Inspired by Engauge Digitizer. Written in Python with PySide6.")

    # ----- Window events (called by Qt) --------------------------------------

    def dragEnterEvent(self, event):
        if self._dropped_file(event):
            event.acceptProposedAction()

    def dropEvent(self, event):
        path = self._dropped_file(event)
        if path.suffix.lower() == PROJECT_TYPE:
            self.open_project(path)
        else:
            self.open_image(path)

    def _dropped_file(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            path = Path(urls[0].toLocalFile())
            if path.suffix.lower() in (*IMAGE_TYPES, PROJECT_TYPE):
                return path
        return None

    def closeEvent(self, event):
        if self.confirm_unsaved_changes():
            event.accept()
        else:
            event.ignore()
