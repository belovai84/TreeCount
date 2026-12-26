"""Local WebODM output discovery and conservative CHM creation."""
from dataclasses import dataclass
from pathlib import Path
import math
import numpy as np
from scipy import ndimage as ndi

@dataclass(frozen=True)
class Project:
    ortho: Path
    chm: Path | None = None
    dsm: Path | None = None
    dtm: Path | None = None
    cloud: Path | None = None

    @property
    def can_generate(self):
        return bool((self.dsm and self.dtm) or self.cloud)


def discover(root):
    root=Path(root)
    # Exact canonical WebODM paths; do not walk the EPT point-cloud tiles or
    # accidentally pick NDVI, unrelated TIFFs, or an adjacent survey.
    candidates=[]
    for folder in (root,root/'all'):
        ortho=folder/'odm_orthophoto'/'odm_orthophoto.tif'
        if ortho.is_file(): candidates.append((folder,ortho))
        elif (folder/'odm_orthophoto.tif').is_file(): candidates.append((folder,folder/'odm_orthophoto.tif'))
    if not candidates: raise ValueError('No WebODM orthophoto (odm_orthophoto.tif) found.')
    if len(candidates)>1:raise ValueError('Multiple WebODM orthophotos found; select the individual project folder.')
    folder,ortho=candidates[0]
    def first(*paths):return next((p for p in paths if p.is_file()),None)
    chm=first(folder/'chm.tif',folder/'odm_dem'/'chm.tif',ortho.parent/'treecount_chm.tif')
    dsm=first(folder/'odm_dem'/'dsm.tif',folder/'dsm.tif')
    dtm=first(folder/'odm_dem'/'dtm.tif',folder/'dtm.tif')
    cloud=first(folder/'odm_georeferencing'/'odm_georeferenced_model.laz',folder/'odm_georeferencing'/'odm_georeferenced_model.las')
    return Project(ortho,chm,dsm,dtm,cloud)


def metric_crs(crs):
    return bool(crs and crs.is_projected and crs.linear_units.lower() in ('metre','meter','metres','meters','m'))


def make_grid(bounds,res=.25,max_cells=6_000_000):
    xmin,ymin,xmax,ymax=map(float,bounds)
    if not all(map(math.isfinite,(xmin,ymin,xmax,ymax))) or xmax<=xmin or ymax<=ymin:raise ValueError('Invalid survey bounds.')
    res=max(res,math.sqrt((xmax-xmin)*(ymax-ymin)/max_cells),max(xmax-xmin,ymax-ymin)/8192)
    while True:
        w,h=math.ceil((xmax-xmin)/res),math.ceil((ymax-ymin)/res)
        if w*h<=max_cells:break
        res*=1.005
    return xmin,ymax,res,w,h


def fill_near(grid,res,max_distance):
    good=np.isfinite(grid)
    if not good.any():return np.full_like(grid,np.nan)
    distance,indices=ndi.distance_transform_edt(~good,return_indices=True,sampling=res)
    return np.where(good,grid,np.where(distance<=max_distance,grid[tuple(indices)],np.nan)).astype('float32')


def accumulate(surface,ground,x,y,z,cls,xmin,ymax,res,low=None):
    h,w=surface.shape
    x,y,z,cls=map(np.asarray,(x,y,z,cls))
    good=np.isfinite(x)&np.isfinite(y)&np.isfinite(z)&~np.isin(cls,[7,18])
    x,y,z,cls=x[good],y[good],z[good],cls[good]
    c=np.floor((x-xmin)/res).astype('int64');r=np.floor((ymax-y)/res).astype('int64')
    good=(r>=0)&(r<h)&(c>=0)&(c<w)
    r,c,z,cls=r[good],c[good],z[good],cls[good]
    np.maximum.at(surface,(r,c),z)
    if low is not None:np.minimum.at(low,(r,c),z)
    ground_idx=cls==2
    np.minimum.at(ground,(r[ground_idx],c[ground_idx]),z[ground_idx])


def subtract_height(dsm,dtm):
    valid=np.isfinite(dsm)&np.isfinite(dtm)
    if not valid.any():raise ValueError('No valid surface/ground coverage.')
    return np.where(valid,np.maximum(0,dsm-dtm),np.nan).astype('float32')


