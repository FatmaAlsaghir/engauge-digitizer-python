"""Member 3: side panel where the real values of the axis points are entered."""
import math

from PySide6.QtWidgets import (QComboBox, QGridLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from .calibration import (SCALES, CalibrationError, looks_sideways, make_calibration,
                          reversed_axes)
from .project import AXIS_POINT_COUNT


def read_number(text):
    """Accept 2.5 and 2,5. Never accept nan or infinity."""
    try:
        value = float(text.strip().replace(",", "."))
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise CalibrationError(f'"{text.strip()}" is not a number. Use e.g. 2.5 or 2,5.')
    return value


class CalibrationPanel(QWidget):
    def __init__(self, project):
        super().__init__()
        self.project = project
        # Typed texts belong to a pixel position, not to a row: erasing A1 turns
        # A2 into A1, and its values must move with it.
        self.texts = {}
        self.shown_calibration = {}
        self.used = None  # Values and scales of the calibration in use

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        self._label(layout, "heading").setText("Axis values")
        self._label(layout, "muted").setText(
            "Mark three points with the Axis points tool, e.g. the origin and one "
            "point on each axis. Then enter the X and Y value of each point.")

        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        for column, name in enumerate("XY", start=1):
            grid.addWidget(QLabel(name), 0, column)
        self.fields = []  # One [X field, Y field] pair for each axis point
        for row in range(AXIS_POINT_COUNT):
            grid.addWidget(QLabel(f"A{row + 1}"), row + 1, 0)
            pair = []
            for column, name in enumerate("XY"):
                field = QLineEdit()
                field.setMinimumWidth(60)
                field.setAccessibleName(f"{name} value of point A{row + 1}")
                field.textEdited.connect(lambda text, row=row: self._store_texts(row))
                field.returnPressed.connect(self.apply)
                grid.addWidget(field, row + 1, column + 1)
                pair.append(field)
            self.fields.append(pair)
        grid.addWidget(QLabel("Scale"), AXIS_POINT_COUNT + 1, 0)
        self.scale_boxes = []
        for column, name in enumerate("XY", start=1):
            box = QComboBox()
            box.addItems(SCALES)
            box.setAccessibleName(f"{name} axis scale")
            box.activated.connect(lambda index: self.update_status())
            grid.addWidget(box, AXIS_POINT_COUNT + 1, column)
            self.scale_boxes.append(box)
        layout.addLayout(grid)

        self.apply_button = QPushButton("Calibrate")
        self.apply_button.setObjectName("primary")
        self.apply_button.clicked.connect(self.apply)
        layout.addWidget(self.apply_button)
        self.status = self._label(layout)
        layout.addStretch()

        project.opened.connect(self.clear_form)
        project.changed.connect(self.refresh)
        self.refresh()

    def _label(self, layout, name=""):
        label = QLabel()
        label.setObjectName(name)
        label.setWordWrap(True)
        layout.addWidget(label)
        return label

    # ----- Project -> panel --------------------------------------------------

    def clear_form(self):
        """A new image or project starts with empty fields and linear scales."""
        self.texts = {}
        self.shown_calibration = {}
        for box in self.scale_boxes:
            box.setCurrentText(SCALES[0])

    def refresh(self):
        """Show the project. Values that were typed but not applied are kept."""
        project = self.project
        if project.calibration != self.shown_calibration:
            self.shown_calibration = dict(project.calibration)
            if project.calibration:
                self._load_calibration()

        for row, pair in enumerate(self.fields):
            exists = row < len(project.axis_points)
            texts = self.texts.get(project.axis_points[row], ("", "")) if exists else ("", "")
            for field, text in zip(pair, texts):
                field.setEnabled(exists)
                field.setPlaceholderText("value" if exists else "")
                if field.text() != text:  # Keeps the cursor in place while typing.
                    field.setText(text)
        self.apply_button.setEnabled(len(project.axis_points) == AXIS_POINT_COUNT)
        self.update_status()

    def _load_calibration(self):
        """Fill the form from a calibration that was applied, opened, undone or redone."""
        project = self.project
        self.used = None
        try:
            values = [project.pixel_to_data(*point) for point in project.axis_points]
            # Calibrations of other modules have no "values"; hide rounding noise there.
            digits = 15 if "values" in project.calibration else 6
            values = project.calibration.get("values", values)
            texts = [(f"{float(x):.{digits}g}", f"{float(y):.{digits}g}") for x, y in values]
        except (CalibrationError, TypeError, ValueError):
            return  # update_status() reports the problem.
        self.texts.update(zip(project.axis_points, texts))
        for box, key in zip(self.scale_boxes, ("x_scale", "y_scale")):
            box.setCurrentText(project.calibration.get(key, SCALES[0]))
        self.used = [[read_number(text) for text in pair] for pair in texts], self._scales()

    def update_status(self):
        project = self.project
        missing = AXIS_POINT_COUNT - len(project.axis_points)
        if project.calibration:
            if self.used is None:
                text = "The stored calibration is not valid. Calibrate again."
            elif self._form_is_used():
                text = "✓   Calibrated. Points are converted to real values."
                for name in reversed_axes(project.calibration):
                    direction = "to the right" if name == "X" else "upwards"
                    text += (f"\n⚠   {name} values decrease {direction}. "
                             "Check them if this is not intended.")
                if looks_sideways(project.calibration):
                    text += ("\n⚠   The axes look turned on their side. Check that each "
                             "value belongs to its point, unless the image is rotated.")
            else:
                text = "Values changed. Press Calibrate to use them."
        elif missing > 0:
            text = f"Axis points still to mark: {missing}"
        else:
            text = "Enter the values, then press Calibrate."
        self.status.setText(text)

    def _form_is_used(self):
        """True when the form still shows the calibration that is in use."""
        try:
            return (self._read_values(), self._scales()) == self.used
        except CalibrationError:
            return False

    # ----- Panel -> project --------------------------------------------------

    def _store_texts(self, row):
        point = self.project.axis_points[row]
        self.texts[point] = tuple(field.text() for field in self.fields[row])
        self.update_status()

    def _scales(self):
        return [box.currentText() for box in self.scale_boxes]

    def _read_values(self):
        values = []
        for row, pair in enumerate(self.fields[:len(self.project.axis_points)], start=1):
            for name, field in zip("XY", pair):
                if not field.text().strip():
                    raise CalibrationError(f"Enter the {name} value of A{row}.")
            values.append([read_number(field.text()) for field in pair])
        return values

    def apply(self):
        try:
            calibration = make_calibration(self.project.axis_points, self._read_values(),
                                           *self._scales())
        except CalibrationError as error:
            self.status.setText(str(error))
            return
        if calibration != self.project.calibration:
            self.project.set_calibration(calibration)
