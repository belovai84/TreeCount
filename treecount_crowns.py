"""Marker-controlled, height/RGB crown segmentation. Experimental; not a trained
crown contour model. Pure NumPy/SciPy core with optional DeepForest evidence.
All areas in m² and pixel coordinates refer to the CHM until projection.
"""
from collections import defaultdict
import heapq
import math
import numpy as np
from scipy import ndimage as ndi
from treecount_engine import Candidate,TREE,UNCERTAIN,BUILDING,roof_like
from treecount_ai import Result,nms,read_scene,scene_ai_boxes,project_results


def normalized_height(height,valid,sigma):
    weight=ndi.gaussian_filter(valid.astype('float32'),sigma)
    z=ndi.gaussian_filter(np.where(valid,height,0).astype('float32'),sigma)
    return np.divide(z,weight,out=np.zeros_like(z),where=weight>.45)


def rgb_edges(rgb,valid):
    """Color-gradient strength measured only between valid adjacent pixels."""
    color=np.nan_to_num(rgb,nan=0,posinf=0,neginf=0).astype('float32')/255.
    g=np.zeros(valid.shape,dtype='float32')
    for axis in (0,1):
        if axis==0:
            d=np.linalg.norm(color[:,1:,:]-color[:,:-1,:],axis=0)/np.sqrt(3)
            d*=valid[1:,:]&valid[:-1,:]
            g[1:,:]=np.maximum(g[1:,:],d);g[:-1,:]=np.maximum(g[:-1,:],d)
        else:
            d=np.linalg.norm(color[:,:,1:]-color[:,:,:-1],axis=0)/np.sqrt(3)
            d*=valid[:,1:]&valid[:,:-1]
            g[:,1:]=np.maximum(g[:,1:],d);g[:,:-1]=np.maximum(g[:,:-1],d)
    return ndi.gaussian_filter(g,.6)


def find_seeds(z,mask,res,min_height,spacing):
    """At most one seed per flat maximum plateau; each qualifying connected
    canopy component gets a seed even next to a higher disconnected crown."""
    r=max(1,int(round(spacing/res)))
    yy,xx=np.ogrid[-r:r+1,-r:r+1]; disk=xx*xx+yy*yy<=r*r
    mz=np.where(mask,z,-np.inf)
    maxima=mask&(z>=min_height)&(z>=ndi.maximum_filter(mz,footprint=disk,mode='constant',cval=-np.inf)-1e-5)
    peaks,n=ndi.label(maxima)
    seeds=[]
    for i,sl in enumerate(ndi.find_objects(peaks),1):
        if sl is None:continue
        rr,cc=np.where(peaks[sl]==i); rr+=sl[0].start;cc+=sl[1].start
        # center-most pixel on a plateau, never an off-plateau centroid
        v=z[rr,cc]; top=v>=v.max()-1e-5;rr=rr[top];cc=cc[top]
        j=np.argmin((rr-rr.mean())**2+(cc-cc.mean())**2)
        seeds.append((int(rr[j]),int(cc[j])))
    components,num=ndi.label(mask)
    represented={int(components[r,c]) for r,c in seeds}
    for k,sl in enumerate(ndi.find_objects(components),1):
        if sl is None or k in represented:continue
        local=np.where(components[sl]==k,z[sl],-np.inf)
        pos=np.unravel_index(int(np.argmax(local)),local.shape)
        if local[pos]>=min_height:
            seeds.append((pos[0]+sl[0].start,pos[1]+sl[1].start));represented.add(k)
    keep=np.zeros(num+1,dtype=bool)
    if represented:keep[list(represented)]=True
    return seeds,mask&keep[components]


def watershed_masked(z,mask,seeds,edge,edge_weight=1.2):
    """Deterministic marker-controlled watershed on inverse height + RGB edges.

    Flood only valid canopy pixels. A minimax path cost follows height valleys
    and RGB edges; equal-cost paths use a geodesic-distance tie breaker. Seed
    pixels are fixed so an adjacent higher seed cannot consume another seed.
    """
    H,W=mask.shape; n=H*W
    labels=np.zeros(n,dtype='int32'); maskflat=mask.ravel()
    cost=(-z+edge_weight*edge).ravel(); best=np.full(n,np.inf,dtype='float32')
    lengths=np.full(n,np.iinfo('int32').max,dtype='int32')
    queue=[]; fixed={}
    # Fix all markers before propagation; process priority queue lexicographically.
    for idx,(r,c) in enumerate(seeds,1):
        i=r*W+c
        if not maskflat[i] or i in fixed:continue
        fixed[i]=idx; best[i]=cost[i]; lengths[i]=0;heapq.heappush(queue,(float(cost[i]),0,idx,i))
    while queue:
        level,steps,idx,i=heapq.heappop(queue)
        if labels[i] or level>float(best[i]) or steps!=int(lengths[i]):continue
        labels[i]=idx;r,c=divmod(i,W)
        neighbors=[]
        if r:neighbors.append(i-W)
        if r+1<H:neighbors.append(i+W)
        if c:neighbors.append(i-1)
        if c+1<W:neighbors.append(i+1)
        for j in neighbors:
            if not maskflat[j] or labels[j] or j in fixed:continue
            v=float(cost[j]); nxt=max(level,v); distance=steps+1
            if nxt<float(best[j]) or (nxt==float(best[j]) and distance<int(lengths[j])):
                best[j]=nxt;lengths[j]=distance;heapq.heappush(queue,(nxt,distance,idx,j))
    return labels.reshape(H,W)


