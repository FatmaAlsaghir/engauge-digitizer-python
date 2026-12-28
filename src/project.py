"""Shared project data: the single place where every module reads and writes points.

All coordinates are pixels of the original image: (0, 0) is the top-left corner,
x grows to the right and y grows downwards.
"""
import copy
import json
import math
import os
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from . import calibration as conversion

AXIS_POINT_COUNT = 3  # Three known points are enough to describe both axes.
FILE_VERSION = 1


class ProjectError(Exception):
    """A problem that can be explained to the user in one sentence."""


class Project(QObject):
    changed = Signal()  # Emitted after every change so all panels can refresh.
    opened = Signal()  # A new image or project has replaced the old contents.

    def __init__(self):
        super().__init__()
        self.reset()

    def reset(self, image_path=None):
        """Start an empty project, optionally for a newly opened image."""
        self._set_state({
            "image": str(image_path) if image_path else None,
            "axis_points": [],
            "calibration": {},
            "curves": {"Curve 1": []},
            "active_curve": "Curve 1",
        })
        self.file_path = None
        self._start_history()

    # ----- Points and curves -------------------------------------------------

    def add_axis_point(self, x, y):
        if len(self.axis_points) >= AXIS_POINT_COUNT:
            raise ProjectError(f"All {AXIS_POINT_COUNT} axis points are already set. "
                               "Erase one to place it again.")
        self._remember()
        self.axis_points.append((x, y))
        self.calibration = {}  # The old calibration no longer matches the axes.
        self.changed.emit()

    def add_curve_point(self, x, y):
        if (x, y) in self.curves[self.active_curve]:
            return  # A double click should not leave two overlapping markers.
        self._remember()
        self.curves[self.active_curve].append((x, y))
        self.changed.emit()

    def replace_curve_points(self, points):
        """Apply a complete trace as one edit, preserving axes and other curves."""
        points = list(points)
        if not points or points == self.curves[self.active_curve]:
            return
        self._remember()
        self.curves[self.active_curve] = points
        self.changed.emit()

    def clear_curve(self):
        """Remove every point of the active curve as one edit. Axes stay."""
        if not self.curves[self.active_curve]:
            return
        self._remember()
        self.curves[self.active_curve] = []
        self.changed.emit()

    def remove_nearest(self, x, y, max_distance):
        """Delete the point closest to (x, y). Return False if none is near enough."""
        groups = [self.axis_points, *self.curves.values()]
        candidates = [(math.dist((x, y), point), group, index)
                      for group in groups for index, point in enumerate(group)]
        if not candidates:
            return False
        distance, group, index = min(candidates, key=lambda item: item[0])
        if distance > max_distance:
            return False
        self._remember()
        del group[index]
        if group is self.axis_points:
            self.calibration = {}
        self.changed.emit()
        return True

    def add_curve(self, name):
        name = name.strip()
        if not name:
            raise ProjectError("The curve name cannot be empty.")
        if name in self.curves:
            raise ProjectError(f'A curve named "{name}" already exists.')
        self._remember()
        self.curves[name] = []
        self.active_curve = name
        self.changed.emit()

    def select_curve(self, name):
        if name in self.curves and name != self.active_curve:
            self.active_curve = name
            self.changed.emit()

    def edit_curve_point(self, index, x, y):
        """Update one source point, keeping marker order and undo history."""
        points = self.curves[self.active_curve]
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ProjectError("Coordinates must be finite numbers.")
        if points[index] == (x, y):
            return
        self._remember()
        points[index] = (x, y)
        self.changed.emit()

    def set_calibration(self, values):
        """Store the calibration as a dictionary of plain numbers and texts."""
        self._remember()
        self.calibration = dict(values)
        self.changed.emit()

    def pixel_to_data(self, x, y):
        """Real (X, Y) values of a pixel. Only valid while calibration is set."""
        return conversion.pixel_to_data(self.calibration, x, y)

    def data_to_pixel(self, x, y):
        """Pixel position of real (X, Y) values. Only valid while calibration is set."""
        return conversion.data_to_pixel(self.calibration, x, y)

    # ----- Undo and redo -----------------------------------------------------

    @property
    def can_undo(self):
        return bool(self._undo_states)

    @property
    def can_redo(self):
        return bool(self._redo_states)

    @property
    def is_dirty(self):
        """True when there are changes that have not been saved."""
        return self._content() != self._saved_content

    def undo(self):
        if self.can_undo:
            self._redo_states.append(self._get_state())
            self._set_state(self._undo_states.pop())
            self.changed.emit()

    def redo(self):
        if self.can_redo:
            self._undo_states.append(self._get_state())
            self._set_state(self._redo_states.pop())
            self.changed.emit()

    def _remember(self):
        """Keep a copy of the current state. Called just before each change."""
        self._undo_states.append(self._get_state())
        self._redo_states.clear()

    def _start_history(self):
        self._undo_states = []
        self._redo_states = []
        self._saved_content = self._content()
        self.opened.emit()
        self.changed.emit()

    def _get_state(self):
        return copy.deepcopy({
            "image": self.image_path,
            "axis_points": self.axis_points,
            "calibration": self.calibration,
            "curves": self.curves,
            "active_curve": self.active_curve,
        })

    def _content(self):
        """State without the selected curve: selecting is not an unsaved change."""
        state = self._get_state()
        del state["active_curve"]
        return state

    def _set_state(self, state):
        self.image_path = state["image"]
        self.axis_points = state["axis_points"]
        self.calibration = state["calibration"]
        self.curves = state["curves"]
        self.active_curve = state["active_curve"]

    # ----- Saving and opening ------------------------------------------------

    def save(self, path):
        path = Path(path).resolve()
        data = self._get_state()
        data["version"] = FILE_VERSION
        data["image"] = _relative_path(self.image_path, path.parent)
        # Write to a temporary file first: a failed save never damages the old file.
        temporary = path.with_name(path.name + ".tmp")
        try:
            temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")
            temporary.replace(path)
        except (OSError, TypeError, ValueError) as error:
            raise ProjectError(f"The project could not be saved: {error}") from error
        self.file_path = path
        self._saved_content = self._content()
        self.changed.emit()

    def restore(self, state, file_path):
        """Replace the contents with a state returned by read_project_file()."""
        self._set_state(state)
        self.file_path = Path(file_path).resolve()
        self._start_history()


