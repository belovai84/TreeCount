"""Small offline terrain classifier and contextual crown filter.

Train on visually labelled, homogeneous terrain plots. No image, location,
coordinate, or raw AI marks are included in model weights. Outputs are
uncalibrated evidence, not land survey measurements or verified tree counts.
"""
import math
from pathlib import Path
from dataclasses import replace
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.optimize import minimize
from scipy.special import softmax, logsumexp
from treecount_area import polygon
from treecount_ai import Result
from treecount_engine import TREE, UNCERTAIN
from treecount_learning import _save, _read, _digest, _hex, image_id
from treecount_multiscale import native_resolution

POLICY='contextual_crown_v1'
CLASSES=('canopy','crop','grass','built','water')
SCHEMA='terrain-context-1'
FEATURES=(
 'lum_05','green_05','blue_05','lum_2','green_2','blue_2',
 'lum_5','green_5','blue_5','fine_1','medium_1','coarse_2',
 'fine_4','medium_4','coarse_5','fine_relative','medium_relative',
 'texture_ratio','anisotropy_2','anisotropy_5','shadow_fraction',
 'lum_std_2','green_std_2','lum_std_5','green_std_5',
)
N=len(FEATURES); HIDDEN=20
MAX_PIXELS=2_200_000
MAX_SAMPLES=1600
MAX_PACKETS=64

def prepare(img,area,native):
    if native is None or not math.isfinite(native) or not .001<=native<=.28:
        raise ValueError('Terrain learning requires a detailed metric GeoTIFF.')
    poly=polygon(area,*img.size); X,Y=zip(*poly); pad=math.ceil(18/native)
    a,b,c,d=max(0,math.floor(min(X))-pad),max(0,math.floor(min(Y))-pad),min(img.width,math.ceil(max(X))+pad),min(img.height,math.ceil(max(Y))+pad)
    gsd=max(.20,native,math.sqrt((c-a)*(d-b)*native*native/MAX_PIXELS))
    if gsd>.30:raise ValueError('Terrain analysis area too large. Select a smaller area.')
    w,h=max(1,int((c-a)*native/gsd)),max(1,int((d-b)*native/gsd))
    sx,sy=(c-a)/w,(d-b)/h
    gsd=max(sx,sy)*native
    if w*h>MAX_PIXELS or gsd>.31:raise ValueError('Invalid terrain sampling resolution.')
    crop=img.resize((w,h),Image.Resampling.LANCZOS,box=(a,b,c,d))
    mask=Image.new('1',(w,h));ImageDraw.Draw(mask).polygon([((x-a)/sx,(y-b)/sy) for x,y in poly],fill=1)
    return np.asarray(crop),np.asarray(mask,dtype=bool),gsd,(a,b,sx,sy)

def feature_maps(rgb,gsd):
    a=np.asarray(rgb,dtype=np.float32)
    if a.ndim!=3 or a.shape[2] not in (3,4) or a.shape[0]*a.shape[1]>MAX_PIXELS or not .01<=gsd<=.31:
        raise ValueError('Invalid terrain raster.')
    r,g,b=a[:,:,:3].transpose(2,0,1)/255.
    valid=np.any(a[:,:,:3]>3,axis=-1)
    if a.shape[2]==4:valid &= a[:,:,3]>200
    vf=valid.astype(np.float32); den={}
    def avg(z,m):
        s=max(.65,m/gsd)
        if m not in den:den[m]=ndi.gaussian_filter(vf,s,truncate=3)
        return ndi.gaussian_filter(z*vf,s,truncate=3)/np.maximum(.01,den[m])
    lum=.299*r+.587*g+.114*b
    green=(2*g-r-b)/np.maximum(.05,r+g+b)
    blue=(b-r)/np.maximum(.05,r+g+b)
    f=[]
    for m in (.5,2.,5.):f.extend(avg(z,m) for z in (lum,green,blue))
    l1,l2,l3=avg(lum,.35),avg(lum,.9),avg(lum,2.1)
    fine=abs(lum-l1);medium=abs(l1-l2);coarse=abs(l2-l3)
    f.extend((avg(fine,1.),avg(medium,1.),avg(coarse,2.),avg(fine,4.),avg(medium,4.),avg(coarse,5.)))
    f.extend((f[9]/(f[0]+.05),f[10]/(f[0]+.05),f[13]/(f[12]+.008)))
    # Oriented repetitive rows and edges differ from irregular crown textures.
    gy,gx=np.gradient(l1)
    for m in (2.,5.):
        xx,yy,xy=avg(gx*gx,m),avg(gy*gy,m),avg(gx*gy,m)
        f.append(np.sqrt((xx-yy)**2+4*xy**2)/(xx+yy+1e-5))
    f.append(avg((lum<.19).astype(np.float32),2.))
    for m,k in ((2.,3),(5.,6)):
        f.extend((np.sqrt(np.maximum(0,avg(lum*lum,m)-f[k]**2)),
                  np.sqrt(np.maximum(0,avg(green*green,m)-f[k+1]**2))))
    support=valid & (den[2.]>=.90) & (den[5.]>=.78)
    return np.stack(f,axis=-1),support

