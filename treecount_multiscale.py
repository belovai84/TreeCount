"""Experimental multi-scale local detection. Scale agreement and appearance
are supporting evidence, not calibrated probabilities or true crown outlines.
All image-only markers remain in original-image pixel coordinates."""
from dataclasses import dataclass, field, replace
from pathlib import Path
import math
import numpy as np
from PIL import Image
from treecount_ai import (Box, Result, analysis_dimensions, cached_boxes,
    file_key, model_predictor, score_floor, check_box, read_scene, project_results)
from treecount_engine import Candidate, TREE, UNCERTAIN, BUILDING, roof_like

TARGETS=(.05,.10,.15)
PATCH=800

def native_resolution(path):
    if Path(path).suffix.lower() not in ('.tif','.tiff'):return None
    import rasterio
    try:
        with rasterio.open(path) as src:
            if src.crs and src.crs.is_projected and abs(src.crs.linear_units_factor[1]-1)<1e-9:
                res=max(map(abs,src.res))
                return res if math.isfinite(res) and res>0 else None
    except (ValueError,rasterio.errors.RasterioIOError):pass
    return None

def scale_plan(w,h,native):
    """Deduplicate actual resolutions. No artificial upsampling or invented GSD."""
    seen=set();plan=[]
    if native is None:
        base=analysis_dimensions(w,h,1,1)
        dimensions=[(max(1,round(base[0]/n)),max(1,round(base[1]/n))) for n in (1,2,3)]
    else:
        dimensions=[analysis_dimensions(w,h,native,t) for t in TARGETS]
    for aw,ah in dimensions:
        if (aw,ah) in seen:continue
        seen.add((aw,ah))
        plan.append((aw,ah,max(native*w/aw,native*h/ah) if native else None))
    return plan

def area(b):return max(0,b.x2-b.x1)*max(0,b.y2-b.y1)
def intersection(a,b):
    return max(0,min(a.x2,b.x2)-max(a.x1,b.x1))*max(0,min(a.y2,b.y2)-max(a.y1,b.y1))
def iou(a,b):
    ov=intersection(a,b)
    return ov/max(1e-12,area(a)+area(b)-ov)
def size(b):return min(b.x2-b.x1,b.y2-b.y1)
def contains(b,x,y):return b.x1<=x<=b.x2 and b.y1<=y<=b.y2

def same_crown(a,b):
    """Do not fuse adjacent intersecting crowns merely because boxes overlap."""
    d=math.dist(a.center,b.center); ratio=min(area(a),area(b))/max(area(a),area(b),1e-12)
    return (iou(a,b)>=.65 or
            (intersection(a,b)>=.9*min(area(a),area(b)) and d<=.22*min(size(a),size(b))) or
            (ratio>=.28 and intersection(a,b)>=.55*min(area(a),area(b))
             and d<=.35*min(size(a),size(b))))

@dataclass
class Cluster:
    box:Box
    scales:set=field(default_factory=set)
    score:float=0.
    def add(self,b,scale):
        self.scales.add(scale);self.score=max(self.score,b.score)

def clean_boxes(raw,w,h,threshold):
    valid=[]
    for b in raw:
        if not np.isfinite((*b.bounds,b.score)).all() or not score_floor(threshold)<=b.score<=1:continue
        b=b.clipped(w,h)
        if size(b)>=2:valid.append(b)
    return sorted(valid,key=lambda b:(-b.score,area(b),b.x1,b.y1))

def merge_scales(passes):
    """Anchor on fine detections, never use a large bridge to merge two crowns.
    Spatial indexing by x interval avoids comparing the entire image per box."""
    from bisect import bisect_left,bisect_right,insort
    clusters=[];by_x=[];max_half=0.;duplicates=bridges=0
    for scale,boxes in enumerate(passes):
        for b in boxes:
            cx,cy=b.center
            lo=bisect_left(by_x,(b.x1-max_half,-1));hi=bisect_right(by_x,(b.x2+max_half,len(clusters)))
            local=[clusters[j] for _,j in by_x[lo:hi] if intersection(clusters[j].box,b)>0]
            # Coarse region spanning two genuinely distinct, already resolved crowns.
            covering=[c for c in local if scale not in c.scales and contains(b,*c.box.center)
                      and intersection(b,c.box)>=.55*area(c.box) and area(b)>=1.25*area(c.box)]
            if len(covering)>=2 and any(not same_crown(c.box,d.box) for j,c in enumerate(covering) for d in covering[j+1:]):
                bridges+=1;continue
            matches=[c for c in local if same_crown(c.box,b)]
            if matches:
                best=max(matches,key=lambda c:iou(c.box,b));best.add(b,scale);duplicates+=1;continue
            c=Cluster(b,{scale},b.score);insort(by_x,(cx,len(clusters)));clusters.append(c)
            max_half=max(max_half,(b.x2-b.x1)/2)
    return clusters,duplicates,bridges

