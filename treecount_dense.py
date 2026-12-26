"""Focused image-only detection. No height or true crown outlines are inferred.
Additional finds from shifted smaller windows are review candidates, never
automatic confirmations. Coordinate transforms always refer to the original photo.
"""
import math
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from treecount_ai import Box, Result, analysis_dimensions, cached_boxes, file_key, model_predictor
from treecount_area import polygon, inside
from treecount_engine import Candidate, TREE, UNCERTAIN
from treecount_multiscale import (native_resolution, clean_boxes,
    appearance, area, size, contains, intersection, iou, Cluster)

PATCH=800
GAP_PATCH=600
MAX_GAP_WINDOWS=16
TARGETS=(.06,.10,.15)
DEFAULT_CROWN_WIDTH_M=2.5

def crop_bounds(poly,w,h,native):
    x,y=zip(*poly)
    margin=math.ceil(10/native) if native else math.ceil(.12*max(max(x)-min(x),max(y)-min(y)))
    return (max(0,math.floor(min(x))-margin),max(0,math.floor(min(y))-margin),
            min(w,math.ceil(max(x))+margin),min(h,math.ceil(max(y))+margin))

def focused_plan(w,h,native):
    dims=[analysis_dimensions(w,h,native or 1,t) for t in (TARGETS if native else (1,2,4))]
    return [(aw,ah, max(native*w/aw,native*h/ah) if native else None)
            for aw,ah in dict.fromkeys(dims)]

def real_boxes(raw,w,h,threshold):
    return clean_boxes([b for b in raw if 0<=b.center[0]<w and 0<=b.center[1]<h],w,h,threshold)

def original_box(b,bounds,aw,ah):
    x,y,x2,y2=bounds
    b=b.scaled((x2-x)/aw,(y2-y)/ah)
    return Box(b.x1+x,b.y1+y,b.x2+x,b.y2+y,b.score)

