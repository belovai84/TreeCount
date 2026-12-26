"""Small bounded image previews for manual review of uncertain candidates."""
import math
from PIL import Image,ImageDraw
from treecount_engine import COLORS

def preview(img,point,points,native=None,mark=True,size=520):
    """16-metre context (or a relative crop for nonmetric images).
    Centre target indicated by thin ring rather than hiding the crown.
    The original raster and candidate list are unchanged.
    """
    if native is not None and math.isfinite(native) and native>0:
        diameter=16/native
    else:
        diameter=.06*min(img.size)
    diameter=max(24,min(max(img.size),diameter))
    r=diameter/2
    # Keep target at its physical position even near image boundaries.
    left,top=max(0,math.floor(point.x-r)),max(0,math.floor(point.y-r))
    right,bottom=min(img.width,math.ceil(point.x+r)),min(img.height,math.ceil(point.y+r))
    if right<=left or bottom<=top:raise ValueError('Invalid review location.')
    scale=min(size/(right-left),size/(bottom-top),1.)
    w=max(1,round((right-left)*scale));h=max(1,round((bottom-top)*scale))
    out=img.resize((w,h),Image.Resampling.LANCZOS,box=(left,top,right,bottom)).convert('RGB')
    if not mark:return out
    d=ImageDraw.Draw(out)
    sx,sy=w/(right-left),h/(bottom-top)
    for p in points:
        if p==point or not(left<=p.x<right and top<=p.y<bottom):continue
        X,Y=(p.x-left)*sx,(p.y-top)*sy
        color=COLORS[p.kind];rr=max(3,min(7,w/55))
        d.line((X-rr,Y-rr,X+rr,Y+rr),fill=color,width=2)
        d.line((X-rr,Y+rr,X+rr,Y-rr),fill=color,width=2)
    X,Y=(point.x-left)*sx,(point.y-top)*sy
    rr=max(7,min(w,h)*.07)
    d.ellipse((X-rr,Y-rr,X+rr,Y+rr),outline='#101010',width=4)
    d.ellipse((X-rr,Y-rr,X+rr,Y+rr),outline='#ffdc36',width=2)
    return out
