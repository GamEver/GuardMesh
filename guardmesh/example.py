"""Generate a small synthetic, purely local editing fixture with no upstream data."""
from pathlib import Path
import sys
import numpy as np
from .mesh import Mesh,save

def example(root):
    root=Path(root)
    root.mkdir()
    volume=root/'ct.zarr'
    level=volume/'0'
    level.mkdir(parents=True)
    save(volume/'.zgroup',dict(zarr_format=2))
    axes=[dict(name=k,type='space',unit='micrometer') for k in 'zyx']
    ds=dict(path='0',coordinateTransformations=[dict(type='scale',scale=[9.6]*3)])
    save(volume/'.zattrs',dict(multiscales=[dict(version='0.4',axes=axes,datasets=[ds])]))
    save(level/'.zarray',dict(zarr_format=2,shape=[64]*3,chunks=[64]*3,dtype='|u1',
        compressor=None,filters=None,order='C',fill_value=0,dimension_separator='.'))
    z,y,x=np.indices((64,64,64))
    a=z-32-(x-32)*.25
    raw=20+110*np.exp(-a*a/5)+87*np.exp(-(a-9)**2/6)
    np.clip(raw+np.random.default_rng(1).normal(0,4,raw.shape),0,255).astype('u1').tofile(level/'0.0.0')
    r,c=np.indices((13,13))
    meta=dict(format='tifxyz',type='seg',scale=[.25,.25],uuid='example',
              seed_anchor=dict(version=1,mode='fixed-vertex',xyz=[32,32,32]))
    for name,limit in [('parent',7),('grown',11)]:
        xyz=np.stack((4*c+8,4*r+8,c+26),axis=-1).astype('f4')
        keep=(r>=2)&(r<=10)&(c>=2)&(c<=limit)
        xyz[~keep]=-1
        gen=np.where(keep,1+np.maximum(0,c-7),0).astype('u2')
        m=Mesh(xyz,gen,np.zeros_like(keep),np.zeros_like(gen,dtype='u1'),meta)
        meta['uuid']=m.write(root/name,9.6,'example',(0,0),{})

if __name__=='__main__':
    example(sys.argv[1] if len(sys.argv)>1 else 'example')