def merge_shallow_saddles(labels,z,edge,seeds,res,prominence,max_area,edge_weight=1.2):
    """Merge adjacent crowns whose lower treetop rises less than prominence
    above their connecting saddle. Strong color edges resist merging. Limit
    merged footprint so a long canopy strip cannot become one giant crown."""
    n=len(seeds); area=np.bincount(labels.ravel(),minlength=n+1).astype(float)*res*res
    peak=np.zeros(n+1); peak[1:]=[z[r,c] for r,c in seeds]
    parent=np.arange(n+1); root_seed=np.arange(n+1)
    def root(k):
        while parent[k]!=k:
            parent[k]=parent[parent[k]];k=int(parent[k])
        return k
    allkeys=[]; allvals=[]
    for a,b,za,zb,ea,eb in [(labels[:,:-1],labels[:,1:],z[:,:-1],z[:,1:],edge[:,:-1],edge[:,1:]),
                             (labels[:-1,:],labels[1:,:],z[:-1,:],z[1:,:],edge[:-1,:],edge[1:,:])]:
        m=(a>0)&(b>0)&(a!=b)
        if not m.any():continue
        lo=np.minimum(a[m],b[m]).astype('int64');hi=np.maximum(a[m],b[m]).astype('int64')
        allkeys.append(lo*(n+1)+hi);allvals.append(np.minimum(za[m],zb[m])-edge_weight*np.maximum(ea[m],eb[m]))
    merged=0
    if allkeys:
        keys=np.concatenate(allkeys); values=np.concatenate(allvals)
        unique,inv=np.unique(keys,return_inverse=True); saddles=np.full(len(unique),-np.inf)
        np.maximum.at(saddles,inv,values)
        for j in np.argsort(saddles)[::-1]:
            a,b=divmod(int(unique[j]),n+1);a,b=root(a),root(b)
            if a==b:continue
            if min(peak[a],peak[b])-saddles[j]>=prominence:continue
            if area[a]+area[b]>max_area:continue
            if peak[a]<peak[b]:a,b=b,a
            parent[b]=a;area[a]+=area[b];merged+=1
    lookup=np.arange(n+1,dtype='int32'); representatives={}; nextid=0
    representative_seeds=[]
    for i in range(1,n+1):
        k=root(i)
        if k not in representatives:
            nextid+=1;representatives[k]=nextid;representative_seeds.append(seeds[k-1])
        lookup[i]=representatives[k]
    return lookup[labels],representative_seeds,merged


def boundary_rings(region,x0=0,y0=0):
    """Trace exposed raster pixel edges. Closed rings at exact pixel edges;
    preserve holes, keep disconnected diagonal contacts as separate rings."""
    m=np.asarray(region,dtype=bool); pad=np.pad(m,1,constant_values=False)
    center=pad[1:-1,1:-1]; edges=set(); outgoing=defaultdict(set)
    def add(a,b):
        a=(a[0]+x0,a[1]+y0);b=(b[0]+x0,b[1]+y0);edges.add((a,b));outgoing[a].add(b)
    for direction,other in [('top',pad[:-2,1:-1]),('right',pad[1:-1,2:]),('bottom',pad[2:,1:-1]),('left',pad[1:-1,:-2])]:
        rr,cc=np.where(center&~other)
        for y,x in zip(rr.tolist(),cc.tolist()):
            if direction=='top':add((x,y),(x+1,y))
            elif direction=='right':add((x+1,y),(x+1,y+1))
            elif direction=='bottom':add((x+1,y+1),(x,y+1))
            else:add((x,y+1),(x,y))
    perimeter=len(edges);rings=[]
    dirs={(1,0):0,(0,1):1,(-1,0):2,(0,-1):3}
    while edges:
        a,b=min(edges);start=a;ring=[a,b]
        edges.remove((a,b));outgoing[a].remove(b)
        while b!=start:
            options=outgoing[b]
            if not options:break
            d=dirs[(b[0]-a[0],b[1]-a[1])]
            def order(c):
                nd=dirs[(c[0]-b[0],c[1]-b[1])];turn=(nd-d)%4
                return {1:0,0:1,3:2,2:3}[turn],c
            c=min(options,key=order);edges.remove((b,c));options.remove(c);a,b=b,c;ring.append(b)
        if len(ring)<4 or ring[-1]!=ring[0]:continue
        # Remove collinear points (does not change area).
        body=ring[:-1];simple=[]
        for i,p in enumerate(body):
            q=body[i-1];t=body[(i+1)%len(body)]
            if (p[0]-q[0])*(t[1]-p[1])!=(p[1]-q[1])*(t[0]-p[0]):simple.append(p)
        if len(simple)>=3:rings.append(tuple(simple+[simple[0]]))
    return tuple(rings),perimeter


