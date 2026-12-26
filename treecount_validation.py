"""Independent, local visible-crown reference annotations and one-to-one evaluation."""
from pathlib import Path
import math
import json
import os
import tempfile
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching
from treecount_area import polygon, inside
from treecount_session import fingerprint
from treecount_engine import TREE, UNCERTAIN

TOLERANCE_M=1.5
MAX_POINTS=10000

def save_reference(target,image,size,area,points):
    """Write independent manually marked reference centres, not model detections."""
    target=Path(target)
    if target.resolve()==Path(image).resolve():raise ValueError('Cannot overwrite the image.')
    area=polygon(area,*size)
    pts=list(points)
    if len(pts)>MAX_POINTS or any(p.kind!=TREE or p.source!='manual' for p in pts):
        raise ValueError('Reference must contain only independently placed manual centres.')
    xy=[(float(p.x),float(p.y)) for p in pts]
    if len(set(xy))!=len(xy) or any(not inside(area,*q) for q in xy):raise ValueError('Duplicate or out-of-area reference point.')
    data={'format':'TreeCount-reference-1','image':fingerprint(image),'size':list(size),
          'area':area,'centres':xy,'tolerance_m':TOLERANCE_M}
    fd,tmp=tempfile.mkstemp(suffix='.tmp',dir=target.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,allow_nan=False)
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def load_reference(path,image,size,area=None):
    path=Path(path)
    if path.stat().st_size>4*1024*1024:raise ValueError('Reference file too large.')
    with path.open(encoding='utf-8') as f:d=json.load(f)
    if not isinstance(d,dict) or d.get('format')!='TreeCount-reference-1' or d.get('tolerance_m')!=TOLERANCE_M:raise ValueError('Unsupported reference format.')
    if d.get('image')!=fingerprint(image) or tuple(d.get('size',()))!=tuple(size):raise ValueError('Reference image does not match the current image.')
    ref_area=polygon(d['area'],*size)
    if area is not None and ref_area!=polygon(area,*size):raise ValueError('Reference boundary does not match. Use exactly the same saved boundary.')
    xy=d.get('centres')
    if not isinstance(xy,list) or len(xy)>MAX_POINTS:raise ValueError('Invalid reference points.')
    out=[]
    for q in xy:
        if not isinstance(q,list) or len(q)!=2 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in q):raise ValueError('Invalid reference coordinate.')
        if not inside(ref_area,*q):raise ValueError('Reference point lies outside boundary.')
        out.append(tuple(q))
    if len(set(out))!=len(out):raise ValueError('Duplicate reference points.')
    return out,ref_area

def evaluate(reference,predicted,tolerance=TOLERANCE_M):
    """Maximum-cardinality one-to-one matching (no greedy double counting).
    Empty denominators are undefined. All positions are in metres."""
    if not math.isfinite(tolerance) or tolerance<=0:raise ValueError('Invalid tolerance.')
    a=np.asarray(reference,float).reshape(-1,2);b=np.asarray(predicted,float).reshape(-1,2)
    if max(len(a),len(b))>MAX_POINTS or not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError('Invalid or too many points.')
    matched=0
    if len(a) and len(b):
        # Sparse bipartite graph; a reference and prediction can be assigned
        # only once. Limit pathological inputs before allocating a dense graph.
        tree=cKDTree(a);counts=tree.query_ball_point(b,tolerance,return_length=True)
        if int(counts.sum())>1_000_000:raise ValueError('Too many overlapping reference matches.')
        links=tree.query_ball_point(b,tolerance)
        indptr=np.concatenate(([0],np.cumsum(counts,dtype=np.int64)))
        indices=np.fromiter((i for row in links for i in row),dtype=np.int32,count=int(indptr[-1]))
        graph=csr_matrix((np.ones(len(indices),np.int8),indices,indptr),shape=(len(b),len(a)))
        matched=int(np.count_nonzero(maximum_bipartite_matching(graph,perm_type='column')>=0))
    fp=len(b)-matched;fn=len(a)-matched
    return {'matched':matched,'unmatched':fp,'missed':fn,
            'precision':matched/len(b) if len(b) else None,
            'recall':matched/len(a) if len(a) else None,
            'f1':2*matched/(len(a)+len(b)) if len(a)+len(b) else None}

def evaluate_inventory(path,size,area,reference,points):
    """Transform actual original-image coordinates to metre coordinates."""
    import rasterio
    if Path(path).suffix.lower() not in ('.tif','.tiff'):raise ValueError('Validation needs a metric GeoTIFF.')
    with rasterio.open(path) as src:
        if (src.width,src.height)!=tuple(size) or not src.crs or not src.crs.is_projected or abs(src.crs.linear_units_factor[1]-1)>1e-9:
            raise ValueError('Validation needs a metric GeoTIFF.')
        a=src.transform
        if not math.isfinite(a.determinant) or a.determinant==0 or a.is_identity:raise ValueError('Invalid ground scale.')
    def m(x,y):return (a.a*x+a.b*y,a.d*x+a.e*y)
    ref=[m(*q) for q in reference]
    pts=[p for p in points if inside(area,p.x,p.y)]
    red=[m(p.x,p.y) for p in pts if p.kind==TREE]
    all_=red+[m(p.x,p.y) for p in pts if p.kind==UNCERTAIN]
    return evaluate(ref,red),evaluate(ref,all_)