def gap_windows(fine, poly, bounds, points):
    """Rank overlapping 600px windows by green textured pixels in the AOI
    outside existing crown cores. Use a downsampled index to bound memory.
    No texture-only detections: all proposals require a model detection.
    """
    w,h=fine.size; x,y,x2,y2=bounds
    sx,sy=w/(x2-x),h/(y2-y)
    gw,gh=max(1,math.ceil(w/8)),max(1,math.ceil(h/8))
    gx,gy=gw/w,gh/h
    rgb=np.asarray(fine.resize((gw,gh),Image.Resampling.BILINEAR),dtype=np.float32)
    R,G,B=rgb.transpose(2,0,1)
    green=(2*G>R+B+2)&(G>=.95*R)&(G>=.95*B)&(G>8)
    lum=.299*R+.587*G+.114*B
    texture=gaussian_filter(abs(lum-gaussian_filter(lum,1.)),1.)
    mask=Image.new('1',(gw,gh)); d=ImageDraw.Draw(mask)
    d.polygon([((a-x)*sx*gx,(b-y)*sy*gy) for a,b in poly],fill=1)
    for p in points:
        if not p.bbox:continue
        cx,cy=(p.x-x)*sx*gx,(p.y-y)*sy*gy
        # Exclude central portion, not the whole box: neighbouring crowns may overlap.
        rx=max(1,(p.bbox[2]-p.bbox[0])*sx*gx*.44)
        ry=max(1,(p.bbox[3]-p.bbox[1])*sy*gy*.44)
        d.ellipse((cx-rx,cy-ry,cx+rx,cy+ry),fill=0)
    priority=np.asarray(mask)&green&(texture>=1.0)
    # Half-overlap on a shifted grid, so crowns at old patch edges get new context.
    def starts(n):
        end=max(0,n-GAP_PATCH)
        return sorted(set([0,end]+list(range(GAP_PATCH//4,end,GAP_PATCH//2))))
    windows=[]
    for a in starts(w):
        for b in starts(h):
            c,e=min(w,a+GAP_PATCH),min(h,b+GAP_PATCH)
            ix,iy,ix2,iy2=int(a*gx),int(b*gy),math.ceil(c*gx),math.ceil(e*gy)
            score=int(priority[iy:iy2,ix:ix2].sum())
            if score>=max(4,.025*(ix2-ix)*(iy2-iy)):windows.append((score,(a,b,c,e),(ix,iy,ix2,iy2)))
    # Greedy coverage, discouraging several windows over the same gap.
    chosen=[]
    for _ in range(min(MAX_GAP_WINDOWS,len(windows))):
        ranked=[(int(priority[j:l,i:k].sum()),box,idx) for _,box,idx in windows
                for i,j,k,l in [idx]]
        score,box,idx=max(ranked)
        if score<4:break
        chosen.append(box);i,j,k,l=idx;priority[j:l,i:k]=False
        windows=[row for row in windows if row[1]!=box]
        if not windows:break
    return chosen

def min_width(passes,native,metres):
    """Minimum short side of the AI box, not a measured physical crown.
    If no GSD, use a conservative relative size from the reference scale.
    """
    if native is not None:return metres/native
    reference=passes[min(1,len(passes)-1)]
    samples=[size(b) for b in reference if b.score>=.30]
    if not samples:samples=[size(b) for b in reference]
    return max(2.,float(np.median(samples))*.45) if samples else 2.

def comparable(a,b):
    # A branch inside a large crown is not independent confirmation.
    ratio=min(area(a),area(b))/max(area(a),area(b),1e-9)
    d=math.dist(a.center,b.center)
    return ratio>=.40 and (iou(a,b)>=.48 or
        (d<=.43*min(size(a),size(b)) and intersection(a,b)>=.45*min(area(a),area(b))))

def fragment_of(a,b):
    return (area(a)<.56*area(b) and intersection(a,b)>=.76*area(a)
            and contains(b,*a.center))

def bridge(b,known):
    covered=[k for k in known if area(b)>1.35*area(k) and contains(b,*k.center)
             and intersection(b,k)>=.55*area(k)]
    return any(not comparable(a,c) for i,a in enumerate(covered) for c in covered[i+1:])

def crown_groups(passes,minimum,threshold,order=None):
    """Merge geometrically comparable whole-crown proposals. The middle scale
    anchors the result; finer observations cannot multiply known crowns.
    Fragments never count as cross-scale corroboration. A broad box cannot
    swallow two previously distinguished crowns.
    """
    groups=[]; too_small=fragments=duplicates=bridges=0
    for j in (order if order is not None else range(len(passes))):
        for b in sorted(passes[j],key=lambda q:(-q.score,-area(q))):
            if size(b)<minimum:
                too_small+=1;continue
            local=[c for c in groups if intersection(c.box,b)>0]
            if bridge(b,[c.box for c in local]):
                bridges+=1;continue
            matches=[c for c in local if comparable(c.box,b)]
            if matches:
                best=max(matches,key=lambda c:iou(c.box,b))
                best.add(b,j);duplicates+=1;continue
            if any(fragment_of(b,c.box) for c in local):
                fragments+=1;continue
            # A larger well-scored whole-crown prediction can replace a single
            # uncorroborated inner fragment. Never replace a supported crown
            # or merge a pair of distinguishable crowns.
            inner=[c for c in local if fragment_of(c.box,b)]
            if len(inner)==1 and len(inner[0].scales)==1 and b.score>=max(threshold,inner[0].score*.8):
                groups.remove(inner[0]);fragments+=1
            groups.append(Cluster(b,{j},b.score))
    # Late outer boxes may reveal that two same-view predictions were pieces
    # of one crown. Avoid swallowing supported neighbours.
    rank=sorted(groups,key=lambda c:(-len(c.scales),-area(c.box),-c.score))
    kept=[]
    for c in rank:
        if len(c.scales)==1 and any(fragment_of(c.box,k.box) for k in kept):
            fragments+=1;continue
        kept.append(c)
    return kept,{'small':too_small,'fragments':fragments,'duplicates':duplicates,'bridges':bridges}

def classify_main(img,groups,threshold,reference):
    points=[];weak=0
    for c in groups:
        b=c.box;ev=appearance(img,b)
        supported=len(c.scales)>=2
        # A low-scoring single-scale proposal is not enough for review.
        single_floor=max(threshold,.30)
        if ev.coverage<.65 or ev.weak or (not supported and c.score<single_floor):
            weak+=1;continue
        if not supported and reference not in c.scales and not ev.strong:
            weak+=1;continue
        high_single=(reference in c.scales and c.score>=max(threshold,.60) and ev.strong)
        red=(supported and c.score>=threshold and not ev.weak) or high_single
        points.append(Candidate(*b.center,TREE if red else UNCERTAIN,c.score,b.bounds,'dense_consensus'))
    return points,weak

def extra_candidates(img,passes,points,poly,threshold,minimum,distinct_scales):
    """Require two distinct inference scales for a new yellow candidate.
    If only one effective image resolution exists, require a strong single
    prediction, not repeated/synthetic evidence. No arbitrary tree-count cap.
    """
    groups,stats=crown_groups(passes,minimum,threshold)
    known=[Box(*p.bbox,p.score or 0.) for p in points if p.bbox]
    extra=[];rejected=0
    for c in sorted(groups,key=lambda c:(-len(c.scales),-c.score)):
        b=c.box
        if not inside(poly,*b.center):continue
        if (len(c.scales)<2 and (distinct_scales>1 or c.score<max(threshold,.65))):
            rejected+=1;continue
        if any(comparable(b,k) or fragment_of(b,k) or fragment_of(k,b) for k in known) or bridge(b,known):
            rejected+=1;continue
        ev=appearance(img,b)
        if ev.coverage<.75 or ev.green<.30 or ev.texture<1.5 or ev.aspect<.40 or c.score<max(.25,threshold*.85):
            rejected+=1;continue
        extra.append(Candidate(*b.center,UNCERTAIN,c.score,b.bounds,'dense_gap'))
        known.append(b)
    return extra,rejected,stats

def dense_analysis(img,path,settings,cache,progress,predictor=None,native=None):
    poly=polygon(settings['analysis_area'],*img.size)
    requested_width=float(settings.get('dense_min_width',DEFAULT_CROWN_WIDTH_M))
    if not math.isfinite(requested_width) or not .5<=requested_width<=12:raise ValueError('Invalid minimum crown width.')
    settings.update(dense_policy='crown_consensus',dense_min_width=requested_width)
    if native is None:native=native_resolution(path)
    bounds=crop_bounds(poly,*img.size,native)
    x,y,x2,y2=bounds; w,h=x2-x,y2-y
    plan=focused_plan(w,h,native)
    predictor=predictor or model_predictor()
    threshold=settings['threshold']; passes=[]
    # Distinct geometry, not an artificial upsample of the native raster.
    for i,(aw,ah,gsd) in enumerate(plan):
        progress(f'multi_{i+1}')
        key=('dense092',file_key(path),bounds,aw,ah,PATCH)
        raw=cached_boxes(cache,key,lambda:img.resize((aw,ah),Image.Resampling.LANCZOS,box=bounds),PATCH,progress,predictor)
        passes.append([original_box(b,bounds,aw,ah) for b in real_boxes(raw,aw,ah,threshold)])
    minimum=min_width(passes,native,requested_width)
    reference=min(1,len(plan)-1)
    order=[reference]+[i for i in reversed(range(len(plan))) if i!=reference]
    progress('multi_merge')
    groups,mainstats=crown_groups(passes,minimum,threshold,order)
    progress('multi_appearance')
    points,weak=classify_main(img,groups,threshold,reference)
    # Use two realistic scales, with a larger context than the old 400 px
    # patches at 3 cm. Single-resolution inputs cannot fabricate agreement.
    gap_plan=plan[:2]; gap_passes=[]; total_windows=0
    for aw,ah,_ in gap_plan:
        scene=img.resize((aw,ah),Image.Resampling.LANCZOS,box=bounds)
        progress('dense_gaps')
        windows=gap_windows(scene,poly,bounds,points)
        total_windows+=len(windows);found=[]
        for tile in windows:
            progress('dense_gaps')
            a,b,c,d=tile; patch=scene.crop(tile)
            raw=predictor(patch,GAP_PATCH,lambda _:None)
            for q in real_boxes(raw,*patch.size,threshold):
                cx,cy=q.center
                if (a>0 and cx<12 or b>0 and cy<12 or c<aw and cx>c-a-12 or d<ah and cy>d-b-12):continue
                translated=Box(q.x1+a,q.y1+b,q.x2+a,q.y2+b,q.score)
                found.append(original_box(translated,bounds,aw,ah))
        gap_passes.append(found)
    extra,rejected,gapstats=extra_candidates(img,gap_passes,points,poly,threshold,minimum,len(gap_plan))
    scoped=[p for p in points if inside(poly,p.x,p.y)]
    stats=dict(multi_passes=len(plan),multi_scales=[round(g*100,2) if g is not None else None for _,_,g in plan],
                 multi_dimensions=[[a,b] for a,b,_ in plan],multi_raw=sum(map(len,passes)),
                 multi_duplicates=mainstats['duplicates']+gapstats['duplicates'],
                 multi_bridges=mainstats['bridges']+gapstats['bridges'],multi_candidates=len(scoped),
                 dense_windows=total_windows,dense_extra=len(extra),dense_rejected=rejected,
                 dense_small=mainstats['small']+gapstats['small'],dense_fragments=mainstats['fragments']+gapstats['fragments'],
                 dense_weak=weak, dense_min_width_m=settings.get('dense_min_width',DEFAULT_CROWN_WIDTH_M) if native else None,
                 dense_min_width_px=round(minimum,2),dense_gap_scales=len(gap_plan))
    return Result(scoped+extra,stats)

def scope_matches(settings, poly):
    if not settings or settings.get('mode') not in ('DENSE','RGB'):return True
    return tuple(map(tuple,settings.get('analysis_area',())))==tuple(map(tuple,poly))