def ai_matches(labels,boxes,threshold):
    """One detection supports at most one segment, never vetoes the others."""
    if not boxes:return {}
    H,W=labels.shape;areas=np.bincount(labels.ravel());out={}
    boxes=nms([b for b in boxes if b.score>=threshold],W,H,threshold=.3)
    for box in boxes:
        x1=max(0,int(math.floor(box.x1))); x2=min(W,int(math.ceil(box.x2)))
        y1=max(0,int(math.floor(box.y1))); y2=min(H,int(math.ceil(box.y2)))
        crop=labels[y1:y2,x1:x2]; ids,counts=np.unique(crop[crop>0],return_counts=True)
        if not len(ids):continue
        # Choose best intersection-over-union, not simply the largest label.
        union=areas[ids]+crop.size-counts; ious=counts/union; j=int(np.argmax(ious)); k=int(ids[j])
        if ious[j]>=.12 and counts[j]/areas[k]>=.25 and k not in out:out[k]=box
    return out


def segment_crowns(height,rgb,photo_mask,res,params,prominence=.65,min_area=1.5,max_area=150.,
                   building_filter=True,strength=50,boxes=None,ai_threshold=.25,progress=lambda _:None):
    if not np.isfinite(res) or res<=0:raise ValueError('Invalid CHM resolution.')
    if min_area<=0 or max_area<min_area or prominence<0:raise ValueError('Invalid crown settings.')
    if height.ndim!=2 or rgb.shape!=(3,*height.shape) or photo_mask.shape!=height.shape:raise ValueError('Invalid array shapes.')
    h,spacing,smooth,green=params
    valid=photo_mask.astype(bool)&np.isfinite(height)&np.isfinite(rgb).all(axis=0)
    # Preserve tall CHM values. Extreme values are review candidates, not clipped tree heights.
    height=np.where(valid,np.maximum(height,0),0).astype('float32')
    z=normalized_height(height,valid,smooth/res)
    mask=valid&(height>=max(.5,h*.55))&(z>=max(.6,h*.70))
    progress('seeds');seeds,mask=find_seeds(z,mask,res,h,spacing)
    stats={'crown_seeds':len(seeds),'crown_merged':0,'crown_removed_small':0,'crown_segments':0,'crown_ai_supported':0}
    if not seeds:return Result([],stats)
    edge=rgb_edges(rgb,valid)
    progress('watershed');labels=watershed_masked(z,mask,seeds,edge)
    labels,reps,merged=merge_shallow_saddles(labels,z,edge,seeds,res,prominence,max_area)
    stats['crown_merged']=merged;matches=ai_matches(labels,boxes,ai_threshold)
    progress('classify');points=[]
    for i,sl in enumerate(ndi.find_objects(labels),1):
        if sl is None:continue
        region=labels[sl]==i;r,c=reps[i-1]
        count=int(region.sum());area=count*res*res
        if area<min_area:stats['crown_removed_small']+=1;continue
        rings,perimeter=boundary_rings(region,sl[1].start,sl[0].start)
        if not rings:continue
        col=rgb[:,sl[0],sl[1]][:,region]; R,G,B=col
        green_share=float(np.mean((2*G>R+B)&(G>=.95*R)&(G>=.95*B)))
        values=z[sl][region];relief=float(z[r,c]-np.percentile(values,20))
        compactness=4*np.pi*count/max(1,perimeter*perimeter)
        plausible=area<=max_area and height[r,c]>=h and z[r,c]>=h and max(z[r,c],height[r,c])<=100 and (relief>=.25 or compactness>=.22)
        # Roof evidence from peak and centroid-nearest pixel, only two tests.
        rr,cc=np.where(region); j=np.argmin((rr-rr.mean())**2+(cc-cc.mean())**2)
        cr,cl=int(rr[j]+sl[0].start),int(cc[j]+sl[1].start)
        roof=False
        if building_filter and green_share<=.30+.0015*strength:
            roof=roof_like(height,rgb,valid,r,c,res,h,strength) or roof_like(height,rgb,valid,cr,cl,res,h,strength)
        ai=matches.get(i)
        if roof:
            # Strong green or AI evidence conflicts: preserve for review.
            kind=UNCERTAIN if green_share>=max(.35,green/100) or ai is not None else BUILDING
        elif plausible and green_share>=green/100:
            kind=TREE
        elif plausible and ai is not None:
            kind=TREE;stats['crown_ai_supported']+=1
        else:kind=UNCERTAIN
        points.append(Candidate(float(c+.5),float(r+.5),kind,ai.score if ai else None,
            ai.bounds if ai else None,'crown_ai' if ai else 'crown',rings,area,float(height[r,c])))
    stats['crown_segments']=len(points)
    if boxes is not None:stats['ai_boxes']=len(boxes)
    return Result(points,stats)


