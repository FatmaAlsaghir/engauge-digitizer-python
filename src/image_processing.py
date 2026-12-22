"""Full-resolution BGR images. No GUI dependencies."""
from pathlib import Path
import cv2
import numpy as np


def load_image(filename):
    path = Path(filename)
    data = path.read_bytes()  # Unicode filenames also work on Windows.
    if not data or path.suffix.lower() not in {'.png', '.jpg', '.jpeg'}:
        raise ValueError('Select a non-empty PNG or JPEG image.')
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError('Cannot decode this image.')
    return image


def color_mask(image, target_bgr, tolerance=12):
    """Select a hue, including red across the circular HSV boundary."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    target = np.uint8([[target_bgr]])
    h, s, v = map(int, cv2.cvtColor(target, cv2.COLOR_BGR2HSV)[0, 0])
    if s < 35 or v < 30:
        return cv2.inRange(hsv, (0, 0, max(0,v-40)), (179, 65, min(255,v+40)))
    delta = np.abs(hsv[:,:,0].astype(np.int16) - h)
    selected = (np.minimum(delta, 180-delta) <= tolerance) & (hsv[:,:,1] >= 35) & (hsv[:,:,2] >= 30)
    return selected.astype(np.uint8) * 255


def process(image, grayscale=False, denoise=False, target=None, tolerance=12):
    result = cv2.medianBlur(image, 3) if denoise else image.copy()
    if target is not None:
        result[color_mask(result, target, tolerance) == 0] = 255
    if grayscale:
        result = cv2.cvtColor(cv2.cvtColor(result, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    return result