def read_project_file(path):
    """Read and check a project file completely before anything is replaced."""
    path = Path(path).resolve()
    try:
        data = json.loads(path.read_text("utf-8"))
        if data["version"] != FILE_VERSION:
            raise ValueError("unsupported version")
        state = {
            "image": str((path.parent / data["image"]).resolve()),
            "axis_points": _read_points(data["axis_points"]),
            "calibration": dict(data["calibration"]),
            "curves": {str(name): _read_points(points)
                       for name, points in data["curves"].items()},
            "active_curve": data["active_curve"],
        }
        if state["active_curve"] not in state["curves"]:
            raise ValueError("unknown active curve")
        if len(state["axis_points"]) > AXIS_POINT_COUNT:
            raise ValueError("too many axis points")
    except OSError as error:
        raise ProjectError(f"The project could not be opened: {error}") from error
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ProjectError("This is not a valid project file.") from error
    return state


def _read_points(items):
    points = [(float(x), float(y)) for x, y in items]
    if not all(math.isfinite(value) for point in points for value in point):
        raise ValueError("invalid coordinate")
    return points


def _relative_path(image_path, folder):
    """A relative image path lets the team share a project folder between computers."""
    try:
        return Path(os.path.relpath(image_path, folder)).as_posix()
    except ValueError:  # On Windows the image may be on another drive.
        return str(image_path)