@dataclass(frozen=True)
class Appearance:
    coverage:float
    green:float
    texture:float
    aspect:float
    compact:float
    @property
    def strong(self):
        return self.coverage>=.75 and self.green>=.42 and self.texture>=2.0 and self.aspect>=.48 and self.compact>=.30
    @property
    def weak(self):
        return self.green<.12 or self.texture<.8 or self.aspect<.25

def appearance(img,box):
    """Local vegetation, high-frequency luminance and compact vegetation
    footprint in a bounded crop; no claim that the footprint is a crown polygon."""
    from scipy.ndimage import gaussian_filter, label
    bounds=(max(0,math.floor(box.x1)),max(0,math.floor(box.y1)),
            min(img.width,math.ceil(box.x2)),min(img.height,math.ceil(box.y2)))
    if bounds[2]<=bounds[0] or bounds[3]<=bounds[1]:return Appearance(0,0,0,0,0)
    cw,ch=bounds[2]-bounds[0],bounds[3]-bounds[1]
    factor=min(1.,96/max(cw,ch))
    crop=img.resize((max(1,round(cw*factor)),max(1,round(ch*factor))),Image.Resampling.LANCZOS,box=bounds)
    rgb=np.asarray(crop,dtype=np.float32);R,G,B=rgb.transpose(2,0,1)
    valid=np.any(rgb>3,axis=-1)
    if not valid.any():return Appearance(0,0,0,0,0)
    green=valid&(2*G>R+B+3)&(G>=.95*R)&(G>=.95*B)
    # Adjacent gray roads or roofs reduce appearance support rather than become a hard rejection.
    luminance=.299*R+.587*G+.114*B
    residual=luminance-gaussian_filter(luminance,1.3)
    interior=valid & (gaussian_filter(valid.astype('float32'),1.3)>.98)
    texture=float(np.mean(np.abs(residual[interior]))) if interior.any() else 0.
    labels,n=label(green)
    component=np.bincount(labels.ravel())[1:]
    compact=0.
    if n:
        region=labels==(int(np.argmax(component))+1);A=int(region.sum())
        pad=np.pad(region,1);core=pad[1:-1,1:-1]
        perimeter=sum(int((core&~q).sum()) for q in (pad[:-2,1:-1],pad[2:,1:-1],pad[1:-1,:-2],pad[1:-1,2:]))
        # Compactness of dominant contiguous vegetation footprint, weighted by
        # how much of the valid detection box it actually covers.
        compact=min(1.,4*math.pi*A/max(1,perimeter**2))*min(1.,A/max(1,valid.sum())/.40)
    return Appearance(float(valid.mean()),float(green.sum()/valid.sum()),texture,
                      size(box)/max(box.x2-box.x1,box.y2-box.y1),compact)

def classify_clusters(img,clusters,threshold):
    points=[];promoted=conflicts=outside=0
    for c in clusters:
        b=c.box;ev=appearance(img,b)
        if ev.coverage<.20:outside+=1;continue
        # The strongest individual model score is preserved, never summed.
        strong_score=c.score>=threshold
        corroborated=len(c.scales)>=2 and ev.strong and c.score>=max(score_floor(threshold),.8*threshold)
        # Repeated detections are correlated. Never turn conflicting low-texture/
        # non-green proposals into red solely because they repeat.
        kind=TREE if (strong_score and not ev.weak and ev.coverage>=.65 or corroborated) else UNCERTAIN
        if corroborated and not strong_score:promoted+=1
        if strong_score and kind==UNCERTAIN:conflicts+=1
        points.append(Candidate(*b.center,kind,c.score,b.bounds,'multi_ai'))
    return points,{'multi_supported':promoted,'multi_appearance_review':conflicts,'multi_outside':outside}

def to_height_grid(points,path,tr,crs,w,h):
    import rasterio
    from rasterio.warp import transform
    if not points:return [],[]
    with rasterio.open(path) as src:
        corners=[src.transform*xy for p in points for xy in
            ((p.bbox[0],p.bbox[1]),(p.bbox[2],p.bbox[1]),(p.bbox[0],p.bbox[3]),(p.bbox[2],p.bbox[3]))]
        x,y=zip(*corners)
        if src.crs!=crs:x,y=transform(src.crs,crs,list(x),list(y))
    pix=[~tr*xy for xy in zip(x,y)];out=[];missing=[]
    for i,p in enumerate(points):
        xx,yy=zip(*pix[i*4:i*4+4]);b=Box(min(xx),min(yy),max(xx),max(yy),p.score).clipped(w,h)
        if area(b)>0 and min(xx)>=0 and min(yy)>=0 and max(xx)<=w and max(yy)<=h:
            out.append(replace(p,x=b.center[0],y=b.center[1],bbox=b.bounds))
        else:missing.append(replace(p,kind=UNCERTAIN,source='multi_missing_height'))
    return out,missing

def crown_bounds(c):
    coords=[q for ring in c.contours for q in ring]
    if not coords:return None
    x,y=zip(*coords);return Box(min(x),min(y),max(x),max(y),0)