def estimate_ground(low,res,max_support=20.):
    """Approximate a terrain raster from unclassified cell minima. Progressive
    morphological openings reject raised structures; interpolate only between
    remaining low-surface anchors. This is NOT a measured DTM, and large
    vegetation-covered areas without visible ground remain intrinsically ambiguous.
    """
    from scipy.interpolate import LinearNDInterpolator
    # Coarsen to ~1.5 m, bounded number of anchors for triangulation.
    h,w=low.shape;factor=max(1,int(math.ceil(1.5/res)),int(math.ceil(math.sqrt(h*w/140_000))))
    ch,cw=math.ceil(h/factor),math.ceil(w/factor);spacing=res*factor
    pad=np.full((ch*factor,cw*factor),np.inf,dtype='float32');pad[:h,:w]=np.where(np.isfinite(low),low,np.inf)
    coarse=pad.reshape(ch,factor,cw,factor).min(axis=(1,3));del pad
    observed=np.isfinite(coarse)
    if observed.sum()<12:raise ValueError('Too few observed low-surface cells to estimate terrain.')
    dist,idx=ndi.distance_transform_edt(~observed,return_indices=True,sampling=spacing)
    filled=coarse[tuple(idx)];median=ndi.median_filter(filled,size=3)
    # Reject isolated low photogrammetry artifacts; avoid accepting them as ground.
    anchors=observed&(coarse>=median-max(2.5,spacing))
    filled=np.where(anchors,coarse,median)
    for metres in (3.,6.,12.,24.,36.):
        radius=max(1,int(round(metres/(2*spacing))));size=2*radius+1
        opened=ndi.grey_opening(filled,size=(size,size),mode='nearest')
        # Larger windows tolerate more slope but not a full tree/building height.
        tolerance=min(3.,.45+.075*metres)
        anchors&=(coarse-opened)<=tolerance
        if anchors.sum()<12:raise ValueError('Too few terrain anchors after filtering.')
        # Replace removed objects by the lower opened surface for the next scale.
        filled=np.where(anchors,coarse,opened)
    r,c=np.nonzero(anchors);coords=np.column_stack(((r+.5)*factor-.5,(c+.5)*factor-.5))
    if np.linalg.matrix_rank(coords-coords.mean(axis=0))<2:raise ValueError('Terrain anchors do not cover a two-dimensional area.')
    # Interpolate a coarse terrain, then upsample with validity weighting. Avoid
    # creating terrain across distant gaps or outside the surveyed surface.
    ir,ic=np.mgrid[:ch,:cw];query=np.column_stack(((ir.ravel()+.5)*factor-.5,(ic.ravel()+.5)*factor-.5))
    interpolator=LinearNDInterpolator(coords,coarse[anchors].astype(float),fill_value=np.nan)
    model=interpolator(query).reshape(ch,cw).astype('float32')
    d,idx=ndi.distance_transform_edt(~anchors,return_indices=True,sampling=spacing)
    # Permit small extrapolation near the boundary but not across wide gaps.
    model=np.where(np.isfinite(model),model,np.where(d<=min(4.,max_support),coarse[tuple(idx)],np.nan))
    model=np.where(d<=max_support,model,np.nan)
    dest=np.empty((h,w),dtype='float32')
    for row in range(0,h,256):
        end=min(h,row+256);rr,cc=np.meshgrid((np.arange(row,end)+.5)/factor-.5,(np.arange(w)+.5)/factor-.5,indexing='ij')
        good=np.isfinite(model);weights=ndi.map_coordinates(good.astype('float32'),[rr,cc],order=1,mode='nearest');val=ndi.map_coordinates(np.where(good,model,0),[rr,cc],order=1,mode='nearest')
        dest[row:end]=np.divide(val,weights,out=np.full_like(val,np.nan),where=weights>=.99)
    return dest,{'anchors':int(anchors.sum()),'coarse_resolution':float(spacing)}


