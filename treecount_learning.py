"""Small, fully local experimental learned crown-centre detector.

Training uses exhaustively human-reviewed plots, not raw AI predictions.
The model is regularised logistic regression over multiscale RGB features.
All files are bounded JSON, never executable model/pickle content.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.optimize import minimize
from scipy.special import expit

from treecount_ai import Result
from treecount_area import polygon, inside
from treecount_engine import Candidate, TREE, UNCERTAIN
from treecount_multiscale import native_resolution

LEARNED_POLICY = 'learned_crown_v1'
SCHEMA = 'multiscale-rgb-1'
FEATURES = ('green','light','fine_texture','coarse_texture','relative_texture',
            'green_context','light_context','fine_context',
            'light_dome_small','light_dome_medium','light_dome_large',
            'texture_dome_small','texture_dome_medium','texture_dome_large',
            'chroma_dome_small','chroma_dome_medium','chroma_dome_large')
N = len(FEATURES)
MAX_PIXELS = 1_200_000
MAX_SAMPLES = 12000
MAX_PACKETS = 64
MAX_TRAIN_SAMPLES = 150_000

def image_id(path):
    h = hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()

def _digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def _hex(s):
    return isinstance(s,str) and len(s)==64 and all(c in '0123456789abcdef' for c in s)

def _read(path,cap):
    p=Path(path)
    if p.stat().st_size>cap:raise ValueError('File exceeds size limit.')
    with p.open(encoding='utf-8') as f:d=json.load(f)
    if not isinstance(d,dict):raise ValueError('Invalid file.')
    return d

def _save(path,d):
    p=Path(path)
    fd,tmp=tempfile.mkstemp(suffix='.tmp',dir=p.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(d,f,allow_nan=False,separators=(',',':'))
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def prepare(img,area,native):
    if native is None or not math.isfinite(native) or not .001<=native<=.25:
        raise ValueError('Learning requires a detailed metric GeoTIFF (at most 25 cm/pixel).')
    poly=polygon(area,*img.size);X,Y=zip(*poly);pad=math.ceil(10/native)
    a,b,c,d=max(0,math.floor(min(X))-pad),max(0,math.floor(min(Y))-pad),min(img.width,math.ceil(max(X))+pad),min(img.height,math.ceil(max(Y))+pad)
    gsd=max(.15,native,math.sqrt((c-a)*(d-b)*native*native/MAX_PIXELS))
    if gsd>.25:raise ValueError('Training/detection plot too large. Draw a smaller area.')
    w,h=max(1,int((c-a)*native/gsd)),max(1,int((d-b)*native/gsd))
    sx,sy=(c-a)/w,(d-b)/h
    gsd=max(sx,sy)*native
    if gsd>.26 or w*h>MAX_PIXELS:raise ValueError('Invalid working resolution.')
    crop=img.resize((w,h),Image.Resampling.LANCZOS,box=(a,b,c,d))
    mask=Image.new('1',(w,h));ImageDraw.Draw(mask).polygon([((x-a)/sx,(y-b)/sy) for x,y in poly],fill=1)
    return np.asarray(crop),np.asarray(mask,dtype=bool),gsd,(a,b,sx,sy),poly

def feature_maps(rgb,gsd):
    a=np.asarray(rgb,dtype=np.float32)
    if a.ndim!=3 or a.shape[2] not in (3,4) or a.shape[0]*a.shape[1]>MAX_PIXELS or not .01<=gsd<=.26:
        raise ValueError('Invalid feature raster.')
    r,g,b=a[:,:,:3].transpose(2,0,1)/255.
    valid=np.any(a[:,:,:3]>3,axis=-1)
    if a.shape[2]==4:valid &= a[:,:,3]>200
    vf=valid.astype(np.float32)
    den={}
    def smooth(z,m):
        s=max(.65,m/gsd)
        if m not in den:den[m]=ndi.gaussian_filter(vf,s,truncate=3)
        return ndi.gaussian_filter(z*vf,s,truncate=3)/np.maximum(.01,den[m])
    lum=.299*r+.587*g+.114*b
    chroma=(2*g-r-b)/np.maximum(.05,r+g+b)
    fine=smooth(abs(lum-smooth(lum,.18)),.35)
    coarse=smooth(abs(smooth(lum,.30)-smooth(lum,.85)),.45)
    feats=[smooth(chroma,.55),smooth(lum,.55),fine,coarse,
           fine/(smooth(lum,.55)+.05),smooth(chroma,2.1),smooth(lum,2.1),smooth(fine,2.1)]
    for signal in (lum,fine,chroma):
        for size in (.65,1.3,2.3):
            feats.append(smooth(signal,size)-smooth(signal,size*1.65))
    # Do not let image/no-data edges become artificial learned crowns.
    support=valid & (ndi.gaussian_filter(vf,max(.65,1.8/gsd),truncate=3)>=.92)
    return np.stack(feats,axis=-1),support

def packet_from_plot(img,path,area,centres,source='independent_manual',native=None,progress=lambda _:None):
    """Sample positive crown centres and negative non-centres from full human annotations.
    The latter are not 'non-tree pixels'; the classifier learns centre evidence.
    """
    if source not in ('independent_manual','reviewed_inventory'):raise ValueError('Human-reviewed annotation required.')
    native=native_resolution(path) if native is None else native
    rgb,mask,gsd,t,poly=prepare(img,area,native)
    a,b,sx,sy=t
    pts=np.asarray(centres,float).reshape(-1,2)
    if len(pts)>2000 or not np.isfinite(pts).all() or len(set(map(tuple,pts)))!=len(pts) or any(not inside(poly,*q) for q in pts):
        raise ValueError('Invalid/duplicate/out-of-area centres. Use at most 2000 crowns per plot.')
    progress('learn_features')
    feats,support=feature_maps(rgb,gsd)
    good=mask & support
    h,w=good.shape
    # Positive samples within 0.30 m of a centre, but only where image data
    # and polygon coverage are valid. Each label contributes <=5 examples.
    coords=(pts-np.array([a,b]))/np.array([sx,sy])-.5
    positive=[]
    for x,y in coords:
        ix,iy=round(x),round(y)
        if ix<0 or iy<0 or ix>=w or iy>=h or not good[iy,ix]:
            raise ValueError('A centre lacks usable image coverage. Correct annotations or choose a better-covered plot.')
        shift=max(1,round(.25/gsd))
        for dx,dy in ((0,0),(-shift,0),(shift,0),(0,-shift),(0,shift)):
            X,Y=ix+dx,iy+dy
            if 0<=X<w and 0<=Y<h and good[Y,X] and inside(poly,a+(X+.5)*sx,b+(Y+.5)*sy):positive.append((Y,X))
    # Draw negatives away from all labelled centres. Balance uniform samples
    # with strong dome/texture examples so easy background does not dominate.
    exclude=np.zeros(good.shape,bool)
    for x,y in coords:exclude[round(y),round(x)]=True
    if len(pts):good &= ndi.distance_transform_edt(~exclude)*gsd>=1.8
    yy,xx=np.nonzero(good)
    rng=np.random.default_rng(42)
    nneg=min(6000,max(150,3*len(positive)),len(xx),MAX_SAMPLES-len(positive))
    if nneg<25:raise ValueError('Too little annotated background. Use a larger plot.')
    order=rng.permutation(len(xx))
    # rank a random pool for hard negatives; avoid a massive global sort
    pool=order[:min(len(order),max(nneg*8,1000))]
    difficulty=feats[yy[pool],xx[pool],8:14].max(axis=1)
    hard=pool[np.argsort(-difficulty,kind='stable')[:nneg//2]]
    remaining=order[~np.isin(order,hard)][:nneg-len(hard)]
    sel=np.concatenate((hard,remaining))
    sel=np.array([i for i in sel if inside(poly,a+(xx[i]+.5)*sx,b+(yy[i]+.5)*sy)],dtype=int)
    if len(sel)<25:raise ValueError('Too little annotated background inside boundary.')
    neg=feats[yy[sel],xx[sel]]
    pos=feats[tuple(np.asarray(positive,int).T)] if positive else np.empty((0,N),np.float32)
    x=np.concatenate((pos,neg))
    identity=image_id(path)
    # Canonical cyclic ordering detects the same boundary drawn from another vertex.
    vertices=list(poly);start=min(range(len(vertices)),key=vertices.__getitem__)
    ring=vertices[start:]+vertices[:start];canonical=min(ring,[ring[0]]+list(reversed(ring[1:])))
    return {'format':'TreeCount-training-1','schema':SCHEMA,'image_id':identity,
            'plot_id':_digest([identity,canonical]),'source':source,'crowns':len(pts),
            'x':np.round(x,6).tolist(),'y':[1]*len(pos)+[0]*len(neg)}

def validate_packet(d):
    if (d.get('format')!='TreeCount-training-1' or d.get('schema')!=SCHEMA or not _hex(d.get('image_id')) or not _hex(d.get('plot_id')) or d.get('source') not in ('independent_manual','reviewed_inventory')):
        raise ValueError('Incompatible training file.')
    x=np.asarray(d.get('x'),float);y=np.asarray(d.get('y'),float)
    count=d.get('crowns')
    if x.ndim!=2 or len(x)>MAX_SAMPLES or x.shape[1]!=N or y.shape!=(len(x),) or not np.isfinite(x).all() or (abs(x)>3).any() or not np.isin(y,[0,1]).all() or not isinstance(count,int) or not 0<=count<=2000 or not count<=int(y.sum())<=5*count or (y==0).sum()<25:
        raise ValueError('Invalid training samples.')
    return x,y

def save_packet(path,d):
    validate_packet(d);_save(path,d)

def load_packet(path):
    d=_read(path,12*1024*1024);validate_packet(d);return d

def fit(packets):
    xx=[];yy=[];ids=set();plots=set();crowns=0
    for d in packets:
        if len(plots)>=MAX_PACKETS:raise ValueError('Select 1–64 training plots.')
        x,y=validate_packet(d)
        if d['plot_id'] in plots:raise ValueError('Same plot selected more than once.')
        plots.add(d['plot_id']);ids.add(d['image_id']);xx.append(x);yy.append(y);crowns+=d['crowns']
        if sum(map(len,xx))>MAX_TRAIN_SAMPLES:raise ValueError('Too many training samples.')
    if not xx:raise ValueError('Select at least one training plot.')
    X=np.concatenate(xx);Y=np.concatenate(yy)
    npos=int(Y.sum());nneg=len(Y)-npos
    if crowns<20 or npos<20 or nneg<50:raise ValueError('Mark at least 20 real crowns and include annotated background before training.')
    mean=X.mean(0);scale=np.maximum(X.std(0),.002)
    X=np.clip((X-mean)/scale,-6,6)
    weight=np.where(Y==1,.5/npos,.5/nneg)
    def objective(p):
        logits=X@p[:-1]+p[-1]
        loss=np.sum(weight*(np.logaddexp(0,logits)-Y*logits))+.015*np.dot(p[:-1],p[:-1])
        grad=weight*(expit(logits)-Y)
        return float(loss),np.r_[X.T@grad+.03*p[:-1],grad.sum()]
    res=minimize(objective,np.zeros(N+1),jac=True,method='L-BFGS-B',options={'maxiter':250,'ftol':1e-10})
    if not res.success or not np.isfinite(res.x).all():raise ValueError('Training did not converge.')
    d={'format':'TreeCount-model-1','schema':SCHEMA,'mean':mean.tolist(),'scale':scale.tolist(),
       'weights':res.x[:-1].tolist(),'bias':float(res.x[-1]),'training_images':sorted(ids),
       'plots':len(plots),'crowns':crowns,'positive_samples':npos,'negative_samples':nneg}
    d['model_id']=_digest(d)
    return d

def validate_model(d):
    if d.get('format')!='TreeCount-model-1' or d.get('schema')!=SCHEMA:raise ValueError('Incompatible learned model.')
    ids=d.get('training_images')
    if not isinstance(ids,list) or not 1<=len(ids)<=MAX_PACKETS or len(set(ids))!=len(ids) or not all(_hex(i) for i in ids):raise ValueError('Invalid training provenance.')
    for k in ('mean','scale','weights'):
        a=np.asarray(d.get(k),float)
        if a.shape!=(N,) or not np.isfinite(a).all() or (abs(a)>100).any() or (k=='scale' and (a<.0019).any()):raise ValueError('Invalid model parameters.')
    if not isinstance(d.get('bias'),(int,float)) or not math.isfinite(d['bias']) or abs(d['bias'])>100:raise ValueError('Invalid model bias.')
    for k in ('plots','crowns','positive_samples','negative_samples'):
        if not isinstance(d.get(k),int) or not 1<=d[k]<=MAX_TRAIN_SAMPLES:raise ValueError('Invalid model metadata.')
    if not _hex(d.get('model_id')) or _digest({k:v for k,v in d.items() if k!='model_id'})!=d['model_id']:raise ValueError('Model checksum mismatch.')
    return d

def save_model(path,d):
    validate_model(d);_save(path,d)

def load_model(path):
    return validate_model(_read(path,100_000))

def training_image(model,path):
    return image_id(path) in model['training_images']

def learned_analysis(img,path,settings,progress=lambda _:None,native=None):
    """Scan all usable locations inside the polygon, not only RGB heuristic hits."""
    model=validate_model(settings['learned_model'])
    native=native_resolution(path) if native is None else native
    spacing=float(settings.get('rgb_spacing',2.5))
    if not math.isfinite(spacing) or not 1.5<=spacing<=5:raise ValueError('Invalid spacing.')
    progress('learn_features')
    rgb,mask,gsd,(a,b,sx,sy),poly=prepare(img,settings['analysis_area'],native)
    F,support=feature_maps(rgb,gsd)
    logits=np.full(mask.shape,model['bias'],np.float32)
    for i,(mean,scale,weight) in enumerate(zip(model['mean'],model['scale'],model['weights'])):
        logits+=weight*np.clip((F[:,:,i]-mean)/scale,-6,6)
    del F
    score=expit(logits)
    score=ndi.gaussian_filter(score,max(.65,.20/gsd),truncate=3)
    progress('rgb_merge')
    # Non-maximum suppression in metres, not target tree density.
    core=(score>=.60)&support
    peaks=core&mask&(score==ndi.maximum_filter(score,size=2*max(1,round(.55/gsd))+1))
    yy,xx=np.nonzero(peaks)
    order=np.argsort(-score[yy,xx],kind='stable')
    points=[];cells={};raw=0
    for j in order:
        x,y=int(xx[j]),int(yy[j])
        X,Y=a+(x+.5)*sx,b+(y+.5)*sy
        if not inside(poly,X,Y):continue
        raw+=1;ix,iy=math.floor(X*native/spacing),math.floor(Y*native/spacing)
        if any(math.hypot(X-u,Y-v)*native<spacing for i in range(ix-1,ix+2) for k in range(iy-1,iy+2) for u,v in cells.get((i,k),[])):continue
        if len(points)>=10000:raise ValueError('Too many learned candidates. Draw a smaller area.')
        points.append(Candidate(X,Y,TREE if score[y,x]>=.85 else UNCERTAIN,source='learned_rgb'))
        cells.setdefault((ix,iy),[]).append((X,Y))
    return Result(points,{'learned_candidates':len(points),'learned_raw':raw,
                          'learned_gsd_cm':round(gsd*100,2),'learned_seen_image':training_image(model,path),
                          'learned_model_id':model['model_id'],'learned_training_images':len(model['training_images'])})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='operation',required=True)
    t=sub.add_parser('train');t.add_argument('output');t.add_argument('packets',nargs='+')
    e=sub.add_parser('extract');e.add_argument('image');e.add_argument('reference');e.add_argument('output')
    args=parser.parse_args()
    if args.operation=='train':
        if len(args.packets)>MAX_PACKETS:parser.error('Select at most 64 training plots.')
        d=fit(load_packet(p) for p in args.packets);save_model(args.output,d)
        print(f"Trained model from {d['crowns']} annotated crowns, {d['plots']} plots, {len(d['training_images'])} distinct image files. No accuracy claim.")
    else:
        from treecount_validation import load_reference
        with Image.open(args.image) as im:
            im=im.convert('RGB')
            r=_read(args.reference,4*1024*1024)
            centres,area=load_reference(args.reference,args.image,im.size,r['area'])
            save_packet(args.output,packet_from_plot(im,args.image,area,centres))
        print('Saved local training samples.')

if __name__=='__main__':main()
