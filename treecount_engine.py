"""Local analysis engine. Blue is a heuristic class, not a probability."""
from dataclasses import dataclass, replace
import math
import numpy as np

TREE, UNCERTAIN, BUILDING = 'tree', 'uncertain', 'building'
COLORS = {TREE: '#ff3030', UNCERTAIN: '#ffcf32', BUILDING: '#3b82ff'}

@dataclass(frozen=True)
class Candidate:
    x: float
    y: float
    kind: str
    score: float | None = None  # DeepForest score only, never a confidence interval
    bbox: tuple | None = None  # x1,y1,x2,y2 in display-image pixels
    source: str = "height"
    contours: tuple = ()  # closed pixel-edge rings, possibly with holes
    area_m2: float | None = None  # estimated segmented area only
    height_m: float | None = None  # CHM at the chosen peak


def counts(points):
    return tuple(sum(p.kind == kind for p in points) for kind in (TREE, UNCERTAIN, BUILDING))


def visible(points, show_uncertain=True, show_buildings=False):
    return [p for p in points if p.kind == TREE or
            (p.kind == UNCERTAIN and show_uncertain) or
            (p.kind == BUILDING and show_buildings)]


def nearest(points, x, y, radius):
    return min((p for p in points if math.hypot(p.x-x, p.y-y) <= radius),
               key=lambda p: math.hypot(p.x-x, p.y-y), default=None)


def confirm(p):
    return replace(p, kind=TREE, score=None, source="manual")


def roof_like(height, rgb, valid, row, col, resolution, min_height, strength=50):
    """Check a local elevated, mostly non-green, smooth surface.

    Compare a plane, a continuous gabled surface and a cylindrical arch.
    All lengths are in meters; no model training or network required.
    Low coverage, foliage, highly irregular surfaces and round crowns are
    deliberately left uncertain. This is a conservative, adjustable heuristic.
    """
    strength = float(np.clip(strength, 0, 100)) / 100
    if not np.isfinite(resolution) or resolution <= 0 or resolution > .75:
        return False  # too few samples for a reliable local shape estimate
    radius = 1.5
    n = max(2, int(math.ceil(radius / resolution)))
    if n > 100:  # very fine CHM: use strided sampling over the same physical extent
        stride = int(math.ceil(n / 100))
    else:
        stride = 1
    if row < n or col < n or row+n >= height.shape[0] or col+n >= height.shape[1]:
        return False
    sl = (slice(row-n, row+n+1, stride), slice(col-n, col+n+1, stride))
    yy, xx = np.meshgrid(np.arange(-n, n+1, stride)*resolution,
                         np.arange(-n, n+1, stride)*resolution, indexing='ij')
    disk = xx**2 + yy**2 <= radius**2
    patch = height[sl]
    color = rgb[:, sl[0], sl[1]]
    good = disk & valid[sl] & np.isfinite(patch) & np.isfinite(color).all(axis=0)
    if good.sum() < max(12, disk.sum() * (.88 - .12*strength)):
        return False
    elevated = good & (patch >= max(.5, min_height*.75))
    if elevated.sum() < good.sum() * (.90 - .13*strength):
        return False
    r, g, b = color
    # Non-green must hold over the whole raised surface, not just its center.
    green = (2*g > r+b) & (g > r) & (g > b*.95)
    if green[good].mean() > .15 + .22*strength:
        return False
    z = patch[elevated].astype(float)
    x = xx[elevated] / radius
    y = yy[elevated] / radius
    basic = np.column_stack((np.ones(z.size), x, y))
    # Subtract offset for numerical stability. Use RMS residual in meters.
    z -= np.mean(z)
    def rms(design):
        if np.linalg.matrix_rank(design) < design.shape[1]:
            return np.inf
        beta = np.linalg.lstsq(design, z, rcond=None)[0]
        return float(np.sqrt(np.mean((z-design@beta)**2)))
    error = rms(basic)
    for angle in np.linspace(0, np.pi, 8, endpoint=False):
        t = x*np.cos(angle) + y*np.sin(angle)
        # Single-axis roof ridge / barrel vault; unlike a round dome, there is
        # no independent quadratic curvature in its other direction.
        for extra in (np.abs(t), t*t):
            error = min(error, rms(np.column_stack((basic, extra))))
    return error <= .12 + .28*strength


