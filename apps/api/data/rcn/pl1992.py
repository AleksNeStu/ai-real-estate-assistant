"""The register's metres, in degrees.

The register gives the position of a building in PL-1992 (EPSG:2180), the
national projection: a transverse Mercator on the GRS80 ellipsoid with the
central meridian at 19°E. A map asks for degrees. The way back is a closed
formula (Krüger's series), exact to well under a metre inside Poland, so it
takes no geocoder and no projection library.
"""

import math
from typing import Optional

_SEMI_MAJOR = 6_378_137.0
_FLATTENING = 1 / 298.257222101
_CENTRAL_MERIDIAN = 19.0
_SCALE = 0.9993
_FALSE_EASTING = 500_000.0
_FALSE_NORTHING = -5_300_000.0

_N = _FLATTENING / (2 - _FLATTENING)
_RADIUS = _SEMI_MAJOR / (1 + _N) * (1 + _N**2 / 4 + _N**4 / 64)
_BETA = (
    _N / 2 - 2 * _N**2 / 3 + 37 * _N**3 / 96,
    _N**2 / 48 + _N**3 / 15,
    17 * _N**3 / 480,
)
_DELTA = (
    2 * _N - 2 * _N**2 / 3 - 2 * _N**3,
    7 * _N**2 / 3 - 8 * _N**3 / 5,
    56 * _N**3 / 15,
)

# The box Poland stands in. A pair outside it is a typo of the register.
_SOUTH, _NORTH, _WEST, _EAST = 48.9, 54.95, 14.0, 24.2


def to_degrees(x: Optional[float], y: Optional[float]) -> Optional[tuple[float, float]]:
    """Latitude and longitude of a point given as easting and northing.

    ``None`` when the register gave no position, or one that is not in Poland:
    a listing without a place is honest, a listing in the sea is not.
    """
    if x is None or y is None:
        return None
    xi = (y - _FALSE_NORTHING) / (_SCALE * _RADIUS)
    eta = (x - _FALSE_EASTING) / (_SCALE * _RADIUS)
    xi_prime, eta_prime = xi, eta
    for order, beta in enumerate(_BETA, start=1):
        xi_prime -= beta * math.sin(2 * order * xi) * math.cosh(2 * order * eta)
        eta_prime -= beta * math.cos(2 * order * xi) * math.sinh(2 * order * eta)
    chi = math.asin(math.sin(xi_prime) / math.cosh(eta_prime))
    latitude = chi + sum(
        delta * math.sin(2 * order * chi) for order, delta in enumerate(_DELTA, start=1)
    )
    longitude = math.atan2(math.sinh(eta_prime), math.cos(xi_prime))
    lat, lon = math.degrees(latitude), _CENTRAL_MERIDIAN + math.degrees(longitude)
    if not (_SOUTH <= lat <= _NORTH and _WEST <= lon <= _EAST):
        return None
    return round(lat, 6), round(lon, 6)
