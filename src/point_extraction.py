"""Trace one clicked, solid y(x) curve in original image pixels."""
import cv2
import numpy as np

from .image_processing import color_mask


def _curve_mask(image, x, y):
    """Keep the clicked ink, suppress straight axes, grid lines and specks."""
    height, width = image.shape[:2]
    color = image[y, x]
    mask = color_mask(image, color, tolerance=10)
    # Hue alone can also match pale grid lines or much darker axis labels.
    delta = cv2.absdiff(image, tuple(map(int, color)))
    mask[delta.max(axis=2) > 85] = 0
    if cv2.countNonZero(mask) > mask.size * 0.30:
        raise ValueError("Background selected. Zoom in and click on the curve.")

    def straight_lines(w, h):
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (w, h))
        return cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

    vertical = straight_lines(1, max(15, height // 4))
    horizontal = straight_lines(max(25, width // 3), 1)
    # A colored horizontal series can be genuine. Remove long horizontal
    # strokes for neutral ink or when they meet a same-color vertical axis.
    if int(color.max()) - int(color.min()) < 35 or np.any(vertical & horizontal):
        mask[horizontal != 0] = 0
    mask[vertical != 0] = 0
    if not mask[y, x]:
        raise ValueError("Click on the curve away from axes and grid lines.")

    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    keep = stats[:, cv2.CC_STAT_WIDTH] >= 4
    keep[0] = False
    if not keep[labels[y, x]]:
        raise ValueError("No continuous curve here. Try another point.")
    return keep[labels]


def _follow(mask, x, y, direction):
    """Follow the nearest continuous run in each column, skipping small gaps."""
    last_x = x
    stop = mask.shape[1] if direction == 1 else -1
    for column in range(x, stop, direction):
        distance = abs(column - last_x)
        if distance > 16:
            break
        rows = np.flatnonzero(mask[:, column])
        if not rows.size:
            continue
        runs = np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1)
        centers = [(int(run[0]) + int(run[-1])) / 2 for run in runs]
        center = min(centers, key=lambda row: abs(row - y))
        if distance == 0 or abs(center - y) <= 4 * distance + 2:
            last_x, y = column, center
            yield column, y


def trace_curve(image, x, y):
    """Return ordered (x, y) pixel centers. Never modify the input image."""
    if image is None or not (0 <= x < image.shape[1] and 0 <= y < image.shape[0]):
        raise ValueError("Click inside a graph image.")
    x, y = int(x), int(y)
    mask = _curve_mask(image, x, y)
    left = list(_follow(mask, x, y, -1))
    right = list(_follow(mask, x, y, 1))
    path = left[:0:-1] + right  # Both searches include the clicked column.
    if len(path) < max(12, image.shape[1] // 15):
        raise ValueError("Trace too short. Click on a solid curve or use Curve points.")

    # Keep individual markers editable and limit scene redraws on large scans.
    step = max(2, round(image.shape[1] / 80))
    points = [path[0]]
    for point in path[1:]:
        if point[0] - points[-1][0] >= step:
            points.append(point)
    if path[-1][0] - points[-1][0] >= step / 2:
        points.append(path[-1])
    else:
        points[-1] = path[-1]
    # Qt places pixel (0, 0) in the square from (0, 0) to (1, 1).
    return [(px + 0.5, py + 0.5) for px, py in points]
