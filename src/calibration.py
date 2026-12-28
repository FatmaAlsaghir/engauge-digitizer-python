"""Member 3: conversion between image pixels and the real values of the graph.

Three axis points with known X and Y values define an affine transform:

    U = a*x + b*y + c        V = d*x + e*y + f

(x, y) is the pixel. On a linear axis U is the real X value; on a log axis it is
log10(X). The same holds for V and Y. Because b and d may be non-zero, rotated or
skewed images also work. This module does not depend on Qt.
"""
import math

import numpy as np

LINEAR = "linear"
LOG = "log"
SCALES = (LINEAR, LOG)
MIN_ANGLE = 0.02  # Sine of the smallest accepted angle between the axes (about 1 degree)


class CalibrationError(ValueError):
    """The calibration cannot be used; the message is written for the user."""


def make_calibration(axis_points, values, x_scale=LINEAR, y_scale=LINEAR):
    """Return the dictionary for Project.set_calibration().

    axis_points: three pixel positions. values: their real (X, Y) values.
    """
    if len(axis_points) != 3 or len(values) != 3:
        raise CalibrationError("Three axis points are required.")
    pixels = np.array(axis_points, dtype=float)
    if _is_flat(pixels[1:] - pixels[0]):
        raise CalibrationError("The three axis points are on one line. "
                               "Place one of them on the other axis.")
    scaled = np.array([(_to_scale(x, x_scale), _to_scale(y, y_scale)) for x, y in values])
    for column, name in enumerate("XY"):
        if np.ptp(scaled[:, column]) == 0:
            raise CalibrationError(f"The three {name} values are the same. "
                                   "At least one must be different.")
    if _is_flat(scaled[1:] - scaled[0], scaled):
        raise CalibrationError("These values describe one line, not two axes. "
                               "Check the X and Y values.")

    # Solve [x y 1] * coefficients = [U V] for the three points at once.
    system = np.column_stack([pixels, np.ones(3)])
    coefficients = np.linalg.solve(system, scaled).T
    return {
        "pixel_to_data": coefficients.tolist(),
        "x_scale": x_scale,
        "y_scale": y_scale,
        "values": [[float(x), float(y)] for x, y in values],
    }


def pixel_to_data(calibration, x, y):
    """Real (X, Y) values of a pixel position."""
    matrix, offset, scales = _read(calibration)
    u, v = matrix @ (x, y) + offset
    return _from_scale(u, scales[0]), _from_scale(v, scales[1])


def data_to_pixel(calibration, x, y):
    """Pixel position of real (X, Y) values."""
    matrix, offset, scales = _read(calibration)
    scaled = np.array([_to_scale(x, scales[0]), _to_scale(y, scales[1])])
    px, py = np.linalg.inv(matrix) @ (scaled - offset)
    return float(px), float(py)


def reversed_axes(calibration):
    """Name the axes whose values shrink to the right (X) or upwards (Y).

    Real graphs can do this on purpose, so it deserves a warning, not an error.
    An axis that runs in the other direction is left to looks_sideways().
    """
    try:
        (a, b), (d, e) = _read(calibration)[0]
    except CalibrationError:
        return []
    names = []
    if a < 0 and abs(a) > abs(b):
        names.append("X")
    if e > 0 and abs(e) > abs(d):  # Pixel rows are counted downwards.
        names.append("Y")
    return names


def looks_sideways(calibration):
    """True if X changes mostly up and down the image, or Y mostly across it.

    This is right for an image lying on its side. In an upright one it means that
    a value was given to the wrong axis point.
    """
    try:
        (a, b), (d, e) = _read(calibration)[0]
    except CalibrationError:
        return False
    return bool(abs(b) > abs(a) or abs(d) > abs(e))


def _read(calibration):
    """Check a stored calibration, which may come from an edited project file."""
    try:
        affine = np.array(calibration["pixel_to_data"], dtype=float)
        scales = calibration.get("x_scale", LINEAR), calibration.get("y_scale", LINEAR)
    except (KeyError, TypeError, ValueError, OverflowError):
        affine, scales = None, ()
    if (affine is None or affine.shape != (2, 3) or not np.isfinite(affine).all()
            or any(scale not in SCALES for scale in scales)
            or np.linalg.matrix_rank(_unit_rows(affine[:, :2]), tol=1e-9) < 2):
        raise CalibrationError("The stored calibration is not valid. Calibrate again.")
    return affine[:, :2], affine[:, 2], scales


def _unit_rows(matrix):
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(lengths == 0, 1, lengths)


def _is_flat(edges, scaled=None):
    """True when two edge vectors are (almost) parallel, so they span no area."""
    if scaled is not None:  # X and Y may have very different units.
        edges = edges / np.ptp(scaled, axis=0)
    (ax, ay), (bx, by) = edges
    lengths = math.hypot(ax, ay) * math.hypot(bx, by)
    return lengths == 0 or abs(ax * by - ay * bx) < MIN_ANGLE * lengths


def _to_scale(value, scale):
    if not math.isfinite(value):
        raise CalibrationError("Values must be finite numbers.")
    if scale == LINEAR:
        return float(value)
    if scale != LOG:
        raise CalibrationError(f"Unknown scale: {scale}")
    if value <= 0:
        raise CalibrationError("Values on a log axis must be greater than zero.")
    return math.log10(value)


def _from_scale(value, scale):
    if scale == LINEAR:
        return float(value)
    try:
        return 10.0 ** float(value)
    except OverflowError:
        raise CalibrationError("A point is too far outside the log axis.") from None
