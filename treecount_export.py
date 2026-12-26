"""Portable inventory point exports. A detected crown centre is not a surveyed trunk."""
import csv
import json
import math
import os
import tempfile
from pathlib import Path

FIELDS = ('id', 'classification', 'pixel_x', 'pixel_y', 'longitude', 'latitude',
          'height_m', 'crown_area_m2', 'model_score', 'source', 'analysis_mode')


def geographic_positions(image_path, image_size, points):
    """Return WGS84 (longitude, latitude) positions, or None without affine georeferencing.

    TIFF is the format TreeCount loads without EXIF rotation. Pixel coordinates
    use the same original-image, pixel-edge convention as the displayed map.
    """
    if Path(image_path).suffix.lower() not in ('.tif', '.tiff'):
        return None
    try:
        import rasterio
        from rasterio.warp import transform
    except ImportError:
        return None
    with rasterio.open(image_path) as ds:
        if not ds.crs or (ds.width, ds.height) != tuple(image_size):
            return None
        a = ds.transform
        if a.is_identity or not math.isfinite(a.determinant) or a.determinant == 0:
            return None
        if not points:
            return []
        xy = [a*(float(p.x), float(p.y)) for p in points]
        lon, lat = transform(ds.crs, 'EPSG:4326', *zip(*xy))
    result = list(zip(lon, lat))
    if not all(math.isfinite(x) and math.isfinite(y) and -180 <= x <= 180 and -90 <= y <= 90
               for x, y in result):
        raise ValueError('Coordinates cannot be safely transformed to WGS84.')
    return result


def _number(value):
    if value is None:
        return None
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Non-finite measurement in analysis.')
    return value


def _spreadsheet_text(value):
    # A project may contain user-supplied source labels; never export formulas.
    s = str(value)
    return "'" + s if s.lstrip().startswith(('=', '+', '-', '@')) or s.startswith(('\t', '\r', '\n')) else s


def inventory_rows(points, positions, mode):
    if positions is not None and len(positions) != len(points):
        raise ValueError('Coordinate count does not match candidates.')
    for i, p in enumerate(points):
        lon, lat = positions[i] if positions is not None else (None, None)
        yield dict(id=i+1, classification=p.kind, pixel_x=_number(p.x),
                   pixel_y=_number(p.y), longitude=_number(lon), latitude=_number(lat),
                   height_m=_number(p.height_m), crown_area_m2=_number(p.area_m2),
                   model_score=_number(p.score), source=str(p.source), analysis_mode=str(mode))


def write_inventory(target, image_path, image_size, points, mode, fmt):
    """Write all scoped candidates, including uncertain and excluded buildings.

    Missing measurements remain empty/null. No absolute input paths are exported.
    GeoJSON is only written for a georeferenced image. Existing files are replaced
    atomically after successful serialization.
    """
    target = Path(target)
    if target.resolve() == Path(image_path).resolve():
        raise ValueError('Cannot overwrite the source image.')
    if fmt not in ('csv', 'geojson'):
        raise ValueError('Unknown export format.')
    points = list(points)
    positions = geographic_positions(image_path, image_size, points)
    if fmt == 'geojson' and positions is None:
        raise ValueError('GeoJSON requires a georeferenced TIFF. Use CSV for pixel coordinates.')
    rows = list(inventory_rows(points, positions, mode))
    fd, tmp = tempfile.mkstemp(suffix='.tmp', dir=target.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8-sig' if fmt == 'csv' else 'utf-8', newline='') as f:
            if fmt == 'csv':
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                for row in rows:
                    w.writerow({k: _spreadsheet_text(v) if isinstance(v, str) else v for k,v in row.items()})
            else:
                features = []
                for row in rows:
                    coords = [row.pop('longitude'), row.pop('latitude')]
                    features.append({'type': 'Feature', 'id': row['id'],
                                     'geometry': {'type': 'Point', 'coordinates': coords},
                                     'properties': row})
                json.dump({'type': 'FeatureCollection', 'features': features}, f,
                          ensure_ascii=False, allow_nan=False)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
