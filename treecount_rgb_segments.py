"""Experimental, bounded RGB crown-core segmentation and centre reconciliation.

A core is a connected portion of a locally elevated appearance/texture signal.
It is NOT a measured canopy boundary. Independent signals, overlap and local
2-D connections are used to reject likely duplicate proposals conservatively.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy import ndimage as ndi
from treecount_crowns import boundary_rings

@dataclass
class Core:
    x0: int
    y0: int
    mask: np.ndarray
    field: str
    relief: float
    quality: bool
    n: int

    def contains(self,x,y):
        a,b=x-self.x0,y-self.y0
        return 0<=b<self.mask.shape[0] and 0<=a<self.mask.shape[1] and bool(self.mask[b,a])

def core_for(point,field,name,valid,gsd,min_relief):
    _,x,y,s,_=point
    radius=max(2,math.ceil(min(6.,max(1.7,2.1*s))/gsd))
    x0,y0=max(0,x-radius),max(0,y-radius)
    x1,y1=min(field.shape[1],x+radius+1),min(field.shape[0],y+radius+1)
    f=field[y0:y1,x0:x1]; v=valid[y0:y1,x0:x1]
    yy,xx=np.ogrid[y0:y1,x0:x1]
    d=(xx-x)**2+(yy-y)**2
    circle=d<=radius**2
    ring=v & circle & (d>=(.70*radius)**2)
    if not v[y-y0,x-x0] or ring.sum()<.20*np.pi*radius**2:return None
    peak=float(f[y-y0,x-x0])
    base=float(np.percentile(f[ring],35))
    relief=peak-base
    if relief<min_relief:return None
    mask=v & circle & (f>=base+.48*relief)
    labels,_=ndi.label(mask)
    k=labels[y-y0,x-x0]
    if not k:return None
    mask=labels==k
    n=int(mask.sum())
    min_area=max(.6,.12*np.pi*s*s)
    if n*gsd**2<min_area:return None
    # Reject patches that run out past the local search region or have a highly
    # elongated connected core. Keep a point without an outline if ambiguous.
    rim=d>=(.91*radius)**2
    rows,cols=np.nonzero(mask)
    aspect=min(np.ptp(rows)+1,np.ptp(cols)+1)/max(np.ptp(rows)+1,np.ptp(cols)+1)
    border=bool((mask & rim).sum()>max(4,n*.035))
    coverage=n/(np.pi*radius**2)
    quality=not border and aspect>=.45 and .035<=coverage<=.75
    return Core(x0,y0,mask,name,relief,quality,n)

def overlap(a,b):
    x0,y0=max(a.x0,b.x0),max(a.y0,b.y0)
    x1,y1=min(a.x0+a.mask.shape[1],b.x0+b.mask.shape[1]),min(a.y0+a.mask.shape[0],b.y0+b.mask.shape[0])
    if x0>=x1 or y0>=y1:return 0.
    m=a.mask[y0-a.y0:y1-a.y0,x0-a.x0:x1-a.x0] & b.mask[y0-b.y0:y1-b.y0,x0-b.x0:x1-b.x0]
    return int(m.sum())/max(1,min(a.n,b.n))

def connected_high(field,valid,a,b,gsd,drop):
    """Does a high-signal 2-D route connect both centres, bypassing narrow
    branch shadows? Bound the route to a capsule around the connecting line."""
    _,x,y,s,_=a;_,X,Y,S,_=b
    pad=max(2,math.ceil(.65/gsd))
    x0,x1=max(0,min(x,X)-pad),min(field.shape[1],max(x,X)+pad+1)
    y0,y1=max(0,min(y,Y)-pad),min(field.shape[0],max(y,Y)+pad+1)
    rr,cc=np.ogrid[y0:y1,x0:x1];dx,dy=X-x,Y-y
    t=np.clip(((cc-x)*dx+(rr-y)*dy)/max(1,dx*dx+dy*dy),0,1)
    d2=(cc-x-t*dx)**2+(rr-y-t*dy)**2
    threshold=min(float(field[y,x]),float(field[Y,X]))-drop
    mask=(field[y0:y1,x0:x1]>=threshold)&valid[y0:y1,x0:x1]&(d2<=pad*pad)
    labels,_=ndi.label(mask)
    k=labels[y-y0,x-x0]
    return bool(k and labels[Y-y0,X-x0]==k)

def reconcile(kept, proposals, channels, valid, gsd, spacing, sources, progress=lambda _:None):
    """Separate compact connected cores before considering rejected proposals.
    No density prior. A recovery requires a local core, distinct image evidence,
    and the same user-specified hard minimum centre spacing.
    """
    progress('rgb_segments')
    fields=channels
    threshold={'appearance':2.8,'texture':2.5}
    def channel(p,source):
        return 'texture' if source=='texture' else 'appearance'
    def make(p,source):
        key=channel(p,source)
        # If the first signal runs into surrounding foliage or is poorly
        # contrasted, consider the alternate signal. Only compact bounded
        # connected cores qualify; neither field is assumed to be a tree.
        first=core_for(p,fields[key],key,valid,gsd,threshold[key])
        if first and first.quality:return first
        other='texture' if key=='appearance' else 'appearance'
        second=core_for(p,fields[other],other,valid,gsd,threshold[other]*1.15)
        return second if second and second.quality else first
    # Baseline centres ranked strong-first; compare only geographically close
    # neighbours. Keep differently supported centres rather than assuming
    # overlap of RGB appearance and texture means the same tree.
    pts=[];cores=[];removed=0;added=0
    cells={};cell=9./gsd
    def neighbors(p):
        ix,iy=int(p[1]//cell),int(p[2]//cell)
        return [i for a in range(ix-1,ix+2) for b in range(iy-1,iy+2) for i in cells.get((a,b),())]
    def push(p,c):
        i=len(pts);pts.append(p);cores.append(c)
        cells.setdefault((int(p[1]//cell),int(p[2]//cell)),[]).append(i)
    for p in sorted(kept,key=lambda p:(p[-1],p[0],p[1],p[2]),reverse=True):
        _,x,y,s,strong=p;src=sources.get((x,y),'contrast')
        c=make(p,src)
        duplicate=False
        for i in neighbors(p):
            q=pts[i];d=math.hypot(x-q[1],y-q[2])*gsd;b=cores[i]
            if d>min(5.,max(spacing*1.35,.90*(s+q[3]))) or c is None or b is None:continue
            if c.field!=b.field or not(c.quality and b.quality):continue
            if overlap(c,b)<.62 or not (c.contains(q[1],q[2]) or b.contains(x,y)):continue
            # For two high-confidence peaks, require especially strong overlap.
            if strong and q[-1] and overlap(c,b)<.80:continue
            drop=min(1.8,max(.55,.14*min(c.relief,b.relief)))
            if connected_high(fields[c.field],valid,p,q,gsd,drop):
                # Respect strong texture separation as counter-evidence.
                other='texture' if c.field=='appearance' else 'appearance'
                if connected_high(fields[other],valid,p,q,gsd,2.8):
                    duplicate=True;break
        if duplicate:
            removed+=1;sources.pop((x,y),None)
        else:push(p,c)
    original={(p[1],p[2]) for p in kept}
    # Avoid re-inserting a merged centre. Process only strong rejected
    # hypotheses, with a new bounded core rather than lowering the threshold.
    for value,x,y,s,src in sorted(proposals,reverse=True):
        if (x,y) in original or value<1.6:continue
        p=(value,x,y,s,False)
        ids=neighbors(p)
        if any(math.hypot(x-pts[i][1],y-pts[i][2])*gsd<spacing for i in ids):continue
        c=make(p,src)
        if not c or not c.quality or c.relief<threshold[c.field]*1.3:continue
        # A nearby core must be substantially separate in area, and must have
        # a two-dimensional valley; a single dark pixel doesn't suffice.
        relevant=False;ok=True
        for i in ids:
            q=pts[i];b=cores[i];dist=math.hypot(x-q[1],y-q[2])*gsd
            if dist>max(spacing*1.5,.95*(s+q[3])):continue
            relevant=True
            if b is None or not b.quality or overlap(c,b)>.20 or b.contains(x,y) or c.contains(q[1],q[2]):ok=False;break
            if connected_high(fields[c.field],valid,p,q,gsd,max(1.5,.24*min(c.relief,b.relief))):ok=False;break
        if not (relevant and ok):continue
        sources[(x,y)]='segment_'+src
        push(p,c);added+=1
    # Assign competing observed core pixels once, using distance relative to
    # the proposed scale. Never claim the rest of the canopy or blank raster.
    # Do not let an uncertain seed claim another seed's centre.
    labels=np.zeros(valid.shape,np.int32);best=np.full(valid.shape,np.inf,np.float32)
    for i,(p,c) in enumerate(zip(pts,cores),1):
        if c is None or not c.quality:continue
        _,x,y,s,_=p
        sl=(slice(c.y0,c.y0+c.mask.shape[0]),slice(c.x0,c.x0+c.mask.shape[1]))
        yy,xx=np.ogrid[c.y0:c.y0+c.mask.shape[0],c.x0:c.x0+c.mask.shape[1]]
        cost=((xx-x)**2+(yy-y)**2)/max(1,(s/gsd)**2)
        take=c.mask & (cost<best[sl])
        best[sl][take]=cost[take];labels[sl][take]=i
    for i,p in enumerate(pts,1):
        _,x,y,_,_=p
        if labels[y,x] and labels[y,x]!=i:labels[y,x]=0
    outlines={}
    for i,sl in enumerate(ndi.find_objects(labels),1):
        if sl is None:continue
        p=pts[i-1];x,y=p[1:3]
        if labels[y,x]!=i:continue
        lab,_=ndi.label(labels[sl]==i);k=lab[y-sl[0].start,x-sl[1].start]
        region=lab==k
        if region.sum()*gsd**2<.6:continue
        rings,_=boundary_rings(region,sl[1].start,sl[0].start)
        if rings:outlines[(x,y)]=rings
    return pts,outlines,removed,added
