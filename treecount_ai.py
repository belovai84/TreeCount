"""DeepForest + CHM fusion, independent of Qt; all inference is local.
The model proposes boxes, never pixel-accurate crown contours. Colors are
review categories, not calibrated probabilities. Coordinates use pixel edges.
"""
from dataclasses import dataclass, replace
from pathlib import Path
import math
import tempfile
import numpy as np
from PIL import Image
from treecount_engine import Candidate, TREE, UNCERTAIN, BUILDING, roof_like


@dataclass(frozen=True)
class Box:
    x1: float
    y1: float
    x2: float
    y2: float
    score: float

    @property
    def center(self):
        return (self.x1+self.x2)/2, (self.y1+self.y2)/2

    def scaled(self, sx, sy):
        return Box(self.x1*sx, self.y1*sy, self.x2*sx, self.y2*sy, self.score)

    def clipped(self, w, h):
        return Box(max(0,min(w,self.x1)),max(0,min(h,self.y1)),
                   max(0,min(w,self.x2)),max(0,min(h,self.y2)),self.score)

    @property
    def bounds(self):
        return self.x1,self.y1,self.x2,self.y2


@dataclass
class Result:
    points: list
    stats: dict


def analysis_dimensions(w,h,metres_per_pixel,target,max_pixels=20_000_000,max_side=8192):
    """Downsample only; avoid creating resolution that did not exist."""
    factor = min(1., metres_per_pixel/target, math.sqrt(max_pixels/(w*h)), max_side/max(w,h))
    return max(1,round(w*factor)),max(1,round(h*factor))


def grid_dimensions(w,h,grid_res,target,max_pixels=20_000_000,max_side=8192):
    # The CHM can be coarser than the source RGB, so allow denser RGB warp.
    factor = min(grid_res/target,math.sqrt(max_pixels/(w*h)),max_side/max(w,h))
    return max(1,round(w*factor)),max(1,round(h*factor))


def score_floor(threshold):
    return max(.10, threshold*.60)


def nms(boxes,w,h,threshold=.3,min_center=0.):
    """Greedy score-ranked suppression of overlapping/near-identical boxes."""
    boxes=[b.clipped(w,h) for b in boxes if np.isfinite((*b.bounds,b.score)).all() and 0<=b.score<=1]
    boxes=[b for b in boxes if b.x2>b.x1 and b.y2>b.y1]
    boxes.sort(key=lambda b:b.score, reverse=True)
    if not boxes: return []
    a=np.asarray([b.bounds for b in boxes],dtype=float)
    area=(a[:,2]-a[:,0])*(a[:,3]-a[:,1]); centers=(a[:,:2]+a[:,2:])/2
    active=np.arange(len(boxes)); kept=[]
    while active.size:
        i=active[0]; kept.append(boxes[int(i)]); rest=active[1:]
        if not rest.size: break
        lo=np.maximum(a[i,:2],a[rest,:2]); hi=np.minimum(a[i,2:],a[rest,2:])
        ov=np.prod(np.maximum(hi-lo,0),axis=1); iou=ov/(area[i]+area[rest]-ov)
        near=np.sum((centers[rest]-centers[i])**2,axis=1)<min_center**2
        active=rest[(iou<=threshold)&~near]
    return kept


def model_predictor():
    """Lazy model shared by all scale passes in one analysis; no new API."""
    model = None
    def predict(image,patch,progress=lambda _:None):
        nonlocal model
        if model is None:
            try:
                from deepforest import main
            except ImportError as e:
                raise RuntimeError('Optional DeepForest AI is unavailable. Use Crown analysis (RGB) on a selected metric forest area, or install the AI extra. / AI saknas: använd Kronanalys (bild) med valt metriskt skogsområde.') from e
            progress('model')
            model=main.deepforest(); model.load_model('weecology/deepforest-tree')
        progress('inference')
        w,h=image.size
        if min(w,h)<patch:
            padded=Image.new('RGB',(max(w,patch),max(h,patch)))
            padded.paste(image,(0,0)); image=padded
        with tempfile.TemporaryDirectory() as d:
            p=str(Path(d)/'tile.png'); image.save(p)
            result=model.predict_tile(path=p,patch_size=int(patch),patch_overlap=.25,iou_threshold=.3)
        if result is None: return []
        return [Box(float(r.xmin),float(r.ymin),float(r.xmax),float(r.ymax),float(r.score))
                for r in result.itertuples()]
    return predict

