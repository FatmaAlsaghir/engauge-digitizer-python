"""Coordinate boundary between the pixel project and the data table."""
import csv
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np


def number(value):
    """Accept a decimal point or decimal comma, never NaN or infinity."""
    try:
        result = float(str(value).strip().replace(",", "."))
    except (ValueError, OverflowError):
        raise ValueError("Enter a number, e.g. 2.5 or 2,5.") from None
    if not math.isfinite(result):
        raise ValueError("Coordinates must be finite numbers.")
    return result


def pair(point):
    x, y = point
    return number(x), number(y)


def converters(project):
    """Return forward and inverse functions. Pixels are explicit until calibrated."""
    if not project.calibration:
        return None, None
    forward = getattr(project, "pixel_to_data", None)
    if callable(forward):
        inverse = getattr(project, "data_to_pixel", None)
        return forward, inverse if callable(inverse) else None

    # Serializable linear contract: two rows of [x coefficient, y coefficient, bias].
    # Only consume supplied coefficients. Axis reference selection belongs to member 3.
    try:
        affine = np.asarray(project.calibration["pixel_to_data"], dtype=float)
        if affine.shape != (2, 3) or not np.isfinite(affine).all():
            raise ValueError
        matrix, offset = affine[:, :2], affine[:, 2]
        inverse = np.linalg.inv(matrix)
    except (KeyError, ValueError, TypeError, OverflowError, np.linalg.LinAlgError):
        raise ValueError("Check calibration. A valid pixel-to-data transform is required.") from None

    def to_data(x, y):
        return matrix @ (x, y) + offset

    def to_pixel(x, y):
        return inverse @ (np.array([x, y]) - offset)

    return to_data, to_pixel


def y_at_x(rows, x, log_x=False, log_y=False):
    """Return the Y values at x, read from straight lines between neighbouring points.

    Points are joined left to right, as in draw_curves. On log axes the lines are
    straight in the image, so the logarithms are interpolated. Several values are
    returned only when several points share exactly this X. Never extrapolates.
    """
    rows = sorted(rows, key=lambda point: point[0])
    if not rows:
        raise ValueError("There are no points on this curve.")
    low, high = rows[0][0], rows[-1][0]
    # The table shows 10 digits, so a copied end value may lie just outside.
    margin = 1e-9 * max(abs(low), abs(high))
    if not low - margin <= x <= high + margin:
        raise ValueError(f"Outside the curve. It covers {low:.6g} to {high:.6g}.")
    x = min(max(x, low), high)
    exact = [point[1] for point in rows if point[0] == x]
    if exact:
        return list(dict.fromkeys(exact))
    right = next(i for i, point in enumerate(rows) if point[0] > x)
    (x1, y1), (x2, y2) = rows[right - 1], rows[right]
    if log_x:
        x, x1, x2 = math.log10(x), math.log10(x1), math.log10(x2)
    share = (x - x1) / (x2 - x1)
    if log_y:
        return [10 ** (math.log10(y1) + share * (math.log10(y2) - math.log10(y1)))]
    return [y1 + share * (y2 - y1)]


def export_table(path, rows, labels):
    """Write full precision in view order, replacing the target only on success.

    A row is (x, y), or (curve name, x, y) when the file holds several curves.
    """
    path = Path(path)
    delimiter = {".csv": ",", ".txt": "\t"}.get(path.suffix.lower())
    if delimiter is None or not rows:
        raise ValueError("Select CSV or TXT and at least one point.")
    stream = NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            writer = csv.writer(stream, delimiter=delimiter)
            writer.writerow(labels)
            writer.writerows((*row[:-2], *pair(row[-2:])) for row in rows)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def table_text(rows, labels, decimal_point="."):
    """Tab separated text in view order, ready to paste into a spreadsheet."""
    lines = ["\t".join(labels)]
    lines += ["\t".join(str(value).replace(".", decimal_point) for value in pair(point))
              for point in rows]
    return "\n".join(lines)


def draw_curves(figure, curves, colors, pixels=False):
    """Draw {name: points} on one graph, each curve left to right whatever the table sort.

    One curve is named in the title, several curves in a legend.
    """
    if not curves or not all(curves.values()):
        raise ValueError("There are no points to draw.")
    axes = figure.subplots()
    lines = []
    for name, rows in curves.items():
        x, y = zip(*sorted(rows, key=lambda point: point[0]))
        lines += axes.plot(x, y, color=colors[name], marker="o", markersize=4, linewidth=1.7)
    if len(curves) == 1:
        axes.set_title(*curves, parse_math=False)
    else:
        # Names are set afterwards: Matplotlib gives "_" and "$" in labels a special meaning.
        legend = axes.legend(lines, ["curve"] * len(lines))
        for text, name in zip(legend.get_texts(), curves):
            text.set_parse_math(False)
            text.set_text(name)
    axes.set_xlabel("X (px)" if pixels else "X")
    axes.set_ylabel("Y (px)" if pixels else "Y")
    if pixels:
        axes.invert_yaxis()
    axes.grid(True, alpha=0.25)
    return axes
