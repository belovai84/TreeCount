"""Experimental, local visible-crown proposals for selected forest on RGB ortho.
This is image processing, not a trained model or measured crown geometry.
The response is not a probability, and hidden/split crowns remain ambiguous.
"""
import math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from treecount_area import polygon, inside
from treecount_ai import Result
from treecount_engine import Candidate, TREE, UNCERTAIN
from treecount_multiscale import native_resolution

DEFAULT_SPACING=2.5
LEGACY_POLICY='visible_crown_v1'
RECOVERY_POLICY='visible_crown_v2'
SEGMENT_POLICY='visible_crown_v3'
REVIEW_POLICY='visible_crown_v4'
GAP_POLICY='visible_crown_v5'
SIGMAS_M=(1.,1.4,2.,2.8,4.)
MAX_PIXELS=3_000_000

def dimensions(w,h,native):
    gsd=max(.10,native,math.sqrt(w*h*native**2/MAX_PIXELS))
    if gsd>.25:raise ValueError('Selected area is too large or image too coarse for RGB crown analysis. Use a smaller area and a detailed metric orthophoto.')
    # Round down to cap memory, without artificial upsampling.
    return max(1,int(w*native/gsd)),max(1,int(h*native/gsd))

def detect(rgb, selected, gsd, spacing=DEFAULT_SPACING, progress=lambda _:None, *, recovery=False, details=None, segmentation=False):
    """Find compact bright local responses over several physical crown scales,
    then reject low vegetation/texture, and suppress nearby competing peaks.
    All distances use the sampled ground scale. No assumed number of trees.
    """
    if not math.isfinite(gsd) or not .01<=gsd<=.26:raise ValueError('Invalid working ground resolution.')
    if not math.isfinite(spacing) or not 1.5<=spacing<=5:raise ValueError('Invalid crown spacing.')
    a=np.asarray(rgb,dtype=np.float32)
    R,G,B=a[:,:,:3].transpose(2,0,1)
    valid=np.any(a[:,:,:3]>3,axis=-1)
    if a.shape[2]==4:valid &= a[:,:,3]>200
    selected=np.asarray(selected,dtype=bool)&valid
    if not selected.any():return [],0,0
    vf=valid.astype('float32')
    green=(2*G>R+B+4)&(G>=.98*R)&(G>=.98*B)&(G>8)&valid
    gf=green.astype('float32')
    lum=.299*R+.587*G+.114*B
    def avg(z,s):return ndi.gaussian_filter(z,s,truncate=3)
    def norm(z,s):return avg(z,s)/np.maximum(.01,avg(vf,s))
    def smooth(s):return norm(lum*vf,s)
    texture=norm(abs(lum-smooth(.2/gsd))*vf,.6/gsd)
    core=norm(gf,.8/gsd)
    # Calculate responses over the entire buffered crop; applying the polygon
    # before peak detection would create artificial peaks along its edges.
    responses=[]; masks=[]
    for i,s in enumerate(SIGMAS_M):
        progress('rgb_scales')
        sig=s/gsd
        v=smooth(sig)
        dxx=ndi.gaussian_filter(v,.9,order=(0,2))*sig**2
        dyy=ndi.gaussian_filter(v,.9,order=(2,0))*sig**2
        dxy=ndi.gaussian_filter(v,.9,order=(1,1))*sig**2
        t=(dxx+dyy)/2
        d=np.sqrt(((dxx-dyy)/2)**2+dxy*dxy)
        roundness=np.clip((-t-d)/np.maximum(1e-4,-t+d),0,1)
        # Both eigenvalues must be negative for a locally dome-like maximum;
        # flat/linear features are not enough.
        roundness[t+d>=0]=0
        response=np.maximum(0,v-smooth(sig*1.6))*np.sqrt(roundness)
        responses.append(response)
        masks.append(selected&(norm(gf,sig)>=.55)&(core>=.65)&(avg(vf,sig*1.5)>=.85)&(texture>=5))
    raw=[]
    for j,(s,r) in enumerate(zip(SIGMAS_M,responses)):
        peaks=(r==ndi.maximum_filter(r,size=2*max(1,round(s/gsd*.7))+1))&(r>=1.5)&masks[j]
        if j:peaks &= r>=responses[j-1]
        if j<len(SIGMAS_M)-1:peaks &= r>=responses[j+1]
        yy,xx=np.nonzero(peaks)
        raw.extend((float(r[y,x]),int(x),int(y),s,bool(r[y,x]>=3.5 and core[y,x]>=.8 and texture[y,x]>=6)) for x,y in zip(xx,yy))
    # Spatial hash bounds duplicate checking; crown response sets suppression
    # radius, while user spacing keeps branch fragments from multiplying.
    progress('rgb_merge')
    cell=max(spacing,1.8*max(SIGMAS_M))/gsd
    cells={};kept=[]
    for p in sorted(raw,reverse=True):
        val,x,y,s,strong=p;ix,iy=int(x//cell),int(y//cell)
        neighbours=(q for a in range(ix-1,ix+2) for b in range(iy-1,iy+2) for q in cells.get((a,b),()))
        if any(math.hypot(x-X,y-Y)*gsd<max(spacing,.9*(s+S)) for _,X,Y,S,_ in neighbours):continue
        kept.append(p);cells.setdefault((ix,iy),[]).append(p)
    if not recovery:
        return kept,len(raw),len(raw)-len(kept)

    # Complement the original absolute-brightness detector with a local
    # foliage signal: log brightness reduces illumination bias, normalized
    # green chroma and fine texture support dark but visibly structured crowns.
    # A dark hole by itself never constitutes positive crown evidence.
    progress('rgb_recover')
    local_lum=smooth(.6/gsd)
    # Include bluish-green foliage (e.g. shaded conifers) while
    # still requiring green-over-red response and structured surfaces.
    loose_green=(((2*G>R+B+2)&(G>=.93*B)&(G>=R)) |
                 ((G>R*1.08+2)&(G>=.80*B)&(B>R))) & (G>8) & valid
    lg=loose_green.astype('float32')
    loose_core=norm(lg,.8/gsd)
    chroma=100*np.maximum(2*G-R-B,1.3*(G-R))/np.maximum(15,R+G+B+15)
    rel_texture=100*texture/(local_lum+12)
    texture_signal=np.clip(rel_texture,0,45)
    appearance=35*np.log1p(lum/10)+.75*np.clip(chroma,0,35)+.30*np.clip(rel_texture,0,45)
    # Free the full-scale baseline buffers before allocating alternatives.
    del responses,masks
    proposals=[]
    scales=(.85,1.25,1.8,2.6)
    for channel,signal,threshold in (('contrast',appearance,1.15),('texture',texture_signal,1.3)):
        v_signal=signal*vf
        previous=None
        for s in scales:
            sig=s/gsd
            v=norm(v_signal,sig)
            broad=norm(v_signal,sig*1.6)
            dxx=ndi.gaussian_filter(v,.9,order=(0,2))*sig**2
            dyy=ndi.gaussian_filter(v,.9,order=(2,0))*sig**2
            dxy=ndi.gaussian_filter(v,.9,order=(1,1))*sig**2
            t=(dxx+dyy)/2
            d=np.sqrt(((dxx-dyy)/2)**2+dxy*dxy)
            roundness=np.clip((-t-d)/np.maximum(1e-4,-t+d),0,1)
            roundness[t+d>=0]=0
            response=np.maximum(0,v-broad)*np.sqrt(roundness)
            greenness=norm(lg,sig)
            eligible=(selected & (greenness>=.58) & (loose_core>=.63) &
                      (avg(vf,sig*1.5)>=.92) & (texture>=3.5) &
                      (rel_texture>=6.) & (local_lum>=10) &
                      (roundness>=.25))
            peaks=(response==ndi.maximum_filter(response,size=2*max(1,round(sig*.8))+1)) & (response>=threshold) & eligible
            yy,xx=np.nonzero(peaks)
            for x,y in zip(xx,yy):
                # Prefer compact, cross-scale supported proposals. Use adjacent
                # scales as evidence, not as multiple votes for a tree.
                if previous is not None and previous[y,x]<.30*response[y,x]:continue
                proposals.append((float(response[y,x]/threshold),int(x),int(y),s,channel))
            previous=response

    # Reconsider a previously suppressed brightness peak only if it is strong
    # and has separate evidence at a nearby scale/centre.
    # Keep baseline centres unchanged to make A/B comparisons straightforward.
    for val,x,y,s,strong in raw:
        if strong:proposals.append((val/3.5,x,y,s,'separation'))
    # Smooth only at the scale of a small crown, not at branch level.
    split_lum=smooth(.55/gsd)
    split_texture=norm(texture_signal*vf,.65/gsd)
    added={}
    # Reuse a spatial hash: mandatory centre spacing applies across detectors.
    # If two hypotheses overlap appreciably, require a visible valley between
    # their centres. No fixed density or target count is imposed.
    def separated(p,q,field,drop):
        x,y=p[1:3];X,Y=q[1:3]
        n=max(5,int(math.hypot(x-X,y-Y)))
        xs=np.linspace(x,X,n);ys=np.linspace(y,Y,n)
        profile=ndi.map_coordinates(field,[ys,xs],order=1,mode='nearest')
        # Exclude the end regions; reject monotone slopes and shared domes.
        middle=profile[max(1,n//4):min(n-1,3*n//4+1)]
        return bool(middle.size and min(float(profile[0]),float(profile[-1]))-float(middle.min())>=drop)
    for value,x,y,s,channel in sorted(proposals,reverse=True):
        ix,iy=int(x//cell),int(y//cell)
        neighbours=[q for i in range(ix-1,ix+2) for j in range(iy-1,iy+2) for q in cells.get((i,j),())]
        ok=True
        for q in neighbours:
            _,X,Y,S,_=q
            dist=math.hypot(x-X,y-Y)*gsd
            if dist<max(spacing,.55*(s+S)):ok=False;break
            if dist<max(spacing*1.4,.9*(s+S)):
                p=(value,x,y,s,False)
                # A strong luminance saddle OR a clear foliage-texture saddle
                # supports separate centres. Texture-only points require the
                # texture saddle, not a dark shadow between unrelated branches.
                illum=separated(p,q,split_lum,max(2.,.06*min(split_lum[y,x],split_lum[Y,X])))
                tex=separated(p,q,split_texture,2.)
                if not (tex if channel=='texture' else illum or tex):ok=False;break
        if not ok:continue
        # Reject the secondary hypotheses on thin/poorly vegetated areas even
        # when previously suppressed by the original broad-radius rule.
        if loose_core[y,x]<.63 or texture[y,x]<3.5 or rel_texture[y,x]<6:continue
        p=(value,x,y,s,False)
        kept.append(p);cells.setdefault((ix,iy),[]).append(p)
        added[(x,y)]=channel
    segment_outlines={};segment_removed=segment_added=0
    if segmentation:
        from treecount_rgb_segments import reconcile
        # Smooth appearance at a physical scale: suppress leaf-level noise
        # while retaining boundaries between adjacent visible crown cores.
        field=norm(appearance*vf,.45/gsd)
        texture_field=norm(texture_signal*vf,.45/gsd)
        core_valid=valid & (loose_core>=.40) & (local_lum>=10)
        kept,segment_outlines,segment_removed,segment_added=reconcile(
            kept,proposals,{'appearance':field,'texture':texture_field},
            core_valid,gsd,spacing,added,progress)
    if details is not None:
        details.update(segment_outlines=segment_outlines,segment_removed=segment_removed,
                       segment_added=segment_added)
        details.update(recovery_sources=added,recovery_raw=len(proposals),
                       recovery_added=len(added),baseline_raw=len(raw))
    raw_count=len(raw)+len(proposals)
    return kept,raw_count,raw_count-len(kept)

def rgb_analysis(img,path,settings,progress=lambda _:None,native=None):
    if native is None:native=native_resolution(path)
    if native is None or not math.isfinite(native) or native<=0:
        raise ValueError('RGB crown analysis requires a metric GeoTIFF with known ground scale.')
    poly=polygon(settings['analysis_area'],*img.size)
    spacing=float(settings.get('rgb_spacing',DEFAULT_SPACING))
    if not math.isfinite(spacing) or not 1.5<=spacing<=5:raise ValueError('Invalid crown spacing.')
    X,Y=zip(*poly);m=math.ceil(10/native)
    a,b,c,d=max(0,math.floor(min(X))-m),max(0,math.floor(min(Y))-m),min(img.width,math.ceil(max(X))+m),min(img.height,math.ceil(max(Y))+m)
    w,h=dimensions(c-a,d-b,native)
    sx,sy=(c-a)/w,(d-b)/h
    gsd=max(sx,sy)*native
    progress('prepare')
    crop=img.resize((w,h),Image.Resampling.LANCZOS,box=(a,b,c,d))
    mask=Image.new('1',(w,h));ImageDraw.Draw(mask).polygon([((x-a)/sx,(y-b)/sy) for x,y in poly],fill=1)
    policy=settings.get('rgb_policy',RECOVERY_POLICY)
    if policy not in (LEGACY_POLICY,RECOVERY_POLICY,SEGMENT_POLICY,REVIEW_POLICY,GAP_POLICY):raise ValueError('Unknown RGB crown policy.')
    details={}
    kept,raw,suppressed=detect(crop,mask,gsd,spacing,progress,recovery=policy!=LEGACY_POLICY,details=details,segmentation=policy in (SEGMENT_POLICY,REVIEW_POLICY,GAP_POLICY))
    added=details.get('recovery_sources',{})
    points=[];review_stats={}
    scoped=[p for p in kept if inside(poly,a+(p[1]+.5)*sx,b+(p[2]+.5)*sy)]
    # Include neighbours just beyond the polygon, but do not change output scope.
    decisions={}
    if policy in (REVIEW_POLICY,GAP_POLICY):
        from treecount_rgb_review import review_candidates
        original=[(a+(x+.5)*sx,b+(y+.5)*sy,s,strong) for _,x,y,s,strong in scoped]
        context=[(a+(x+.5)*sx,b+(y+.5)*sy,s,True) for p in kept for _,x,y,s,strong in (p,) if not inside(poly,a+(x+.5)*sx,b+(y+.5)*sy)]
        decisions,resolution=review_candidates(img,original+context,native,progress)
        review_stats={'rgb_review_checked':len(decisions),'rgb_review_promoted':sum(q.verdict=='promote' for q in decisions.values()),'rgb_review_rejected':sum(q.verdict=='reject' for q in decisions.values()),'rgb_review_gsd_cm':round(resolution*100,2)}
    for i,(_,x,y,_,strong) in enumerate(scoped):
        xx,yy=a+(x+.5)*sx,b+(y+.5)*sy
        if not inside(poly,xx,yy):continue
        source='rgb_recovery_'+added[(x,y)] if (x,y) in added else 'rgb_crown'
        decision=decisions.get(i)
        if decision and decision.verdict=='reject':continue
        if decision and decision.verdict=='promote':
            strong=True;source='rgb_review_'+decision.field
        rings=tuple(tuple((a+u*sx,b+v*sy) for u,v in ring) for ring in details.get('segment_outlines',{}).get((x,y),()))
        points.append(Candidate(xx,yy,TREE if strong else UNCERTAIN,source=source,contours=rings))
    gap_stats={}
    if policy==GAP_POLICY:
        from treecount_rgb_gaps import recover_gaps
        # Preserve the reviewed baseline. Consider its original centres as
        # competition even if an uncertain one was rejected during review.
        context=[(x,y,s,strong) for _,x,y,s,strong in kept]
        recovered,proposed,checked,resolution=recover_gaps(
            img,crop,mask,gsd,native,(a,b),(sx,sy),context,poly,spacing,progress)
        for X,Y,s,field in recovered:
            if inside(poly,X,Y):
                points.append(Candidate(X,Y,UNCERTAIN,source='rgb_gap_'+field))
        gap_stats={'rgb_gap_proposals':proposed,'rgb_gap_checked':checked,
                   'rgb_gap_added':len(recovered),'rgb_gap_gsd_cm':round(resolution*100,2)}
    settings.update(rgb_policy=policy,rgb_spacing=spacing)
    return Result(points,{'rgb_raw':raw,'rgb_suppressed':suppressed,'rgb_gsd_cm':round(gsd*100,2),'rgb_candidates':len(points),'rgb_recovery':sum(p.source.startswith('rgb_recovery_') for p in points), 'rgb_segment_outlines':sum(bool(p.contours) for p in points),'rgb_segment_removed':details.get('segment_removed',0),'rgb_segment_added':details.get('segment_added',0),**review_stats,**gap_stats})