def packet_from_features(F,support,mask,gsd,label,identity,plot_id):
    if label not in CLASSES:raise ValueError('Unknown terrain class.')
    # Erode hand-drawn polygons so imprecise boundaries are not training labels.
    good=support & (ndi.distance_transform_edt(mask)*gsd>=.8)
    yy,xx=np.nonzero(good)
    if len(xx)<40:raise ValueError('Draw a larger homogeneous terrain example.')
    rng=np.random.default_rng(42)
    sel=rng.choice(len(xx),min(MAX_SAMPLES,len(xx)),replace=False)
    return {'format':'TreeCount-land-data-1','schema':SCHEMA,'class':label,
            'image_id':identity,'plot_id':plot_id,
            'x':np.round(F[yy[sel],xx[sel]],6).tolist()}

def packet_from_plot(img,path,area,label,native=None,progress=lambda _:None):
    native=native_resolution(path) if native is None else native
    progress('land_features')
    rgb,mask,gsd,_=prepare(img,area,native)
    F,support=feature_maps(rgb,gsd)
    identity=image_id(path);pts=polygon(area,*img.size)
    return packet_from_features(F,support,mask,gsd,label,identity,_digest([identity,sorted(pts)]))

def validate_packet(d):
    if d.get('format')!='TreeCount-land-data-1' or d.get('schema')!=SCHEMA or d.get('class') not in CLASSES or not _hex(d.get('image_id')) or not _hex(d.get('plot_id')):
        raise ValueError('Incompatible terrain training file.')
    x=np.asarray(d.get('x'),float)
    if x.ndim!=2 or x.shape[1]!=N or not 40<=len(x)<=MAX_SAMPLES or not np.isfinite(x).all() or (abs(x)>100).any():
        raise ValueError('Invalid terrain features.')
    return x

def save_packet(path,d):
    validate_packet(d);_save(path,d)

def load_packet(path):
    d=_read(path,2_000_000);validate_packet(d);return d

def fit(packets):
    X=[];labels=[];ids=set();plots=set();counts={}
    for d in packets:
        if len(plots)>=MAX_PACKETS or d['plot_id'] in plots:raise ValueError('Select at most 64 distinct terrain plots.')
        x=validate_packet(d);label=d['class']
        X.append(x);labels.extend([label]*len(x));plots.add(d['plot_id']);ids.add(d['image_id']);counts[label]=counts.get(label,0)+1
    if counts.get('canopy',0)<2 or counts.get('crop',0)<2:
        raise ValueError('Mark at least two separate canopy plots and two separate crop plots.')
    classes=[c for c in CLASSES if c in counts]
    K=len(classes); X=np.concatenate(X)
    y=np.array([classes.index(c) for c in labels]);Y=np.eye(K)[y]
    mean=X.mean(0);scale=np.maximum(X.std(0),.002)
    X=np.clip((X-mean)/scale,-6,6)
    weight=1/(K*np.bincount(y)[y])
    def unpack(p):
        j=N*HIDDEN;k=j+HIDDEN;l=k+HIDDEN*K
        return p[:j].reshape(N,HIDDEN),p[j:k],p[k:l].reshape(HIDDEN,K),p[l:]
    def objective(p):
        A,b,B,c=unpack(p); h=np.tanh(X@A+b);z=h@B+c
        pred=softmax(z,axis=1)
        loss=np.sum(weight*(logsumexp(z,axis=1)-z[np.arange(len(y)),y]))+.004*(np.sum(A*A)+np.sum(B*B))
        dz=(pred-Y)*weight[:,None];dh=(dz@B.T)*(1-h*h)
        return float(loss),np.r_[(X.T@dh+.008*A).ravel(),dh.sum(0),(h.T@dz+.008*B).ravel(),dz.sum(0)]
    rng=np.random.default_rng(24)
    start=rng.normal(0,.1,N*HIDDEN+HIDDEN+HIDDEN*K+K)
    res=minimize(objective,start,jac=True,method='L-BFGS-B',options={'maxiter':160,'ftol':1e-7})
    if not np.isfinite(res.x).all() or not np.isfinite(res.fun) or (not res.success and res.status!=1):raise ValueError('Terrain training failed.')
    A,b,B,c=unpack(res.x)
    d={'format':'TreeCount-land-model-1','schema':SCHEMA,'classes':classes,'mean':mean.tolist(),'scale':scale.tolist(),
       'hidden_weights':A.tolist(),'hidden_bias':b.tolist(),'class_weights':B.tolist(),'class_bias':c.tolist(),
       'training_images':sorted(ids),'plots':counts}
    d['model_id']=_digest(d)
    return d