def crown_analysis(path,chm,params,prominence,min_area,max_area,building_filter,strength,
                   use_ai,target,patch,ai_threshold,cache,progress):
    progress('height');height,rgb,photo,tr,crs,res=read_scene(path,chm)
    boxes=None;meta={}
    if use_ai:boxes,meta=scene_ai_boxes(path,chm,height,tr,crs,res,target,patch,cache,progress)
    result=segment_crowns(height,rgb,photo,res,params,prominence,min_area,max_area,
                         building_filter,strength,boxes,ai_threshold,progress)
    result.stats.update(meta)
    return project_results(result,path,tr,crs)


def auto_settings(height,rgb,photo,res,min_height=2.):
    """Small, bounded scene-specific adjustments around the balanced preset.
    Count is never a target. Minimum tree height comes from the chosen inventory preset.
    The estimated scale is not a calibrated measure of true crown size.
    """
    from scipy.spatial import cKDTree
    default={'params':[float(min_height),1.5,.25,25.],'prominence':.75,'min_area':2.,'max_area':150.,'filter':True,'strength':70}
    # Sample at ~0.5 m, preserving the original grid for the actual analysis.
    stride=max(1,int(round(.5/res)),int(math.ceil(math.sqrt(height.size/1_500_000))))
    z=height[::stride,::stride]; r,g,b=rgb[:,::stride,::stride];step=res*stride
    ok=photo[::stride,::stride]&np.isfinite(z)&np.isfinite(r)&np.isfinite(g)&np.isfinite(b)
    foliage=ok&(z>=min_height)&(z<=100)&(g>r)&(g>=.95*b)&(2*g>r+b)
    if np.count_nonzero(foliage)<20:return default
    sample=normalized_height(np.where(ok,z,0),ok,max(.5,.4/step))
    # Green elevated maxima, sparse enough to estimate local peak spacing.
    peaks,_=find_seeds(sample,foliage,step,min_height,max(1.25,2*step))
    if len(peaks)<6:return default
    coords=np.asarray(peaks,dtype=float)*step
    distances=cKDTree(coords).query(coords,k=2)[0][:,1]
    local=distances[(distances>=step)&(distances<=12)]
    if len(local)<5:return default
    spacing=float(np.clip(np.median(local)*.6,1.25,2.25))
    spacing=round(spacing*4)/4
    prominence=float(np.clip(.75+(spacing-1.5)*.25,.55,1.05))
    default.update(params=[float(min_height),spacing,.25,25.],prominence=round(prominence,2),min_area=round(float(np.clip(2*(spacing/1.5)**2,1.5,4))*4)/4)
    return default


def adaptive_crown_analysis(path,chm,settings,cache,progress):
    progress('height');height,rgb,photo,tr,crs,res=read_scene(path,chm)
    progress('auto');chosen=auto_settings(height,rgb,photo,res,settings['params'][0]);settings.update(chosen)
    boxes=None;meta={}
    if settings['use_ai']:
        boxes,meta=scene_ai_boxes(path,chm,height,tr,crs,res,settings['target'],settings['patch'],cache,progress)
    result=segment_crowns(height,rgb,photo,res,settings['params'],settings['prominence'],settings['min_area'],settings['max_area'],settings['filter'],settings['strength'],boxes,settings['threshold'],progress)
    result.stats.update(meta);result.stats['auto_settings']=True
    return project_results(result,path,tr,crs)
