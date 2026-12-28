"""Member 5: editable active curve, export and Matplotlib preview."""
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QLocale, QModelIndex, Qt, Signal
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QTableView,
                               QVBoxLayout, QWidget)

from .curve_data import (converters, draw_curve, export_table, number, pair, table_text,
                         y_at_x)
from .curve_fit import find_equation
from .project import ProjectError

Role = Qt.ItemDataRole
DATA_ERRORS = (ValueError, TypeError, ArithmeticError, ProjectError)


class CurveModel(QAbstractTableModel):
    warning = Signal(str)

    def __init__(self, project):
        super().__init__()
        self.project = project
        self.column = -1
        self.descending = False
        project.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        project = self.project
        self.beginResetModel()
        self.pixels = not project.calibration
        self.labels = ("X (px)", "Y (px)") if self.pixels else ("X", "Y")
        self.error = ""
        self.inverse = None
        try:
            forward, self.inverse = converters(project)
            points = project.curves[project.active_curve]
            self.rows = [(i, pair(forward(x, y) if forward else (x, y)))
                         for i, (x, y) in enumerate(points)]
            if self.column >= 0:
                self.rows.sort(key=lambda row: row[1][self.column], reverse=self.descending)
        except DATA_ERRORS as error:
            self.rows = []
            self.error = str(error) or "Invalid coordinates."
        finally:
            self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else 2

    def headerData(self, section, orientation, role=Role.DisplayRole):
        if role == Role.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return self.labels[section]
            return section + 1

    def data(self, index, role=Role.DisplayRole):
        if not index.isValid():
            return None
        value = self.rows[index.row()][1][index.column()]
        if role == Role.DisplayRole:
            return f"{value:.10g}"
        if role in (Role.EditRole, Role.ToolTipRole):
            return str(value)
        if role == Role.TextAlignmentRole:
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and (self.pixels or self.inverse):
            flags |= Qt.ItemFlag.ItemIsEditable
        return flags

    def setData(self, index, value, role=Role.EditRole):
        if (role != Role.EditRole or not index.isValid()
                or not (self.pixels or self.inverse)):
            return False
        source, point = self.rows[index.row()]
        try:
            edited = list(point)
            edited[index.column()] = number(value)
            if tuple(edited) == point:
                return True
            pixel = pair(edited if self.pixels else self.inverse(*edited))
            self.project.edit_curve_point(source, *pixel)
        except DATA_ERRORS as error:
            self.warning.emit(str(error))
            return False
        return True

    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        self.column = column
        self.descending = order == Qt.SortOrder.DescendingOrder
        self.refresh()

    def points(self):
        return [point for _, point in self.rows]


def destination(parent, suffix):
    """Use a default extension before Qt asks whether to overwrite a file."""
    dialog = QFileDialog(parent, "Save " + suffix.upper())
    dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialog.setNameFilter(f"{suffix.upper()} (*.{suffix})")
    dialog.setDefaultSuffix(suffix)
    dialog.selectFile("curve." + suffix)
    if dialog.exec():
        path = Path(dialog.selectedFiles()[0])
        if path.suffix.lower() == "." + suffix:
            return path
        QMessageBox.warning(parent, "File type", "Use the ." + suffix + " extension.")