def classify_height(height, rgb, valid, row, col, vegetation, params, mode,
                    building_filter=True, strength=50, resolution=.25):
    min_height, _, _, green_percent = params
    if not valid[row, col] or not min_height <= height[row, col] <= 100:
        return None
    if mode == '3D' or vegetation[row, col] >= green_percent/100:
        return TREE
    if building_filter and roof_like(height, rgb, valid, row, col, resolution,
                                    min_height, strength):
        return BUILDING
    return UNCERTAIN


def height_analysis(path, chm_path, params, mode, building_filter=True, strength=50):
    import rasterio
    from rasterio.warp import reproject, Resampling, transform
    from scipy.ndimage import gaussian_filter, uniform_filter
    from skimage.feature import peak_local_max
    h, d, s, g = params
    with rasterio.open(chm_path) as src:
        a = src.read(1, masked=True).astype('float32').filled(np.nan)
        tr, crs, res = src.transform, src.crs, abs(src.res[0])
        if not crs or not crs.is_projected or crs.linear_units.lower() not in ('metre','meter','metres','meters','m'):
            raise ValueError('CHM måste använda ett projicerat koordinatsystem med meter (t.ex. UTM).')
        if not np.isclose(src.res[0], src.res[1], rtol=.01) or not np.isclose(tr.b, 0) or not np.isclose(tr.d, 0):
            raise ValueError('CHM måste ha kvadratiska, ej roterade pixlar.')
    with rasterio.open(path) as src:
        if not src.crs or src.count < 3:
            raise ValueError('3D och Hybrid kräver ett georefererat RGB-ortofoto och CHM.')
        rgb = np.full((3, *a.shape), np.nan, dtype='float32')
        mask = np.zeros(a.shape, dtype='uint8')
        # Same geographic mask and sampling as v0.2.
        reproject(src.dataset_mask(), mask, src_transform=src.transform,
                  src_crs=src.crs, dst_transform=tr, dst_crs=crs,
                  resampling=Resampling.nearest)
        for i in range(3):
            reproject(rasterio.band(src, i+1), rgb[i], dst_transform=tr,
                      dst_crs=crs, dst_nodata=np.nan, resampling=Resampling.average)
        valid = np.isfinite(a) & (mask > 0) & np.isfinite(rgb).all(axis=0)
        if not valid.any():
            raise ValueError('Ortofotot och höjdmodellen har ingen giltig överlappning.')
        weights = gaussian_filter(valid.astype('float32'), s/res)
        smooth = np.divide(gaussian_filter(np.where(valid, a, 0), s/res), weights,
                           out=np.zeros_like(a), where=weights > .5)
        peaks = peak_local_max(smooth, min_distance=max(1, round(d/res)),
                               threshold_abs=h, exclude_border=False, p_norm=2)
        r, green, b = rgb
        # Preserve the v0.2 vegetation rule and five-pixel neighborhood.
        veg = uniform_filter((valid & (2*green > r+b)).astype('float32'), size=5)
        out = []
        for y, x in peaks:
            kind = classify_height(a, rgb, valid, y, x, veg, params, mode,
                                   building_filter, strength, res)
            if kind is None:
                continue
            X, Y = tr*(x+.5, y+.5)
            if crs != src.crs:
                Xs, Ys = transform(crs, src.crs, [X], [Y]); X, Y = Xs[0], Ys[0]
            px, py = ~src.transform*(X, Y)
            if 0 <= px < src.width and 0 <= py < src.height:
                out.append(Candidate(px, py, kind))
        return out
