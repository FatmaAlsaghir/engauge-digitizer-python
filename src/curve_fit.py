"""Find the simple equation that best describes the points of a curve. No GUI."""
from typing import NamedTuple

import numpy as np

POWERS = {0: "", 1: "x", 2: "x²", 3: "x³"}
KINDS = "line, parabola, cubic, exponential, logarithm"


class Fit(NamedTuple):
    name: str
    equation: str
    r_squared: float
    rounded: str = ""          # Same kind with whole or half numbers, if it also fits.
    rounded_error: float = 0.0  # Typical Y difference between it and the points.


class _Candidate(NamedTuple):
    name: str
    coefficients: tuple
    predict: object  # (coefficients, x) -> y
    write: object    # (coefficients, digits, smallest visible y, x) -> text
    error: float


def _polynomial(c, x):
    return sum(value * x ** power for power, value in enumerate(c))


def _join(terms):
    text = ""
    for value, digits, suffix in terms:
        size = f"{abs(value):.{digits}g}"
        if size == "1" and suffix:
            size = ""
        sign = "-" if value < 0 else "+"
        text += f" {sign} {size}{suffix}" if text else f"{'-' if value < 0 else ''}{size}{suffix}"
    return "y ≈ " + (text or "0")


def _write_polynomial(c, digits, smallest, x):
    reach = np.abs(x).max()
    return _join([(c[power], digits, POWERS[power]) for power in range(len(c) - 1, -1, -1)
                  if abs(c[power]) * reach ** power > smallest])


def _write_exponential(c, digits, smallest, x):
    return _join([(c[0], digits, f"·e^({c[1]:.{digits}g}x)")])


def _write_logarithm(c, digits, smallest, x):
    terms = [(c[1], digits, "·ln(x)")]
    if abs(c[0]) > smallest:
        terms.append((c[0], digits, ""))
    return _join(terms)


def _fit_exponential(x, y):
    """Search the growth rate; the best factor for each rate follows directly."""
    middle, span = (x.min() + x.max()) / 2, np.ptp(x)
    low, high = -40.0, 40.0
    for _ in range(8):
        rates = np.linspace(low, high, 401)
        curves = np.exp(np.outer(rates / span, x - middle))
        factors = curves @ y / (curves ** 2).sum(axis=1)
        best = int(((factors[:, None] * curves - y) ** 2).sum(axis=1).argmin())
        step = rates[1] - rates[0]
        low, high = rates[best] - step, rates[best] + step
    rate = rates[best] / span
    return factors[best] * np.exp(-rate * middle), rate


def _candidates(x, y):
    different = len(np.unique(x))

    def make(name, coefficients, predict, write):
        coefficients = tuple(map(float, coefficients))
        error = float(np.sqrt(np.mean((predict(coefficients, x) - y) ** 2)))
        return _Candidate(name, coefficients, predict, write, error)

    with np.errstate(all="ignore"):
        for name, degree in (("Line", 1), ("Parabola", 2), ("Cubic", 3)):
            if different >= degree + 3:  # Two points more than coefficients.
                fit = np.polynomial.Polynomial.fit(x, y, degree).convert()
                c = np.zeros(degree + 1)
                c[:len(fit.coef)] = fit.coef
                yield make(name, c, _polynomial, _write_polynomial)
        yield make("Exponential", _fit_exponential(x, y),
                   lambda c, x: c[0] * np.exp(c[1] * x), _write_exponential)
        if x.min() > 0:
            slope, offset = np.polyfit(np.log(x), y, 1)
            yield make("Logarithm", (offset, slope),
                       lambda c, x: c[0] + c[1] * np.log(x), _write_logarithm)


def _round_numbers(chosen, x, y, limit, visible):
    """Try whole, then half numbers. A plausible guess, not a measurement."""
    for step in (1, 0.5):
        numbers = tuple(round(value / step) * step for value in chosen.coefficients)
        with np.errstate(all="ignore"):
            error = float(np.sqrt(np.mean((chosen.predict(numbers, x) - y) ** 2)))
        if error <= limit:
            return chosen.write(numbers, 15, visible, x).replace("≈", "="), error
    return "", 0.0


def find_equation(rows, pixel_height=0.0):
    """Return the simplest Fit that follows the points, or raise ValueError.

    pixel_height is the Y size of one image pixel. Differences of about a pixel
    are reading noise, so they never justify a more complicated equation.
    """
    if len({point[0] for point in rows}) < 4:
        raise ValueError("At least 4 points with different X values are needed.")
    x, y = np.array(rows, dtype=float).T
    height = float(np.ptp(y))
    rounding = 1e-12 * float(np.abs(y).max())  # Limits of floating point numbers.
    found = [c for c in _candidates(x, y) if np.isfinite(c.error)]
    best = min(c.error for c in found)
    limit = max(0.02 * height, pixel_height, rounding)
    if best > limit:
        raise ValueError(f"No simple equation fits this curve. Tried: {KINDS}.")

    # A more flexible curve is always slightly closer. Use it only if the
    # simpler ones are clearly worse than both reading noise and the best one.
    enough = max(2 * best, 0.003 * height, pixel_height, rounding)
    chosen = min((c for c in found if c.error <= enough),
                 key=lambda c: (len(c.coefficients), c.name != "Line", c.error))

    # Show few digits, but enough that the printed equation gives the same curve.
    visible = max(0.0005 * height, rounding)
    exact = chosen.predict(chosen.coefficients, x)
    for digits in range(4, 16):
        rounded = tuple(float(f"{value:.{digits}g}") for value in chosen.coefficients)
        if np.abs(chosen.predict(rounded, x) - exact).max() <= 4 * visible:
            break
    variance = float(np.sum((y - y.mean()) ** 2))
    r_squared = 1 - len(y) * chosen.error ** 2 / variance if variance else 1.0
    return Fit(chosen.name, chosen.write(chosen.coefficients, digits, visible, x), r_squared,
               *_round_numbers(chosen, x, y, limit, visible))