def deepforest_predict(image,patch,progress=lambda _:None):
    return model_predictor()(image,patch,progress)


def file_key(path):
    p=Path(path).resolve(); s=p.stat(); return str(p),s.st_size,s.st_mtime_ns


def cached_boxes(cache,key,make_image,patch,progress,predictor=deepforest_predict):
    if key in cache:
        progress('cached'); return cache[key]
    progress('prepare'); image=make_image(); result=predictor(image,patch,progress)
    # Raw results cached before user score threshold, so sensitivity changes
    # require no repeat model inference. Bound cache to three configurations.
    if len(cache)>=3: cache.pop(next(iter(cache)))
    cache[key]=result
    return result


def check_box(box,height,valid,photo_mask,min_height):
    """Height evidence for an AI box; distinguish low heights from missing data."""
    h,w=height.shape
    x1=max(0,int(math.floor(box.x1))); x2=min(w,int(math.ceil(box.x2)))
    y1=max(0,int(math.floor(box.y1))); y2=min(h,int(math.ceil(box.y2)))
    if x2<=x1 or y2<=y1: return 'outside'
    ps=photo_mask[y1:y2,x1:x2]
    if ps.mean()<.20: return 'outside'
    hs=height[y1:y2,x1:x2]; vs=valid[y1:y2,x1:x2]
    if vs.sum()<max(2,ps.sum()*.50): return 'missing'
    if np.mean(hs[vs]>=min_height)<.10: return 'low'
    cx,cy=box.center
    # Inner 60% avoids confirming a roof/field solely because a neighboring
    # crown overlaps the edge. Height at the center need not be the maximum.
    dx=(box.x2-box.x1)*.30; dy=(box.y2-box.y1)*.30
    ix1=max(x1,int(math.floor(cx-dx))); ix2=min(x2,int(math.ceil(cx+dx)))
    iy1=max(y1,int(math.floor(cy-dy))); iy2=min(y2,int(math.ceil(cy+dy)))
    core=height[iy1:iy2,ix1:ix2]; cv=valid[iy1:iy2,ix1:ix2]
    if not cv.size or cv.mean()<.50: return 'weak'
    return 'supported' if np.mean(core[cv]>=min_height)>=.20 else 'weak'


def fuse_boxes(boxes,height,rgb,photo_mask,peaks,res,params,score_threshold=.5,
               building_filter=True,strength=50):
    """One fused candidate per AI box; unsupported CHM peaks remain reviewable.
    Input boxes and peaks are expressed in the CHM pixel grid; peaks (r,c).
    """
    min_height,dist,_,_=params
    H,W=height.shape
    valid=photo_mask & np.isfinite(height) & np.isfinite(rgb).all(axis=0)
    boxes=nms([b for b in boxes if b.score>=score_floor(score_threshold)],W,H,
              threshold=.30,min_center=min(.75,dist*.5)/res)
    stats={'ai_boxes':len(boxes),'ai_low_height':0,'ai_outside':0,'height_only':0,'ai_confirmed':0}
    peaks=np.asarray(peaks,dtype=int).reshape(-1,2)
    peaks=np.asarray([(r,c) for r,c in peaks if 0<=r<H and 0<=c<W and valid[r,c]
                      and min_height<=height[r,c]<=100],dtype=int).reshape(-1,2)
    yy=peaks[:,0]+.5; xx=peaks[:,1]+.5
    covered=np.zeros(len(peaks),dtype=bool); claimed=np.zeros_like(covered)
    points=[]
    for box in boxes:
        support=check_box(box,height,valid,photo_mask,min_height)
        if support in ('low','outside'):
            stats['ai_low_height' if support=='low' else 'ai_outside']+=1
            continue
        cx,cy=box.center
        inside=(xx>=box.x1)&(xx<box.x2)&(yy>=box.y1)&(yy<box.y2)
        eligible=np.flatnonzero(inside&~claimed)
        shared=bool(inside.any() and not eligible.size)
        if eligible.size:
            j=eligible[np.argmin((xx[eligible]-cx)**2+(yy[eligible]-cy)**2)]
            px,py=float(xx[j]),float(yy[j]); claimed[j]=True
        else:
            px,py=cx,cy
        covered|=inside
        r,c=int(py),int(px)
        # Never put a cross outside valid orthophoto. If box center lies in a
        # masked hole, place it on the nearest valid photo pixel in its box.
        if not (0<=r<H and 0<=c<W and photo_mask[r,c]):
            x1,x2=max(0,int(box.x1)),min(W,int(math.ceil(box.x2)))
            y1,y2=max(0,int(box.y1)),min(H,int(math.ceil(box.y2)))
            iy,ix=np.nonzero(photo_mask[y1:y2,x1:x2]); ix=ix+x1; iy=iy+y1
            if not len(ix): stats['ai_outside']+=1; continue
            q=np.argmin((ix+.5-cx)**2+(iy+.5-cy)**2); c,r=int(ix[q]),int(iy[q]); px,py=c+.5,r+.5
        roof=building_filter and valid[r,c] and roof_like(height,rgb,valid,r,c,res,min_height,strength)
        if roof:
            # Strong AI and roof evidence conflict: preserve for review.
            kind=UNCERTAIN if box.score>=score_threshold else BUILDING
        elif box.score>=score_threshold and support=='supported' and not shared:
            kind=TREE; stats['ai_confirmed']+=1
        else:
            kind=UNCERTAIN
        points.append(Candidate(px,py,kind,box.score,box.bounds,'ai_height'))
    for i,(r,c) in enumerate(peaks):
        if covered[i]: continue
        roof=building_filter and roof_like(height,rgb,valid,r,c,res,min_height,strength)
        points.append(Candidate(c+.5,r+.5,BUILDING if roof else UNCERTAIN,None,None,'height_only'))
        stats['height_only']+=1
    return Result(points,stats)


