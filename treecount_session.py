"""Portable result metadata (not raster bytes). Never executes project content."""
from dataclasses import asdict
import json, math, os, tempfile
from pathlib import Path
from treecount_engine import Candidate,COLORS


def fingerprint(path):
    p=Path(path).resolve();s=p.stat();return {'path':str(p),'size':s.st_size,'mtime':s.st_mtime_ns}


def check_file(record):
    if record is None:return None
    if fingerprint(record['path'])!=record:raise ValueError('Referenced file changed since the project was saved: '+record['path'])
    return record['path']


def save_session(target,image,chm,points,settings,stats,manual,seconds,overlays):
    payload={'format':'TreeCount-project-1','image':fingerprint(image),'chm':fingerprint(chm) if chm else None,'points':[asdict(p) for p in points],
             'settings':settings,'stats':stats,'manual':manual,'seconds':seconds,'overlays':overlays}
    target=Path(target)
    fd,tmp=tempfile.mkstemp(suffix='.tmp',dir=target.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(payload,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def load_session(path):
    p=Path(path)
    if p.stat().st_size>64*1024*1024:raise ValueError('Project metadata exceeds 64 MB.')
    def invalid(_):raise ValueError('Invalid numeric value in project.')
    with p.open(encoding='utf-8') as f:d=json.load(f,parse_constant=invalid)
    if not isinstance(d,dict) or d.get('format')!='TreeCount-project-1':raise ValueError('Unsupported project format.')
    image=check_file(d['image']);chm=check_file(d['chm']);rows=d['points'];settings=d['settings']
    if not isinstance(rows,list) or len(rows)>100_000:raise ValueError('Invalid or too many candidates.')
    if not isinstance(settings,dict) or settings.get('mode') not in ('CROWN','AI3D','Hybrid','3D','AI','MULTI','DENSE','RGB') or len(settings.get('params',[]))!=4:raise ValueError('Invalid analysis settings.')
    for key in ('target','patch','threshold','strength','prominence','min_area','max_area'):
        if not isinstance(settings.get(key),(int,float)) or not math.isfinite(settings[key]):raise ValueError('Invalid setting: '+key)
    if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in settings['params']):raise ValueError('Invalid parameter values.')
    if settings.get('mode') not in ('AI','MULTI','DENSE','RGB') and not chm:raise ValueError('Height model reference missing.')
    if settings.get('mode') in ('DENSE','RGB'):
        from PIL import Image
        from treecount_area import polygon
        with Image.open(image) as im:settings['analysis_area']=polygon(settings.get('analysis_area'),*im.size)
        if chm:raise ValueError('Focused image analysis must not reference a height model.')
        if settings['mode']=='RGB':
            if settings.get('rgb_policy','visible_crown_v1') not in ('visible_crown_v1','visible_crown_v2','visible_crown_v3','visible_crown_v4','visible_crown_v5','learned_crown_v1','contextual_crown_v1'):raise ValueError('Invalid RGB crown policy.')
            if settings.get('rgb_policy')=='contextual_crown_v1':
                from treecount_land import validate_model as validate_land
                validate_land(settings.get('terrain_model',{}))
            if settings.get('rgb_policy')=='learned_crown_v1' or (settings.get('rgb_policy')=='contextual_crown_v1' and 'learned_model' in settings):
                from treecount_learning import validate_model
                validate_model(settings.get('learned_model',{}))
            spacing=settings.get('rgb_spacing',2.5)
            if not isinstance(spacing,(int,float)) or not math.isfinite(spacing) or not 1.5<=spacing<=5:raise ValueError('Invalid RGB crown spacing.')
        if 'dense_min_width' in settings:
            width=settings['dense_min_width']
            if not isinstance(width,(int,float)) or not math.isfinite(width) or not .5<=width<=12:raise ValueError('Invalid minimum crown width.')

    points=[]
    for row in rows:
        c=Candidate(**row)
        if c.kind not in COLORS or not all(isinstance(n,(float,int)) and math.isfinite(n) for n in (c.x,c.y)):raise ValueError('Invalid candidate coordinate or classification.')
        for value in (c.area_m2,c.height_m,c.score):
            if value is not None and (not isinstance(value,(int,float)) or not math.isfinite(value)):raise ValueError('Invalid candidate measurement.')
        if c.bbox is not None and (len(c.bbox)!=4 or not all(math.isfinite(x) for x in c.bbox)):raise ValueError('Invalid AI box.')
        rings=tuple(tuple(tuple(q) for q in ring) for ring in c.contours)
        if any(len(q)!=2 or not all(math.isfinite(x) for x in q) for ring in rings for q in ring):raise ValueError('Invalid crown outline.')
        c=Candidate(c.x,c.y,c.kind,c.score,tuple(c.bbox) if c.bbox is not None else None,c.source,rings,c.area_m2,c.height_m);points.append(c)
    d.update(image=image,chm=chm,points=points)
    if not isinstance(d['stats'],dict) or not isinstance(d['overlays'],dict) or not isinstance(d['manual'],int):raise ValueError('Invalid project metadata.')
    return d
