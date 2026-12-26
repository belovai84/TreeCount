"""Experimental native-resolution second look at uncertain RGB crown proposals.

No trained classifier, probabilities, target count or forced promotion. Inspect
only uncertain centres from the existing detector, at up to 5 cm/pixel without
upsampling. Positive decisions need local shape, surrounding contrast, foliage,
fine texture and separation from competitors. Ambiguity stays yellow.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from PIL import Image

MAX_PATCH_PIXELS=150_000

@dataclass(frozen=True)
class Review:
    verdict: str
    reason: str
    field: str = ''
    radius_m: float = 0.
    relief: float = 0.
    sectors: int = 0

def _features(rgb,gsd):
    a=np.asarray(rgb,dtype=np.float32)
    R,G,B=a[:,:,:3].transpose(2,0,1)
    valid=np.any(a[:,:,:3]>3,axis=-1)
    if a.shape[2]==4:valid &= a[:,:,3]>200
    v=valid.astype(np.float32)
    def smooth(z,m):
        s=max(.65,m/gsd)
        return ndi.gaussian_filter(z*v,s,truncate=3)/np.maximum(.01,ndi.gaussian_filter(v,s,truncate=3))
    lum=.299*R+.587*G+.114*B
    foliage=(((2*G>R+B+2)&(G>=.93*B)&(G>=R)) |
             ((G>R*1.08+2)&(G>=.80*B)&(B>R))) & (G>8) & valid
    # Fine-scale texture acquired from the original raster, not enlarged
    # working pixels. Brightness-normalized texture also supports dark crowns.
    detail=smooth(abs(lum-smooth(lum,.16)),.32)
    rel=100*detail/(smooth(lum,.40)+12)
    chroma=100*np.maximum(2*G-R-B,1.3*(G-R))/np.maximum(15,R+G+B+15)
    structure=smooth(abs(smooth(lum,.22)-smooth(lum,.85)),.38)
    return valid,foliage,lum,detail,{
        'appearance':smooth(35*np.log1p(lum/10)+.75*np.clip(chroma,0,35),.32),
        'texture':smooth(np.clip(rel,0,45),.38),
        'chroma':smooth(chroma,.32),
        'detail':detail,
        'structure':structure
    }

def inspect_patch(rgb,gsd,centre,scale,neighbours=()):
    """Local positive evidence, or explicit conservative negative evidence.

    Neighbours are (pixel x, pixel y, proposed scale in metres), including red
    and yellow candidates. Never relocate the displayed candidate or invent
    a centre. No-data, low resolution and incomplete context stay undecided.
    """
    if not math.isfinite(gsd) or not .01<=gsd<=.26:raise ValueError('Invalid review resolution.')
    if gsd>.15:return Review('uncertain','coarse')
    valid,foliage,lum,detail,fields=_features(rgb,gsd)
    cx,cy=centre
    yy,xx=np.ogrid[:valid.shape[0],:valid.shape[1]]
    dx=(xx-cx)*gsd;dy=(yy-cy)*gsd
    dist=np.hypot(dx,dy)
    context=dist<=max(2.4,min(5.5,2.4*scale))
    if (valid & context).sum() < .9*math.pi*(max(2.4,min(5.5,2.4*scale))/gsd)**2:
        return Review('uncertain','incomplete_context')
    middle=dist<=max(.65,min(1.25,scale*.65))
    # Strong negative evidence requires simultaneous non-vegetation and
    # little local structure. No height/building assertions from RGB.
    if foliage[middle].mean()<.10 and np.percentile(detail[middle],85)<1.5:
        return Review('reject','smooth_nonvegetation')
    if foliage[middle].mean()<.55 or np.median(lum[middle])<10 or np.median(detail[middle])<2.1:
        return Review('uncertain','weak_foliage_or_texture')
    angle=(np.arctan2(dy,dx)+2*np.pi)%(2*np.pi)
    # Test the scale proposed in v0.9.6 and its physically adjacent scales.
    # An isolated bright branch or a texture speck should not alone be enough.
    radii=sorted(set(round(max(.85,min(3.2,scale*f)),2) for f in (.72,1.,1.35)))
    good=[]
    for r in radii:
        inner=(dist<=.45*r)&valid
        core=(dist<=r)&valid
        ring=(dist>=1.15*r)&(dist<=1.85*r)&valid
        if core.sum()<.92*math.pi*(r/gsd)**2 or ring.sum()<.88*math.pi*((1.85*r/gsd)**2-(1.15*r/gsd)**2):continue
        if foliage[core].mean()<.68 or np.median(detail[core])<2.1:continue
        for key,floor in (('appearance',3.3),('texture',2.4)):
            f=fields[key]
            centre_value=float(np.median(f[inner]))
            base=float(np.median(f[ring]))
            relief=centre_value-base
            if relief<floor:continue
            # At least six azimuth sectors must support the same local dome;
            # a one-sided field edge or elongated row will not qualify.
            sectors=0
            for i in range(8):
                sector=ring&(angle>=i*np.pi/4)&(angle<(i+1)*np.pi/4)
                if sector.sum() and centre_value-float(np.median(f[sector]))>=max(.9,.26*relief):sectors+=1
            if sectors<6:continue
            peak=(dist<=.50*r)&valid
            if float(np.max(f[peak]))<float(np.percentile(f[core],90)):continue
            mask=(f>=base+.50*relief)&valid&(dist<=1.85*r)
            labels,_=ndi.label(mask)
            near=np.where(peak,f,-np.inf)
            sy,sx=np.unravel_index(np.argmax(near),f.shape)
            k=labels[sy,sx]
            if not k:continue
            region=labels==k
            n=region.sum()
            if n*gsd**2<.45 or (region&(dist>=1.75*r)).sum()>max(3,n*.045):continue
            ys,xs=np.nonzero(region)
            cov=np.cov(np.stack((xs,ys))) if n>2 else np.zeros((2,2))
            eigen=np.linalg.eigvalsh(cov)
            if eigen[1]<=0 or eigen[0]/eigen[1]<.28:continue
            if (region&inner).sum()<.40*inner.sum():continue
            # The other cue must supply local contrast, not merely the same
            # brightness maximum. Texture domes can instead be supported by
            # localized green chroma in shaded foliage.
            other=fields['texture' if key=='appearance' else 'chroma']
            support=float(np.median(other[inner])-np.median(other[ring]))
            # Relative texture falls on bright sunlit foliage even when
            # absolute leaf detail and crown-scale structure increase.
            # Accept that alternative only if BOTH physical texture bands
            # have more structure in the centre than the outer annulus.
            def band_supported(name,min_delta):
                band=fields[name]
                inside_value=float(np.median(band[inner]))
                outside_value=float(np.median(band[ring]))
                return inside_value-outside_value>=max(min_delta,.12*outside_value)
            two_band=(band_supported('detail',.9) and band_supported('structure',1.0))
            if support<(1.0 if key=='appearance' else 1.4) and not (key=='appearance' and two_band):continue
            # For competing centres require a broad local break in the
            # primary field. A narrow branch shadow cannot force separation.
            separate=True
            for X,Y,S in neighbours:
                d=math.hypot(X-cx,Y-cy)*gsd
                if d>max(3.,1.55*(r+S)):continue
                dx2,dy2=X-cx,Y-cy
                if d<1.10*r or not (0<=X<f.shape[1] and 0<=Y<f.shape[0]):
                    separate=False;break
                # No competitor in this very same compact connected core.
                ix,iy=int(round(X)),int(round(Y))
                if not (0<=ix<f.shape[1] and 0<=iy<f.shape[0]) or region[iy,ix]:
                    separate=False;break
                nline=max(5,int(d/gsd))
                t=np.linspace(.27,.73,nline)
                transverse=np.linspace(-.40,.40,7)/gsd
                px=cx+t[None,:]*dx2-transverse[:,None]*dy2/math.hypot(dx2,dy2)
                py=cy+t[None,:]*dy2+transverse[:,None]*dx2/math.hypot(dx2,dy2)
                values=ndi.map_coordinates(f,[py,px],order=1,mode='nearest')
                coverage=ndi.map_coordinates(valid.astype(np.float32),[py,px],order=0,mode='constant',cval=0)
                end=float(ndi.map_coordinates(f,[[Y],[X]],order=1,mode='nearest')[0])
                # Require a full valid corridor and a transverse-wide dip.
                if coverage.mean()<.98 or min(centre_value,end)-float(np.min(np.percentile(values,75,axis=0)))<max(1.1,.22*relief):
                    separate=False;break
            if separate:good.append(Review('promote','compact_supported_core',key,r,relief,sectors))
    # Two distinct physical radii must agree on the primary channel.
    for key in ('appearance','texture'):
        choices=[q for q in good if q.field==key]
        if len(choices)>=2:return max(choices,key=lambda q:q.relief)
    return Review('uncertain','insufficient_independent_support')

def review_candidates(img,points,native,progress=lambda _:None):
    """points are original-pixel (x, y, physical scale, strong).
    Returns per-index decisions for yellow proposals and actual sampled GSD.
    One bounded crop at a time; no full high-resolution float raster.
    """
    if not points:return {},max(native,.05)
    coords=np.array([(p[0],p[1]) for p in points],dtype=float)
    index=cKDTree(coords)
    decisions={}
    used=max(native,.05)
    for i,(x,y,s,strong) in enumerate(points):
        if strong:continue
        progress('rgb_review')
        # Include enough context for both candidate and competing centres.
        radius=math.ceil((max(8., min(9.5,3.2*s)))/native)
        a,b=max(0,math.floor(x)-radius),max(0,math.floor(y)-radius)
        c,d=min(img.width,math.ceil(x)+radius),min(img.height,math.ceil(y)+radius)
        gsd=max(native,.05,math.sqrt((c-a)*(d-b)*native*native/MAX_PATCH_PIXELS))
        w,h=max(1,int((c-a)*native/gsd)),max(1,int((d-b)*native/gsd))
        sx,sy=(c-a)/w,(d-b)/h
        actual=max(sx,sy)*native
        used=max(used,actual)
        patch=img.resize((w,h),Image.Resampling.LANCZOS,box=(a,b,c,d))
        centre=((x-a)/sx-.5,(y-b)/sy-.5)
        nearby=[]
        for j in index.query_ball_point(coords[i],10./native):
            if i==j:continue
            X,Y,S,_=points[j]
            nearby.append(((X-a)/sx-.5,(Y-b)/sy-.5,S))
        decisions[i]=inspect_patch(patch,actual,centre,s,nearby)
    return decisions,used
