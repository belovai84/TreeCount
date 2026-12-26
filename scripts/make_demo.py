"""Generate fictional test rasters with six visible crown centres, not real survey data."""
import argparse
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory',type=Path)
args=parser.parse_args()
args.directory.mkdir(parents=True,exist_ok=True)
w,h=600,400
y,x=np.mgrid[:h,:w]
rng=np.random.default_rng(42)
z=np.full((h,w),43.,dtype=np.float32)
height=np.zeros((h,w),dtype=np.float32)
centres=[(75,90),(190,110),(310,85),(460,120),(145,280),(365,285)]
for i,(cx,cy) in enumerate(centres):
    rr=((x-cx)**2+(y-cy)**2)/(19+i%3*3)**2
    z+=75*np.exp(-rr/2)
    height=np.maximum(height,np.where(rr<3, (12+i*2)*np.exp(-rr/3),0))
z+=rng.normal(0,8,z.shape)
rgb=np.clip(np.stack([z*.84,z*1.12,z*.7]),0,255).astype('uint8')
# Fictional coordinates, only for exercising metric georeferencing.
meta=dict(driver='GTiff',width=w,height=h,crs='EPSG:32634',transform=from_origin(500000,6000000,.1,.1),compress='deflate')
for name,data in [('synthetic_ortho.tif',rgb),('synthetic_chm.tif',height[None,:,:])]:
    path=args.directory/name
    if path.exists():raise FileExistsError(path)
    with rasterio.open(path,'w',count=data.shape[0],dtype=data.dtype,**meta) as ds:
        ds.write(data)
print('Wrote fictional synthetic fixtures. Visible planted crown centres:',centres)
