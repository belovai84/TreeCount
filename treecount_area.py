"""Inventory polygons and sampled canopy union. Pixel coordinates refer to the displayed original image."""
import math
from dataclasses import dataclass

def cross(a,b,p):
    return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])

def on_edge(a,b,p):
    return abs(cross(a,b,p)) <= 1e-7*max(1,math.dist(a,b)) and all(min(a[i],b[i])-1e-7 <= p[i] <= max(a[i],b[i])+1e-7 for i in (0,1))

def inside(poly,x,y):
    if not poly:return True
    p=(x,y); hit=False
    for a,b in zip(poly,poly[1:]+poly[:1]):
        if on_edge(a,b,p):return True
        if (a[1]>y)!=(b[1]>y) and x < a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]):hit=not hit
    return hit

def pixel_area(poly):
    if not poly:return 0.
    a=poly[0]
    return abs(sum(cross(a,b,c) for b,c in zip(poly[1:],poly[2:])))/2

def polygon(vertices,width,height):
    if not isinstance(vertices,(list,tuple)) or not 3<=len(vertices)<=1000:raise ValueError('polygon')
    pts=[]
    for p in vertices:
        if len(p)!=2:raise ValueError('polygon')
        x,y=map(float,p)
        if not (0<=x<=width and 0<=y<=height):raise ValueError('polygon')
        pts.append((x,y))
    if len(set(pts))!=len(pts) or pixel_area(pts)<1:raise ValueError('polygon')
    n=len(pts)
    for i in range(n):
        a,b=pts[i],pts[(i+1)%n]
        # Adjacent edges may meet, but must not double back.
        c=pts[(i+2)%n]
        if on_edge(a,b,c) or on_edge(b,c,a):raise ValueError('polygon')
        for j in range(i+2,n):
            if i==0 and j==n-1:continue
            c,d=pts[j],pts[(j+1)%n]
            if any(on_edge(u,v,w) for u,v,w in ((a,b,c),(a,b,d),(c,d,a),(c,d,b))) or (cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0):raise ValueError('polygon')
    return tuple(pts)

@dataclass(frozen=True)
class Metrics:
    area_m2: float|None=None
    valid_pct: float|None=None
    density: float|None=None
    canopy_pct: float|None=None
    reason: str=''
    sample_m: float|None=None

def sample_grid(poly,shape,transform,points,valid):
    """transform maps sample grid corners to original image pixel coordinates."""
    import numpy as np
    from affine import Affine
    from rasterio.features import rasterize
    def geom(r):return {'type':'Polygon','coordinates':[list(r)+[r[0]]]}
    area=rasterize([(geom(poly),1)],out_shape=shape,transform=transform,dtype='uint8').astype(bool)
    n=int(area.sum())
    if not n:return None,None
    covered=area & valid
    quality=100*int(covered.sum())/n
    union=np.zeros(shape,dtype=bool);has_crowns=False
    inv=~transform
    for p in points:
        if p.kind!='tree' or not p.contours:continue
        rings=[r for r in p.contours if len(r)>=3]
        if not rings:continue
        has_crowns=True
        coords=[inv*xy for ring in rings for xy in ring]
        x0=max(0,math.floor(min(x for x,y in coords)));x1=min(shape[1],math.ceil(max(x for x,y in coords)))
        y0=max(0,math.floor(min(y for x,y in coords)));y1=min(shape[0],math.ceil(max(y for x,y in coords)))
        if x1<=x0 or y1<=y0:continue
        local=np.zeros((y1-y0,x1-x0),dtype=bool)
        for ring in rings:
            local^=rasterize([(geom(ring),1)],out_shape=local.shape,transform=transform*Affine.translation(x0,y0),dtype='uint8').astype(bool)
        union[y0:y1,x0:x1]|=local
    return quality,100*int((union & covered).sum())/n if has_crowns else None

def density_for(points,poly,area):
    n=sum(p.kind=='tree' and inside(poly,p.x,p.y) for p in points)
    review=any(p.kind=='uncertain' and inside(poly,p.x,p.y) for p in points)
    if not n and review:return None,'review_only'
    return n/(area/10000),''
    
def measure(path,chm,poly,points,width,height):
    if not poly:return Metrics(reason='no_area')
    try:
        import numpy as np
        import rasterio
        from rasterio.enums import Resampling
        from rasterio.windows import Window
        from rasterio.vrt import WarpedVRT
        from affine import Affine
    except ImportError:return Metrics(reason='no_geo')
    area=None
    try:
        with rasterio.open(path) as src:
            if src.width!=width or src.height!=height or not src.crs or not src.crs.is_projected:return Metrics(reason='no_geo')
            if abs(src.crs.linear_units_factor[1]-1)>1e-9:return Metrics(reason='no_geo')
            a=src.transform
            det=abs(a.a*a.e-a.b*a.d)
            if not math.isfinite(det) or det<=0:return Metrics(reason='no_geo')
            area=pixel_area(poly)*det
            x0=math.floor(min(x for x,y in poly));x1=math.ceil(max(x for x,y in poly))
            y0=math.floor(min(y for x,y in poly));y1=math.ceil(max(y for x,y in poly))
            w,h=x1-x0,y1-y0
            base=min(math.hypot(a.a,a.d),math.hypot(a.b,a.e))
            step=max(1,math.ceil(.25/base),math.ceil(math.sqrt(w*h/1_000_000)))
            gw,gh=max(1,math.ceil(w/step)),max(1,math.ceil(h/step))
            grid=Affine.translation(x0,y0)*Affine.scale(w/gw,h/gh)
            valid=src.dataset_mask(window=Window(x0,y0,w,h),out_shape=(gh,gw),resampling=Resampling.nearest)>0
            # WebODM may encode areas outside the mosaic as opaque black.
            if src.count>=3:
                rgb=src.read([1,2,3],window=Window(x0,y0,w,h),out_shape=(3,gh,gw),resampling=Resampling.nearest)
                valid &= np.any(rgb!=0,axis=0)
            if chm:
                with rasterio.open(chm) as elev:
                    if not elev.crs:return Metrics(area_m2=area,reason='coverage_error')
                    with WarpedVRT(elev,crs=src.crs,transform=a*grid,width=gw,height=gh,dtype='float32',nodata=float('nan'),resampling=Resampling.nearest) as vrt:
                        z=vrt.read(1,masked=True);valid &= ~np.ma.getmaskarray(z) & np.isfinite(z.filled(np.nan))
            quality,canopy=sample_grid(poly,(gh,gw),grid,points,valid)
            resolution=math.sqrt(det*w/gw*h/gh)
            if quality is None or quality<98:return Metrics(area,quality,reason='low_coverage',sample_m=resolution)
            density,reason=density_for(points,poly,area)
            return Metrics(area,quality,density,canopy,reason=reason,sample_m=resolution)
    except Exception:return Metrics(area_m2=area,reason='coverage_error')
