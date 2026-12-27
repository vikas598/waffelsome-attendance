"""Distance between two points on the Earth."""

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_M = 6_371_008.8  # mean radius


def distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle (haversine) distance in metres."""
    phi1, phi2 = radians(lat1), radians(lat2)
    half_dlat = (phi2 - phi1) / 2
    half_dlng = radians(lng2 - lng1) / 2
    a = sin(half_dlat) ** 2 + cos(phi1) * cos(phi2) * sin(half_dlng) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(a))
