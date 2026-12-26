"""Wheel/pinch zoom math without Qt, testable independently of the hardware."""
import math

ZOOM_STEP = 1.2

def wheel_factor(pixel, angle, reverse=False, momentum=False):
    """Retain the sign, ignore zero/horizontal/momentum events, and scale smoothly.

    macOS precision trackpads can send pixel deltas even when angleDelta is zero.
    A nonempty pixel delta is authoritative; do not combine it with angle deltas.
    """
    if momentum:
        return 1.0
    px, py = pixel
    ax, ay = angle
    x, y, unit = (px, py, 80.0) if px or py else (ax, ay, 120.0)
    if not y or abs(x) > abs(y):
        return 1.0
    steps = max(-3., min(3., y / unit))
    return ZOOM_STEP ** (-steps if reverse else steps)

def bounded_zoom(current, factor, fit):
    """Return a map scale bounded relative to the fit scale.

    The image cannot be shrunk to a speck. A viewport resize can leave the
    existing scale outside bounds; never reverse the user's requested direction.
    """
    if not all(math.isfinite(x) and x > 0 for x in (current, factor, fit)):
        return current
    if factor == 1:
        return current
    lo = fit * 0.95
    hi = max(fit, min(fit * 64, 16.0))
    if factor > 1:
        return max(current, min(hi, max(lo, current * factor)))
    return min(current, max(lo, min(hi, current * factor)))

def pinch_factor(value):
    """Qt's native magnification is a relative scale delta."""
    if not math.isfinite(value) or value <= -1:
        return 1.0
    return max(.5, min(2., 1. + value))
