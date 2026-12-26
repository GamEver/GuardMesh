"""Conservative tifxyz codec. Arrays and offsets inside this module are row, column."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import uuid

import numpy as np
from scipy.ndimage import label
import tifffile


def read(path):
    return json.loads(Path(path).read_text())


def save(path, obj):
    Path(path).write_text(json.dumps(obj, sort_keys=True, allow_nan=False, indent=2)+'\n')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def manifest(path):
    return {str(f.relative_to(path)): sha(f) for f in sorted(Path(path).rglob('*')) if f.is_file()}


def stored(x):
    return ~np.all(x == -1, -1)


def physical(x):
    return (x[...,2] > 0) & (x != -1).all(-1)


def align(x, p):
    uv = np.argwhere((x == p).all(-1))
    require(len(uv) == 1, 'Expected exactly one visible fixed seed')
    return uv[0]


def embed(a, shape, delta, fill=0):
    i, j = delta
    r, c = a.shape[:2]
    require(i >= 0 and j >= 0 and i+r <= shape[0] and j+c <= shape[1], 'Cropped grid')
    out = np.full((*shape, *a.shape[2:]), fill, a.dtype)
    out[i:i+r, j:j+c] = a
    return out


def quad(a):
    return np.stack((a[:-1,:-1], a[:-1,1:], a[1:,1:], a[1:,:-1]), 2)


def vertices(q):
    v = np.zeros(np.add(q.shape, 1), bool)
    for i,j in np.ndindex(2,2):
        v[i:i+q.shape[0],j:j+q.shape[1]] |= q
    return v


def inside(x, shape):
    return physical(x) & ((x >= 0) & (x <= np.asarray(shape[::-1])-1)).all(-1)


def volume(path, load=False):
    """Small, complete, uncompressed OME-Zarr v2 crops. Fail on missing chunks."""
    path = Path(path)
    md = read(path/'.zattrs')['multiscales'][0]
    ds = md['datasets'][0]
    pitch = next(it['scale'] for it in ds['coordinateTransformations'] if it['type']=='scale')
    require([ax['name'] for ax in md['axes']]==list('zyx') and ds['path']=='0' and
            len(pitch)==3 and len(set(pitch))==1 and pitch[0]>0 and
            all(ax['unit']=='micrometer' for ax in md['axes']) and
            len(ds['coordinateTransformations'])==1 and not md.get('coordinateTransformations'),
            'Use a local isotropic ZYX micrometer crop, no transforms except scale')
    folder = path/'0'
    m = read(folder/'.zarray')
    s, c = np.array(m['shape']), np.array(m['chunks'])
    require(m['zarr_format']==2 and m['dtype']=='|u1' and not m['compressor'] and not m['filters']
            and m['order']=='C' and m.get('dimension_separator','.')=='.' and len(s)==len(c)==3
            and min(s)>0 and min(c)>0 and np.prod(s, dtype=object)<=512**3,
            'Expected uncompressed uint8 C-order local Zarr v2, <=128 Mi voxels')
    if not load:
        return dict(shape=s.tolist(), pitch=pitch[0])
    a = np.empty(s, 'u1')
    for k in np.ndindex(*((s+c-1)//c)):
        p = folder/'.'.join(map(str,k))
        start = c*k
        sl = tuple(slice(i,i+n) for i,n in zip(start,c))
        tile = np.fromfile(p, 'u1').reshape(c)
        a[sl] = tile[tuple(slice(n) for n in a[sl].shape)]
    return a


@dataclass
class Mesh:
    x: np.ndarray
    g: np.ndarray
    hidden: np.ndarray
    marker: np.ndarray
    meta: dict

    @property
    def visible(self):
        return physical(self.x) & ~self.hidden

    @property
    def xyz(self):
        return np.where(self.visible[...,None], self.x, np.float32(-1))

    @property
    def seed(self):
        return self.meta['seed_anchor']['xyz']

    @property
    def step(self):
        return 1 / self.meta['scale'][0]

    def place(self, shape, delta):
        return Mesh(embed(self.x,shape,delta,-1), embed(self.g,shape,delta),
                    embed(self.hidden,shape,delta), embed(self.marker,shape,delta), self.meta)

    def offset(self, dest, check=True):
        require(self.seed==dest.seed and self.meta['scale']==dest.meta['scale'], 'Seed or scale mismatch')
        delta = align(dest.xyz,self.seed)-align(self.xyz,self.seed)
        if check:
            require(dest.meta.get('grid_offset')==delta[::-1].tolist(), 'Grid offset disagrees with seed')
        return delta

    def metadata(self, pitch):
        v = self.visible
        # VC surfaceGridArea includes each valid triangle at partial boundaries.
        q, mask = quad(self.x.astype(float)), quad(v)
        area = 0.
        for idx in ([0,1,2],[0,2,3]):
            a,b,c = q[mask[:,:,idx].all(-1)][:,idx].transpose(1,0,2)
            area += float(np.linalg.norm(np.cross(b-a,c-a),axis=-1).sum()*.5)
        require(area>0, 'Empty surface')
        return dict(max_gen=int(self.g[v].max()), bbox=[self.x[stored(self.x)&~self.hidden].min(0).tolist(), self.x[stored(self.x)&~self.hidden].max(0).tolist()],
                    area_vx2=area, area_cm2=area*(pitch/10000)**2)

    def write(self, path, pitch, op, delta, refs):
        path = Path(path)
        path.mkdir()
        parent = self.meta['uuid']
        fields = dict(self.meta, **self.metadata(pitch))
        fields.update(uuid=str(uuid.uuid4()), parent_uuid=parent, seed_surface_id=parent,
                      source='guardmesh', seed=self.seed, grid_offset=list(map(int,delta[::-1])),
                      postprocess=op, guardmesh=refs)
        # Object-store dimensions refer to the input grid. Shape is explicit
        # in the six TIFFs, and may have changed during native expansion.
        for key in ('elapsed_time_s','stop_reason','native_stop','tiff_dimensions'):
            fields.pop(key,None)
        save(path/'meta.json', fields)
        def put(key,array):
            tifffile.imwrite(path/(key+'.tif'),array,metadata=None)
        for axis,arr in zip('xyz',self.x.transpose(2,0,1)):
            put(axis, arr)
        put('generations', self.g)
        put('mask', self.visible.astype('u1')*255)
        put('growth_exclusions', self.marker)
        other = load(path)
        for key in ('x','g','hidden','marker'):
            require(np.array_equal(getattr(other,key),getattr(self,key)), 'Round-trip mismatch: '+key)
        require(all(fields[k]==v for k,v in other.metadata(pitch).items()), 'Metadata mismatch')
        return fields['uuid']


def load(path):
    path = Path(path)
    m = read(path/'meta.json')
    require(m.get('format')=='tifxyz' and m.get('uuid') and m.get('seed_anchor',{}).get('mode')=='fixed-vertex',
            'Need tifxyz, UUID and fixed-vertex seed_anchor')
    require(m['seed_anchor'].get('version')==1,'Expected seed_anchor version 1')
    require(m.get('coordinates',{}).get('scale_factor',1)==1, 'Use the same voxel frame as the local CT')
    scale=m['scale']
    require(len(scale)==2 and scale[0]==scale[1] and np.isfinite(scale[0]) and scale[0]>0,
            'Unsupported grid scale')
    names = set(p.name for p in path.iterdir())
    extra = names - {'meta.json','mask.tif','growth_exclusions.tif','.DS_Store',
                     'x.tif','y.tif','z.tif','generations.tif'}
    require(not extra, f'Unsupported channels or sidecars: {sorted(extra)}. Input unchanged.')
    def get(key):
        with tifffile.TiffFile(path/(key+'.tif')) as f:
            require(len(f.pages)==1 and f.pages[0].photometric==1, 'Expected one grayscale image')
            page=f.pages[0]
            require(page.tags.get('Orientation') is None or page.tags['Orientation'].value==1,
                    'Only top-left orientation is supported')
            if page.compression==5:  # LZW in the VC3D object-store exporter
                from PIL import Image
                with Image.open(path/(key+'.tif')) as img:
                    result=np.array(img)
                require(result.dtype==page.dtype and result.shape==page.shape,'Lossy TIFF conversion')
                return result
            return f.asarray()
    channels = [get(k) for k in 'xyz']
    require(all(a.dtype==np.float32 for a in channels),'XYZ channels must be float32')
    x = np.stack(channels,axis=-1)
    g = get('generations')
    require(x.dtype==np.float32 and g.dtype==np.uint16 and g.ndim==2 and x.shape==(*g.shape,3)
            and np.isfinite(x).all() and min(g.shape)>1, 'Need finite float32 XYZ and uint16 generations')
    valid = stored(x)
    require(not np.any(valid & (x==-1).any(-1)), 'Ambiguous XYZ sentinel')
    marker=get('growth_exclusions') if 'growth_exclusions.tif' in names else np.zeros(g.shape,'u1')
    require(marker.shape==g.shape and marker.dtype==np.uint8,'Invalid growth_exclusions')
    if 'mask.tif' in names:
        mask=get('mask')
        require(mask.shape==g.shape and mask.dtype==np.uint8 and np.isin(mask,[0,255]).all(),
                'Only same-resolution, binary 0/255 mask supported')
        require(not np.any((mask>0)&(marker>0)), 'Mask overrides conflicting exclusion. Resolve before importing.')
        hidden=physical(x)&(mask==0)
    else:
        hidden=physical(x)&(marker>0)
    require(not np.any((g!=0)&~valid&(marker==0)), 'Orphan generation. A VC3D store export may have dropped extrapolations. Use the source checkpoint.')
    mesh=Mesh(x,g,hidden,marker,m)
    require(len(mesh.seed)==3, 'Invalid seed')
    align(mesh.xyz,mesh.seed)
    return mesh


def safe(mesh, fixed, shape, prune=False):
    """Keep only complete edge-connected additions with local, consistently oriented seams."""
    x, v = mesh.xyz, mesh.visible
    fresh = v & ~fixed
    valid = inside(x,shape)
    old = quad(valid & fixed).all(-1)
    ids,_ = label(old)
    i,j = align(x,mesh.seed)
    reach = np.unique(ids[max(0,i-1):i+1, max(0,j-1):j+1])
    require(np.any(reach>0), 'No in-volume parent face at seed')
    roots = np.isin(ids,reach[reach>0])
    while True:
        usable = valid & (fixed | fresh)
        full = quad(usable).all(-1)
        added = full & ~old
        q = quad(x.astype(float))
        edges = np.roll(q,-1,axis=2)-q
        normals = np.cross(edges,np.roll(edges,-1,axis=2))
        center = normals.mean(2)
        length = np.linalg.norm(edges,axis=-1)
        bad = ((length<mesh.step*.5)|(length>mesh.step*1.5)).any(2)
        bad |= ((normals*center[:,:,None,:]).sum(3)<=0).any(2)
        for axis in (0,1):
            for direction in (-1,1):
                nb = np.roll(full,direction,axis=axis)
                nb[(slice(None),)*axis+(0 if direction==1 else -1,)]=False
                bad |= nb & ((center*np.roll(center,direction,axis=axis)).sum(2)<=0)
        # A boundary can carry one triangle even without a full quad. Its
        # horizontal/vertical edges meet the opposite triangle of a neighbor.
        live=quad((fixed & v) | (fresh & valid))
        original=quad(fixed & v)
        forbidden=np.zeros_like(v)
        for idx,side,neighbors in (([0,1,2],[0,1],[(0,1),(1,-1)]),
                                   ([2,3,0],[2,3],[(0,-1),(1,1)])):
            part=live[:,:,idx].all(-1)
            origin=original[:,:,idx].all(-1)
            t=normals[:,:,side[0]]
            reject=((length[:,:,side]<mesh.step*.5)|(length[:,:,side]>mesh.step*1.5)).any(2)
            reject |= np.linalg.norm(t,axis=2)<mesh.step**2*.05
            opposite=(side[0]+2)%4
            for axis,step in neighbors:
                exists=np.roll(live[:,:,[opposite,(opposite+1)%4,(opposite+2)%4]].all(-1),step,axis=axis)
                exists[(slice(None),)*axis+(0 if step==1 else -1,)]=False
                reject |= exists & ((t*np.roll(normals[:,:,opposite],step,axis=axis)).sum(2)<=0)
            forbidden |= vertices(part & ~origin & reject)
        keep = fresh & ~vertices(added & bad) & ~forbidden
        ids,_ = label(quad(valid & (fixed|keep)).all(-1))
        keep &= vertices(np.isin(ids,np.unique(ids[roots])) & (ids>0))
        if np.array_equal(keep,fresh):
            break
        require(prune, 'New out-of-bounds, isolated, dangling, folded or stretched geometry')
        fresh=keep
    reject=v & ~fixed & ~fresh
    mesh.x[reject]=-1
    mesh.g[reject]=0
    return int(reject.sum())


def remove(mesh,fixed,shape,row,col,radius,*,pins=(),keep_faces=False,core_radius=None):
    from .pick import select
    return select(mesh,fixed,shape,row,col,radius,pins=pins,keep_faces=keep_faces,core_radius=core_radius)
