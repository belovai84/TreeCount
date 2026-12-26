"""Experimental search for additional visible crowns in unoccupied RGB gaps.

Two separate stages: find compact vegetation/texture islands over physically
scaled neighbourhoods in the bounded working raster, then inspect candidate
locations in the original image. Existing centres are never moved, deleted or
promoted here. No target count, model weights, or invented tree density.
"""
import math
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from treecount_rgb_review import review_candidates
from treecount_area import inside

# Radii of compact core evidence, not measured canopy radii.
RADII=(.8,1.15,1.6,2.25,3.0)
MAX_REVIEW_PER_M2=0.20  # workload guard, NOT a tree density estimate
MAX_REVIEW=500

def proposals(rgb,selected,gsd,existing,spacing,progress=lambda _:None):
    """Existing tuples (x,y,scale,strong) use working pixel centres.
    Return ranked, independent gap proposals (score,x,y,estimated core radius).
    """
    if not math.isfinite(gsd) or not .01<=gsd<=.26:raise ValueError('Invalid gap resolution.')
    if not math.isfinite(spacing) or not 1.5<=spacing<=5:raise ValueError('Invalid gap spacing.')
    a=np.asarray(rgb,dtype=np.float32)
    R,G,B=a[:,:,:3].transpose(2,0,1)
    valid=np.any(a[:,:,:3]>3,axis=-1)
    if a.shape[2]==4:valid &= a[:,:,3]>200
    selected=np.asarray(selected,dtype=bool)&valid
    if not selected.any():return []
    vf=valid.astype(np.float32)
    green=(((2*G>R+B+2)&(G>=.93*B)&(G>=R)) |
           ((G>R*1.08+2)&(G>=.80*B)&(B>R))) & (G>8) & valid
    lum=.299*R+.587*G+.114*B
    def smooth(z,m):
        s=max(.65,m/gsd)
        return ndi.gaussian_filter(z*vf,s,truncate=3)/np.maximum(.01,ndi.gaussian_filter(vf,s,truncate=3))
    # Two distinct frequency bands: fine leaf texture and coarser branching
    # structure. Relative texture makes the signal less sensitive to shade.
    fine=smooth(abs(lum-smooth(lum,.18)),.30)
    coarse=smooth(abs(smooth(lum,.24)-smooth(lum,.85)),.35)
    relative=100*fine/(smooth(lum,.40)+12)
    chroma=100*np.maximum(2*G-R-B,1.3*(G-R))/np.maximum(15,R+G+B+15)
    foliage=smooth(green.astype(np.float32),.65)
    # No proposals over existing centres. The full valid image remains in all
    # filtering operations so polygon or exclusion edges cannot create domes.
    occupied=np.zeros(valid.shape,dtype=bool)
    xy=np.array([(p[0],p[1]) for p in existing],float).reshape(-1,2)
    index=cKDTree(xy) if len(xy) else None
    if index is not None:
        for x,y in xy:
            i,j=round(x),round(y)
            if 0<=i<valid.shape[1] and 0<=j<valid.shape[0]:occupied[j,i]=True
        if occupied.any():
            selected &= ndi.distance_transform_edt(~occupied)*gsd >= spacing+gsd
    eligible=selected & (foliage>=.63) & (fine>=2.) & (coarse>=1.8) & (relative>=5.) & (smooth(lum,.45)>=10)
    if not eligible.any():return []
    raw=[]
    for radius in RADII:
        progress('rgb_gaps')
        # Centre-surround difference with radius relative to crown-core size.
        # Absolute fine/coarse energy and normalized texture contrast support
        # dark or bright trees without preferring the brightest canopy point.
        s=radius*.48
        outer=radius*1.30
        f=smooth(fine,s);c=smooth(coarse,s);t=smooth(relative,s)
        fdelta=f-smooth(fine,outer);cdelta=c-smooth(coarse,outer)
        tdelta=t-smooth(relative,outer)
        gdelta=smooth(chroma,s)-smooth(chroma,outer)
        # Multiple cues, not just texture noise. Chromatic contrast can
        # corroborate a shadowed crown even when luminance is flat.
        signal=np.minimum(fdelta/.75,cdelta/.85)
        signal=np.maximum(signal,np.minimum(tdelta/1.6,gdelta/1.4)) 
        signal=np.maximum(0,signal)
        peak=(signal==ndi.maximum_filter(signal,size=2*max(1,round(radius*.8/gsd))+1))
        good=eligible & peak & (signal>=1.) & (ndi.gaussian_filter(vf,max(.65,outer/gsd),truncate=3)>=.92)
        ys,xs=np.nonzero(good)
        if not len(xs):continue
        for y,x in zip(ys,xs):
            if index is not None:
                distances,ids=index.query((x,y),k=min(5,len(xy)),distance_upper_bound=12/gsd)
                ids=np.atleast_1d(ids);near=ids[ids<len(xy)]
                if len(near):
                    typical=float(np.median([existing[i][2] for i in near]))
                    # Adapt to local crown scale; allow smaller and larger
                    # individual crowns rather than laying out a regular grid.
                    if radius<max(.75,.5*typical) or radius>min(3.,1.7*typical):continue
            # Verify localized radial contrast, not elongated crop rows.
            pad=math.ceil(radius*2./gsd)
            x0,x1=max(0,x-pad),min(valid.shape[1],x+pad+1)
            y0,y1=max(0,y-pad),min(valid.shape[0],y+pad+1)
            yy,xx=np.ogrid[y0:y1,x0:x1]
            dx=(xx-x)*gsd;dy=(yy-y)*gsd
            dist=np.hypot(dx,dy);angles=(np.arctan2(dy,dx)+2*np.pi)%(2*np.pi)
            inn=dist<=.45*radius
            ring=(dist>=1.05*radius)&(dist<=1.85*radius)
            v=valid[y0:y1,x0:x1]
            if (v&ring).sum()<.85*np.pi*((1.85*radius/gsd)**2-(1.05*radius/gsd)**2):continue
            # Both cue families must respect a localized structure; test the
            # dominant texture band for radial compactness around the peak.
            fields=(f,c) if min(fdelta[y,x]/.75,cdelta[y,x]/.85)>=min(tdelta[y,x]/1.6,gdelta[y,x]/1.4) else (t,)
            scores=[]
            for field in fields:
                local=field[y0:y1,x0:x1];centre=float(np.median(local[inn&v]))
                base=float(np.median(local[ring&v]));relief=centre-base
                if relief<.55:continue
                votes=0
                for i in range(8):
                    sec=ring&v&(angles>=i*np.pi/4)&(angles<(i+1)*np.pi/4)
                    if sec.any() and centre-float(np.median(local[sec]))>=max(.25,.22*relief):votes+=1
                if votes>=6:scores.append(votes)
            if not scores:continue
            score=float(signal[y,x])*(.75+.25*max(scores)/8)
            raw.append((score,int(x),int(y),radius))
    # Across scales, keep the strongest hypothesis in each gap before costly
    # native-image inspection. The guard bounds work; it never creates points.
    cell=spacing/gsd
    used={};out=[]
    budget=min(MAX_REVIEW,max(1,math.ceil(int(selected.sum())*gsd**2*MAX_REVIEW_PER_M2)))
    for p in sorted(raw,reverse=True):
        _,x,y,r=p;ix,iy=int(x//cell),int(y//cell)
        if any(math.hypot(x-X,y-Y)*gsd<spacing for i in range(ix-1,ix+2) for j in range(iy-1,iy+2) for X,Y in used.get((i,j),[])):continue
        out.append(p);used.setdefault((ix,iy),[]).append((x,y))
        if len(out)>=budget:break
    return out

def recover_gaps(img,crop,mask,gsd,native,origin,scale,points,poly,spacing,progress=lambda _:None):
    """Search and confirm independent proposals. points: working x,y,scale,strong.
    Return original-pixel centres of independently supported new candidates.
    """
    a,b=origin;sx,sy=scale
    seeds=proposals(crop,mask,gsd,points,spacing,progress)
    coords=[(a+(x+.5)*sx,b+(y+.5)*sy,s,True) for x,y,s,_ in points]
    pending=[]
    for val,x,y,s in seeds:
        X,Y=a+(x+.5)*sx,b+(y+.5)*sy
        if not inside(poly,X,Y):continue
        # Recheck exact metric separation after non-square rounding.
        if any(math.hypot(X-u,Y-v)*native<spacing for u,v,_,_ in coords+pending):continue
        pending.append((X,Y,s,False))
    if not pending:return [],len(seeds),0,max(native,.05)
    progress('rgb_gap_review')
    # The same fine-scale radial, compact-core and wide-valley tests used in
    # detailed review. Both accepted and pending centres compete, avoiding
    # double counts across the two passes. Only independently supported
    # evidence is returned; the new centres stay yellow for human review.
    decisions,resolution=review_candidates(img,coords+pending,native,
        lambda _:progress('rgb_gap_review'))
    recovered=[]
    for i,(X,Y,s,_) in enumerate(pending,len(coords)):
        d=decisions.get(i)
        if d and d.verdict=='promote':recovered.append((X,Y,s,d.field))
    return recovered,len(seeds),len(pending),resolution
