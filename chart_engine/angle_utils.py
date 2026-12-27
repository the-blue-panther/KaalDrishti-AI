"""Numerically stable angular normalization and equal-partition helpers."""
import math


def normalize_deg(lon: float) -> float:
    """Normalize a finite angle into the half-open interval [0, 360)."""
    value = float(lon)
    if not math.isfinite(value):
        raise ValueError("longitude must be finite")
    value %= 360.0
    if value >= 360.0 or value < 0.0:
        value = 0.0
    return value


def partition_index(value: float, total_span: float, divisions: int, wrap: bool = False) -> int:
    """Return a half-open equal-partition index using rational scaling."""
    x = float(value)
    span = float(total_span)
    if not math.isfinite(x) or not math.isfinite(span) or span <= 0.0:
        raise ValueError("value and total_span must be finite; total_span must be positive")
    if not isinstance(divisions, int) or divisions <= 0:
        raise ValueError("divisions must be a positive integer")
    if wrap:
        x %= span
        if x >= span or x < 0.0:
            x = 0.0
    elif x < 0.0 or x > span:
        raise ValueError("value must lie inside [0, total_span]")
    if x == span:
        return 0 if wrap else divisions - 1

    scaled = (x * divisions) / span
    nearest = round(scaled)
    # Do not snap a value just below the circular terminal edge back to zero.
    if nearest != divisions:
        tolerance = 2.0 * max(math.ulp(scaled), math.ulp(float(nearest)))
        if abs(scaled - nearest) <= tolerance:
            scaled = float(nearest)
    return max(0, min(divisions - 1, int(math.floor(scaled))))


def angular_distance(lon1: float, lon2: float) -> float:
    """Shortest angular separation in [0, 180]."""
    a = normalize_deg(lon1)
    b = normalize_deg(lon2)
    delta = abs(a - b)
    return min(delta, 360.0 - delta)
