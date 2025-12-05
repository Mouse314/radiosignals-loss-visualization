from dataclasses import dataclass, asdict
import math
from typing import Optional

# default Earth radius in meters (spherical model)
DEFAULT_EARTH_R = 6371000.0


@dataclass
class Point:
    x: float
    y: float
    z: float
    lat: float  # degrees
    lon: float  # degrees
    losses_dBm: Optional[float] = None

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def compute_lat_lon_from_xyz(x: float, y: float, z: float, earth_r: float = DEFAULT_EARTH_R):
        # guard against division by zero
        if earth_r == 0:
            raise ValueError("earth_r must be non-zero")
        # asin(z/R) gives geocentric latitude in radians
        # clamp the ratio to [-1,1] to avoid NaN due to tiny fp errors
        ratio = max(-1.0, min(1.0, z / earth_r))
        lat_rad = math.asin(ratio)
        lon_rad = math.atan2(y, x)
        lat_deg = math.degrees(lat_rad)
        lon_deg = math.degrees(lon_rad)
        return lat_deg, lon_deg

    @classmethod
    def from_line(cls, line: str, earth_r: float = DEFAULT_EARTH_R):
        """
        Parse a line from PROFILE.txt.
        Expected format (space-separated): x y z lat lon losses
        But this method is tolerant: if lat/lon are missing it will compute them from x,y,z.
        """
        s = line.strip()
        if not s:
            raise ValueError("empty line")
        parts = s.split()
        # At minimum expect x,y,z
        if len(parts) < 3:
            raise ValueError(f"not enough values in line: {line!r}")

        x = float(parts[0])
        y = float(parts[1])
        z = float(parts[2])

        lat = None
        lon = None
        losses = None

        # If file includes lat and lon explicitly
        if len(parts) >= 5:
            try:
                lat = float(parts[3])
                lon = float(parts[4])
            except Exception:
                lat = None
                lon = None

        # losses is usually the next field after lon
        if len(parts) >= 6:
            try:
                losses = float(parts[5])
            except Exception:
                losses = None

        # If lat/lon were not present or couldn't be parsed, compute from xyz
        if lat is None or lon is None:
            lat, lon = cls.compute_lat_lon_from_xyz(x, y, z, earth_r=earth_r)

        return cls(x=x, y=y, z=z, lat=lat, lon=lon, losses_dBm=losses)


def parse_profile_file(path: str, earth_r: float = DEFAULT_EARTH_R):
    """Parse a PROFILE.txt file and return a list of Point objects."""
    points = []
    with open(path, 'r', encoding='utf-8') as f:
        for lineno, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                p = Point.from_line(line, earth_r=earth_r)
                points.append(p)
            except Exception as e:
                # skip malformed lines but continue; could also raise if preferred
                # For debugging you can uncomment the following:
                # print(f"Skipping line {lineno}: {e}")
                continue
    return points


if __name__ == '__main__':
    # quick smoke test if run directly (requires PROFILE.txt in current dir)
    import sys
    if len(sys.argv) < 2:
        print('Usage: python profile_parser.py PROFILE.txt')
        sys.exit(1)
    path = sys.argv[1]
    pts = parse_profile_file(path)
    print(f'Parsed {len(pts)} points from {path}')
    # show first few
    for p in pts[:5]:
        print(p)
