from __future__ import annotations

from math import acos, degrees, sqrt


Point = tuple[float, float]


def angle_between(a: Point, b: Point, c: Point) -> float:
    """Return the angle ABC in degrees."""
    ba = (a[0] - b[0], a[1] - b[1])
    bc = (c[0] - b[0], c[1] - b[1])

    dot = ba[0] * bc[0] + ba[1] * bc[1]
    norm_ba = sqrt(ba[0] ** 2 + ba[1] ** 2)
    norm_bc = sqrt(bc[0] ** 2 + bc[1] ** 2)

    if norm_ba == 0 or norm_bc == 0:
        return 0.0

    cosine = max(-1.0, min(1.0, dot / (norm_ba * norm_bc)))
    return degrees(acos(cosine))


def trunk_angle(shoulder: Point, hip: Point) -> float:
    """Return torso forward angle against the horizontal axis."""
    dx = shoulder[0] - hip[0]
    dy = shoulder[1] - hip[1]
    if dx == 0 and dy == 0:
        return 0.0
    return abs(degrees(acos(abs(dx) / sqrt(dx**2 + dy**2))))