def read_scene(path,chm_path):
    import rasterio
    from rasterio.warp import reproject,Resampling
    with rasterio.open(chm_path) as chm:
        a=chm.read(1,masked=True).astype('float32').filled(np.nan)
        tr,crs,res=chm.transform,chm.crs,abs(chm.res[0])
        if not crs or not crs.is_projected or crs.linear_units.lower() not in ('metre','meter','metres','meters','m'):
            raise ValueError('CHM needs a projected CRS in metres (e.g. UTM).')
        if not np.isclose(chm.res[0],chm.res[1],rtol=.01) or not np.isclose(tr.b,0) or not np.isclose(tr.d,0):
            raise ValueError('CHM requires square, unrotated pixels.')
    rgb=np.full((3,*a.shape),np.nan,dtype='float32'); mask=np.zeros(a.shape,dtype='uint8')
    with rasterio.open(path) as src:
        if not src.crs or src.count<3: raise ValueError('AI + 3D requires a georeferenced RGB orthophoto and CHM.')
        reproject(src.dataset_mask(),mask,src_transform=src.transform,src_crs=src.crs,
                  dst_transform=tr,dst_crs=crs,resampling=Resampling.nearest)
        for i in range(3):
            reproject(rasterio.band(src,i+1),rgb[i],dst_transform=tr,dst_crs=crs,
                      dst_nodata=np.nan,resampling=Resampling.average)
    photo=(mask>0)&np.isfinite(rgb).all(axis=0)
    if not (photo&np.isfinite(a)).any(): raise ValueError('Orthophoto and CHM have no valid overlap.')
    return a,rgb,photo,tr,crs,res


def find_peaks(height,valid,res,params):
    from scipy.ndimage import gaussian_filter
    from skimage.feature import peak_local_max
    h,d,s,_=params
    weights=gaussian_filter(valid.astype('float32'),s/res)
    smooth=np.divide(gaussian_filter(np.where(valid,height,0),s/res),weights,
                     out=np.zeros_like(height),where=weights>.5)
    return peak_local_max(smooth,min_distance=max(1,round(d/res)),threshold_abs=h,
                          exclude_border=False,p_norm=2)


def make_warped_image(path,tr,crs,w,h):
    import rasterio
    from rasterio.vrt import WarpedVRT
    from rasterio.enums import Resampling
    with rasterio.open(path) as src:
        with WarpedVRT(src,crs=crs,transform=tr,width=w,height=h,resampling=Resampling.average) as vrt:
            rgb=vrt.read([1,2,3],out_dtype='float32',masked=True).filled(0)
            mask=vrt.dataset_mask()>0
            rgb[:,~mask]=0
    return Image.fromarray(np.moveaxis(np.clip(rgb,0,255).astype('uint8'),0,-1),'RGB')