def validate_model(d):
    classes=d.get('classes')
    if d.get('format')!='TreeCount-land-model-1' or d.get('schema')!=SCHEMA or not isinstance(classes,list) or classes!=[c for c in CLASSES if c in classes] or 'canopy' not in classes or 'crop' not in classes:raise ValueError('Incompatible terrain model.')
    K=len(classes); ids=d.get('training_images');plots=d.get('plots')
    if not isinstance(ids,list) or not 1<=len(ids)<=MAX_PACKETS or not all(_hex(i) for i in ids) or not isinstance(plots,dict) or set(plots)!=set(classes) or not all(isinstance(v,int) and 1<=v<=MAX_PACKETS for v in plots.values()) or sum(plots.values())>MAX_PACKETS:raise ValueError('Invalid terrain model metadata.')
    for k,shape in (('mean',(N,)),('scale',(N,)),('hidden_weights',(N,HIDDEN)),('hidden_bias',(HIDDEN,)),('class_weights',(HIDDEN,K)),('class_bias',(K,))):
        a=np.asarray(d.get(k),float)
        if a.shape!=shape or not np.isfinite(a).all() or (abs(a)>100).any() or (k=='scale' and (a<.0019).any()):raise ValueError('Invalid terrain model parameters.')
    if not _hex(d.get('model_id')) or _digest({k:v for k,v in d.items() if k!='model_id'})!=d['model_id']:raise ValueError('Terrain model checksum mismatch.')
    return d

def save_model(path,d):
    validate_model(d);_save(path,d)

def load_model(path):
    return validate_model(_read(path,100_000))

def default_model_path():
    return Path(__file__).with_name('terrain-preview.tclmodel')

def predict(F,model):
    model=validate_model(model)
    mean,scale,A,b,B,c=[np.array(model[k],np.float32) for k in ('mean','scale','hidden_weights','hidden_bias','class_weights','class_bias')]
    rows=F.reshape(-1,N); out=np.empty((len(rows),len(c)),np.float32)
    for i in range(0,len(rows),16384):
        x=np.clip((rows[i:i+16384]-mean)/scale,-6,6)
        out[i:i+16384]=softmax(np.tanh(x@A+b)@B+c,axis=1)
    return out.reshape(*F.shape[:-1],len(c))

def filter_candidates(points,prob,support,gsd,t,model):
    """Reject only strong non-canopy evidence at centre AND nearby.

    Avoid blanket exclusion of a whole agricultural field and keep isolated
    canopy / boundary conflicts yellow rather than suppressing them.
    """
    a,b,sx,sy=t
    canopy=prob[:,:,model['classes'].index('canopy')]
    # Local fraction of neighbourhood with strong non-canopy evidence.
    non=(canopy<.12)&support
    s=max(.65,.85/gsd)
    coverage=ndi.gaussian_filter(support.astype(np.float32),s,truncate=3)
    agreement=ndi.gaussian_filter(non.astype(np.float32),s,truncate=3)/np.maximum(.01,coverage)
    kept=[];removed=0;downgraded=0;by_class={}
    for p in points:
        x,y=math.floor((p.x-a)/sx),math.floor((p.y-b)/sy)
        if not (0<=y<support.shape[0] and 0<=x<support.shape[1]) or not support[y,x]:
            kept.append(p);continue
        likelihood=float(canopy[y,x])
        if likelihood<.075 and agreement[y,x]>=.85 and coverage[y,x]>=.85:
            removed+=1;label=model['classes'][int(prob[y,x].argmax())]
            by_class[label]=by_class.get(label,0)+1
        elif likelihood<.35 and agreement[y,x]>=.55 and p.kind==TREE:
            kept.append(replace(p,kind=UNCERTAIN,source='context_review'));downgraded+=1
        else:kept.append(p)
    return kept,removed,downgraded,by_class

def contextual_analysis(img,path,settings,progress=lambda _:None,native=None):
    from treecount_rgb import rgb_analysis,REVIEW_POLICY
    from treecount_learning import learned_analysis
    model=validate_model(settings['terrain_model'])
    native=native_resolution(path) if native is None else native
    # Keep the older detector available as an explicit A/B baseline. A separately
    # reviewed local learned crown-centre model may replace that proposal stage.
    s=dict(settings)
    if s.get('learned_model'):
        base=learned_analysis(img,path,s,progress,native)
    else:
        s['rgb_policy']=REVIEW_POLICY
        base=rgb_analysis(img,path,s,progress,native)
    progress('land_features')
    rgb,mask,gsd,t=prepare(img,settings['analysis_area'],native)
    F,support=feature_maps(rgb,gsd)
    progress('land_filter')
    prob=predict(F,model);del F
    points,removed,down,classes=filter_candidates(base.points,prob,support,gsd,t,model)
    stats=dict(base.stats)
    stats.update(terrain_input=len(base.points),terrain_removed=removed,terrain_downgraded=down,terrain_removed_classes=classes,
                 terrain_model_id=model['model_id'],terrain_seen_image=image_id(path) in model['training_images'],terrain_candidates=len(points))
    return Result(points,stats)