class DataPanel(QWidget):
    def __init__(self, project):
        super().__init__()
        self.model = CurveModel(project)
        self.table = QTableView()
        self.table.setModel(self.model)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        header.setSortIndicatorClearable(True)
        self.table.setSortingEnabled(True)
        self.table.setStyleSheet("QTableView QLineEdit { padding: 0 3px; }")

        layout = QVBoxLayout(self)
        self.title = QLabel()
        self.title.setObjectName("heading")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.title)
        layout.addWidget(self.status)
        layout.addWidget(self.table, 1)
        reader = QHBoxLayout()
        self.x_label = QLabel()
        self.x_field = QLineEdit()
        self.x_field.setPlaceholderText("e.g. 2.5")
        self.x_field.setClearButtonEnabled(True)
        self.x_label.setBuddy(self.x_field)
        reader.addWidget(self.x_label)
        reader.addWidget(self.x_field, 1)
        self.y_result = QLabel()
        self.y_result.setWordWrap(True)
        self.y_result.setTextFormat(Qt.TextFormat.PlainText)
        self.y_result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addLayout(reader)
        layout.addWidget(self.y_result)
        buttons = QHBoxLayout()
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip("Copy the table, ready to paste into a spreadsheet")
        self.csv = QPushButton("Export CSV")
        self.txt = QPushButton("Export TXT")
        self.plot = QPushButton("Redraw graph")
        self.plot.setObjectName("primary")
        self.fit = QPushButton("Find equation")
        self.fit_result = QLabel()
        self.fit_result.setWordWrap(True)
        self.fit_result.setTextFormat(Qt.TextFormat.PlainText)
        self.fit_result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.fit_result.hide()
        buttons.addWidget(self.copy_button)
        buttons.addWidget(self.csv)
        buttons.addWidget(self.txt)
        layout.addLayout(buttons)
        layout.addWidget(self.fit)
        layout.addWidget(self.fit_result)
        layout.addWidget(self.plot)
        self.copy_button.clicked.connect(self.copy_table)
        self.csv.clicked.connect(lambda: self.export("csv"))
        self.txt.clicked.connect(lambda: self.export("txt"))
        self.plot.clicked.connect(self.preview)
        self.fit.clicked.connect(self.show_equation)
        self.x_field.textChanged.connect(self.read_y)
        self.model.modelReset.connect(self.update_state)
        self.model.warning.connect(self.status.setText)
        self.update_state()

    def update_state(self):
        model = self.model
        count = model.rowCount()
        self.title.setText(f"{model.project.active_curve}  ·  {count} points")
        units = "Pixels · Y increases downwards" if model.pixels else "Calibrated X / Y"
        hint = "Double-click to edit. Click a heading to sort."
        if not count:
            hint = "Add curve points on the image."
        elif not model.pixels and not model.inverse:
            hint = "Read only. Editing requires data_to_pixel."
        self.status.setText(model.error or f"{units}\n{hint}")
        for widget in (self.copy_button, self.csv, self.txt, self.plot, self.x_field, self.fit):
            widget.setEnabled(bool(count))
        self.x_label.setText(f"Read Y at {model.labels[0]} =")
        self.read_y()
        # Never leave the equation of other points or another calibration on screen.
        if not count:
            self.fit_result.hide()
        elif not self.fit_result.isHidden():
            self.show_equation()

    def show_equation(self):
        """Name the simplest equation that follows the points of the curve."""
        model = self.model
        try:
            if model.pixels:
                raise ValueError("Calibrate the axes first. Pixels do not give a real equation.")
            fit = find_equation(model.points(), self.pixel_height())
            text = f"{fit.name}:  {fit.equation}\nBest match, R² = {fit.r_squared:.4f}"
            if fit.rounded and fit.rounded != fit.equation.replace("≈", "="):
                text += (f"\nWith round numbers:  {fit.rounded}"
                         f"\nA guess, typically {fit.rounded_error:.2g} away from the points")
        except DATA_ERRORS as error:
            text = str(error)
        self.fit_result.setText(text)
        self.fit_result.show()

    def pixel_height(self):
        """Y size of one pixel. On a log axis it is not constant, so it is not used."""
        project = self.model.project
        if project.calibration.get("y_scale") == "log":
            return 0.0
        forward, _ = converters(project)
        x, y = project.curves[project.active_curve][0]
        return abs(float(forward(x, y + 1)[1]) - float(forward(x, y)[1]))

    def read_y(self):
        """Show the curve's Y value at the typed X."""
        model = self.model
        text = self.x_field.text().strip()
        if not text or not model.rowCount():
            self.y_result.setText("Type an X value to read Y from the curve.")
            return
        scales = [model.project.calibration.get(key) == "log" for key in ("x_scale", "y_scale")]
        try:
            values = y_at_x(model.points(), number(text), *scales)
        except DATA_ERRORS as error:
            self.y_result.setText(str(error))
            return
        self.y_result.setText(f"{model.labels[1]} ≈ " + "  or  ".join(f"{y:.6g}" for y in values))

    def confirm_pixels(self):
        """Ask before pixel positions leave the program as if they were graph values."""
        if not self.model.pixels:
            return True
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self, "Not calibrated",
            "The axes are not calibrated, so these numbers are pixel positions, "
            "not graph values.\n\nContinue anyway?",
            buttons.Yes | buttons.No, buttons.No)
        return answer == buttons.Yes

    def copy_table(self):
        if not self.confirm_pixels():
            return
        points = self.model.points()
        decimal_point = QLocale.system().decimalPoint()
        QApplication.clipboard().setText(table_text(points, self.model.labels, decimal_point))
        self.report(f"Copied {len(points)} points")

    def export(self, suffix):
        if not self.confirm_pixels():
            return
        path = destination(self, suffix)
        if path:
            try:
                export_table(path, self.model.points(), self.model.labels)
                self.update_state()
                self.report(f"Saved {path.name}")
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "Export failed", str(error))

    def report(self, message):
        """Show what just happened below the line that names the units."""
        self.status.setText(self.status.text().splitlines()[0] + f"\n{message}")

    def preview(self):
        # Keep application startup independent of Matplotlib's font cache.
        try:
            from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
            from matplotlib.figure import Figure
        except ImportError as error:
            QMessageBox.warning(self, "Install requirements.txt", str(error))
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Redrawn graph")
        dialog.resize(740, 480)
        layout = QVBoxLayout(dialog)
        figure = Figure(layout="constrained")
        canvas = FigureCanvasQTAgg(figure)
        draw_curve(figure, self.model.points(), self.model.project.active_curve,
                   self.model.pixels)
        layout.addWidget(canvas)
        save = QPushButton("Save PNG")
        save.setObjectName("primary")
        layout.addWidget(save)

        def save_image():
            path = destination(dialog, "png")
            if path:
                try:
                    figure.savefig(path, dpi=180)
                    dialog.setWindowTitle(f"Saved {path.name}")
                except (OSError, ValueError) as error:
                    QMessageBox.warning(dialog, "Save failed", str(error))

        save.clicked.connect(save_image)
        dialog.exec()
        dialog.deleteLater()