def chm_from_grids(surface,ground,low,res,progress=lambda _:None):
    s=fill_near(surface,res,.75);observed=np.isfinite(s)
    if not observed.any():raise ValueError('No valid points in point cloud.')
    if np.count_nonzero(np.isfinite(ground))>=10:
        g=fill_near(ground,res,8.)
        if (observed&np.isfinite(g)).sum()>=.8*observed.sum():
            return subtract_height(s,g),'Class-2 ground LAZ/LAS (nearest ground, experimental)'
    progress('terrain');g,meta=estimate_ground(low,res)
    coverage=float((observed&np.isfinite(g)).sum()/observed.sum())
    if coverage<.5:raise ValueError('Insufficient terrain support. Select existing CHM or DSM + DTM.')
    return subtract_height(s,g),f'Estimated ground (experimental); coverage {coverage:.0%}; {meta["anchors"]} anchors'


def chm_metadata(path):
    try:
        import rasterio
        with rasterio.open(path) as src:return src.tags().get('TREECOUNT_CHM_SOURCE') or Path(path).name
    except Exception:return Path(path).name


def cloud_height(path,progress=lambda _:None):
    import rasterio
    from rasterio.crs import CRS
    from rasterio.transform import from_origin
    try:import laspy
    except ImportError as e:raise ValueError('LAZ/LAS import needs laspy and, for LAZ, lazrs. Select an existing CHM or use DSM + DTM instead.') from e
    with laspy.open(path) as reader:
        source=reader.header.parse_crs()
        crs=CRS.from_wkt(source.to_wkt()) if source else None
        if not metric_crs(crs):raise ValueError('Point cloud requires a projected metre-based CRS.')
        lo,hi=reader.header.mins,reader.header.maxs
        xmin,ymax,res,w,h=make_grid((lo[0],lo[1],hi[0],hi[1]))
        surface=np.full((h,w),-np.inf,dtype='float32');ground=np.full((h,w),np.inf,dtype='float32');low=np.full((h,w),np.inf,dtype='float32')
        for chunk in reader.chunk_iterator(500_000):
            accumulate(surface,ground,chunk.x,chunk.y,chunk.z,chunk.classification,xmin,ymax,res,low)
        for grid in (surface,ground,low):grid[~np.isfinite(grid)]=np.nan
        height,source=chm_from_grids(surface,ground,low,res,progress)
        return height,from_origin(xmin,ymax,res,res),crs,source


def dem_height(dsm,dtm):
    import rasterio
    from rasterio.transform import from_origin
    from rasterio.warp import reproject,Resampling
    from rasterio.vrt import WarpedVRT
    with rasterio.open(dsm) as a,rasterio.open(dtm) as b:
        if not metric_crs(a.crs) or not metric_crs(b.crs):raise ValueError('DSM and DTM need projected metre-based CRS.')
        xmin,ymax,res,w,h=make_grid(a.bounds,max(.25,*map(abs,a.res),*map(abs,b.res)))
        tr=from_origin(xmin,ymax,res,res)
        arrays=[]
        for src in (a,b):
            with WarpedVRT(src,crs=a.crs,transform=tr,width=w,height=h,dtype='float32',nodata=float('nan'),resampling=Resampling.bilinear) as vrt:
                arrays.append(vrt.read(1,masked=True).filled(np.nan))
        return subtract_height(*arrays),tr,a.crs


def generate_chm(project,target,progress=lambda _:None):
    import rasterio
    import tempfile,os
    target=Path(target)
    if target.exists():raise FileExistsError('Refusing to overwrite an existing height model.')
    progress('chm')
    if project.dsm and project.dtm:height,tr,crs=dem_height(project.dsm,project.dtm);source='DSM–DTM'
    elif project.cloud:height,tr,crs,source=cloud_height(project.cloud,progress)
    else:raise ValueError('No DSM/DTM pair or point cloud available.')
    target.parent.mkdir(parents=True,exist_ok=True)
    # Write atomically and never replace an existing source file.
    fd,tmp=tempfile.mkstemp(suffix='.tif',dir=target.parent);os.close(fd)
    try:
        with rasterio.open(tmp,'w',driver='GTiff',width=height.shape[1],height=height.shape[0],count=1,dtype='float32',transform=tr,crs=crs,nodata=np.nan,compress='deflate') as ds:
            ds.write(height,1);ds.update_tags(TREECOUNT_CHM_SOURCE=source)
        os.link(tmp,target)
    finally:os.unlink(tmp)
    return str(target),source