def project_results(result,path,tr,crs):
    import rasterio
    from rasterio.warp import transform
    if not result.points: return result
    # Batch transform markers, box corners and all crown boundary vertices.
    coords=[]; layouts=[]
    for p in result.points:
        start=len(coords); coords.append((p.x,p.y))
        if p.bbox:
            x1,y1,x2,y2=p.bbox; coords.extend([(x1,y1),(x2,y1),(x2,y2),(x1,y2)])
        rings=[]
        for ring in p.contours:
            idx=len(coords); coords.extend(ring); rings.append((idx,len(ring)))
        layouts.append((start,rings))
    XY=[tr*pt for pt in coords]; X,Y=zip(*XY)
    out=[]
    with rasterio.open(path) as src:
        if src.crs!=crs: X,Y=transform(crs,src.crs,list(X),list(Y))
        pix=[~src.transform*(x,y) for x,y in zip(X,Y)]
        for p,(start,rings) in zip(result.points,layouts):
            x,y=pix[start]
            if not (0<=x<src.width and 0<=y<src.height): continue
            bounds=None
            if p.bbox:
                corners=pix[start+1:start+5]; bx,by=zip(*corners)
                bounds=(max(0,min(bx)),max(0,min(by)),min(src.width,max(bx)),min(src.height,max(by)))
            contours=tuple(tuple((float(x),float(y)) for x,y in pix[idx:idx+n]) for idx,n in rings)
            out.append(replace(p,x=x,y=y,bbox=bounds,contours=contours))
    return Result(out,result.stats)


def scene_ai_boxes(path,chm,height,tr,crs,res,target,patch,cache,progress,predictor=deepforest_predict):
    from affine import Affine
    import rasterio
    H,W=height.shape
    aw,ah=grid_dimensions(W,H,res,target)
    with rasterio.open(path) as src:
        if src.crs==crs:
            native=max(abs(src.res[0]),abs(src.res[1]))
            if native>target: aw,ah=grid_dimensions(W,H,res,native)
    ai_tr=tr*Affine.scale(W/aw,H/ah)
    key=('fusion',file_key(path),file_key(chm),aw,ah,patch)
    raw=cached_boxes(cache,key,lambda:make_warped_image(path,ai_tr,crs,aw,ah),patch,progress,predictor)
    return [b.scaled(W/aw,H/ah) for b in raw],{'ai_width':aw,'ai_height':ah,'actual_gsd':max(W*res/aw,H*res/ah)}


def ai_hybrid_analysis(path,chm,params,target,patch,threshold,filter_on,strength,cache,progress,predictor=deepforest_predict):
    progress('height'); height,rgb,photo,tr,crs,res=read_scene(path,chm)
    boxes,metadata=scene_ai_boxes(path,chm,height,tr,crs,res,target,patch,cache,progress,predictor)
    progress('fusion')
    peaks=find_peaks(height,photo&np.isfinite(height),res,params)
    result=fuse_boxes(boxes,height,rgb,photo,peaks,res,params,threshold,filter_on,strength)
    result.stats.update(metadata)
    return project_results(result,path,tr,crs)


def ai_only_analysis(img,path,target,patch,threshold,cache,progress):
    # Non-georeferenced inputs use a bounded image scale rather than invented GSD.
    w,h=img.size; aw,ah=analysis_dimensions(w,h,1.,1.,max_side=4096)
    actual_gsd=None
    if Path(path).suffix.lower() in ('.tif','.tiff'):
        import rasterio
        try:
            with rasterio.open(path) as src:
                if src.crs and src.crs.is_projected and src.crs.linear_units.lower() in ('metre','meter','metres','meters','m'):
                    native=max(src.res); aw,ah=analysis_dimensions(w,h,native,target)
                    actual_gsd=max(w*native/aw,h*native/ah)
        except (ValueError,rasterio.errors.RasterioIOError): pass
    key=('ai',file_key(path),aw,ah,patch)
    raw=cached_boxes(cache,key,lambda:img.resize((aw,ah),Image.Resampling.LANCZOS),patch,progress)
    boxes=nms([b for b in raw if b.score>=score_floor(threshold)],aw,ah)
    points=[]
    for b in boxes:
        b=b.scaled(w/aw,h/ah); x,y=b.center
        points.append(Candidate(x,y,TREE if b.score>=threshold else UNCERTAIN,b.score,b.bounds,'ai'))
    stats={'ai_boxes':len(boxes),'ai_width':aw,'ai_height':ah}
    if actual_gsd is not None:stats['actual_gsd']=actual_gsd
    return Result(points,stats)