def fuse_height(points,crowns,height,rgb,photo,res,settings):
    """Keep CHM delineated crowns. One AI match may support one crown;
    ambiguous competing image proposals remain yellow, not extra red trees."""
    valid=photo&np.isfinite(height)&np.isfinite(rgb).all(axis=0)
    H,W=height.shape;hmin=settings['params'][0]
    out=list(crowns);bounds=[crown_bounds(c) for c in crowns]
    claimed=set();extra=[];matched=ambiguous=low=0
    for p in sorted(points,key=lambda x:(x.kind!=TREE,-x.score)):
        b=Box(*p.bbox,p.score)
        support=check_box(b,height,valid,photo,hmin)
        if support=='low':low+=1;continue
        if support=='outside':
            extra.append(replace(p,kind=UNCERTAIN,source='multi_missing_height'));continue
        hits=[]
        for i,(c,cb) in enumerate(zip(crowns,bounds)):
            if cb is None:continue
            overlap=iou(b,cb)
            if (contains(b,c.x,c.y) and overlap>=.12) or overlap>=.30:
                hits.append((overlap,i))
        if len(hits)>1 and sum(contains(b,crowns[i].x,crowns[i].y) for _,i in hits)>=2:
            ambiguous+=1;continue # CHM already resolves these crowns.
        if hits:
            _,i=max(hits);c=out[i]
            if i in claimed:
                # A second distinct image crown in a single height segment needs review.
                ambiguous+=1;extra.append(replace(p,kind=UNCERTAIN,source='multi_conflict'));continue
            claimed.add(i);matched+=1
            kind=c.kind
            if c.kind==BUILDING:kind=UNCERTAIN if p.kind==TREE else BUILDING
            elif (c.kind==UNCERTAIN and p.kind==TREE and support=='supported'
                and c.height_m is not None and hmin<=c.height_m<=100
                and c.area_m2 is not None and settings['min_area']<=c.area_m2<=settings['max_area']):
                kind=TREE
            out[i]=replace(c,kind=kind,score=p.score,bbox=p.bbox,source='multi_crown')
            continue
        r,c=int(p.y),int(p.x)
        measured=0<=r<H and 0<=c<W and valid[r,c] and hmin<=height[r,c]<=100
        roof=bool(measured and settings['filter'] and roof_like(height,rgb,valid,r,c,res,hmin,settings['strength']))
        # Unmatched image detections are retained for review; a good CHM
        # and a plausible image proposal can support red without an invented outline.
        kind=TREE if p.kind==TREE and support=='supported' and measured and not roof else UNCERTAIN
        extra.append(replace(p,kind=kind,height_m=float(height[r,c]) if measured else None,source='multi_height'))
    return out+extra,{'multi_height_matches':matched,'multi_height_conflicts':ambiguous,'multi_low_height':low}

def multiscale_analysis(img,path,chm,settings,cache,progress,predictor=None,native=None):
    if native is None:native=native_resolution(path)
    plan=scale_plan(*img.size,native)
    predictor=predictor or model_predictor()
    threshold=settings['threshold'];passes=[];w,h=img.size
    for i,(aw,ah,gsd) in enumerate(plan):
        progress(f'multi_{i+1}')
        key=('ai',file_key(path),aw,ah,PATCH)
        raw=cached_boxes(cache,key,lambda:img.resize((aw,ah),Image.Resampling.LANCZOS),PATCH,progress,predictor)
        passes.append([b.scaled(w/aw,h/ah) for b in clean_boxes(raw,aw,ah,threshold)])
    progress('multi_merge');clusters,duplicates,bridges=merge_scales(passes)
    progress('multi_appearance');points,stats=classify_clusters(img,clusters,threshold)
    stats.update(multi_passes=len(plan),multi_scales=[round(gsd*100,2) if gsd is not None else None for _,_,gsd in plan],
                 multi_dimensions=[[aw,ah] for aw,ah,_ in plan],multi_raw=sum(map(len,passes)),
                 multi_duplicates=duplicates,multi_bridges=bridges,multi_candidates=len(points))
    if not chm:return Result(points,stats)
    from treecount_crowns import auto_settings,segment_crowns
    progress('height');height,rgb,photo,tr,crs,res=read_scene(path,chm)
    # Use the same bounded height-aware presets as legacy crown segmentation.
    settings.update(auto_settings(height,rgb,photo,res,settings['params'][0]))
    crowns=segment_crowns(height,rgb,photo,res,settings['params'],settings['prominence'],
        settings['min_area'],settings['max_area'],settings['filter'],settings['strength'],progress=progress)
    mapped,missing=to_height_grid(points,path,tr,crs,*height.shape[::-1])
    progress('fusion')
    points,meta=fuse_height(mapped,crowns.points,height,rgb,photo,res,settings)
    stats.update(meta);stats.update(crowns.stats)
    result=project_results(Result(points,stats),path,tr,crs)
    result.points.extend(missing)
    result.stats['multi_outside_chm']=len(missing)
    return result
