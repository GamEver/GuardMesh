"""Local versioned correction for fixed-anchor GrowPatch outputs."""
from contextlib import contextmanager
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import time
import uuid

import numpy as np
from .mesh import (align, embed, inside, load, manifest, physical, read, remove,
                   require, safe, save, sha, stored, volume)


@contextmanager
def lock(work):
    import fcntl
    w=Path(work)
    require((w/'HEAD').is_file() and (w/'accepted').is_dir() and (w/'versions').is_dir(),
            'Expected a GuardMesh workspace, not a surface')
    with (w/'.lock').open('a') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def head(work):
    return read(Path(work)/'HEAD')


def current(work):
    w=Path(work)
    h=head(w)
    d=w/'versions'/h['id']
    require(manifest(d)==h['files'],'Changed revision. Open a verified backup.')
    return d/'mesh'


def session(work):
    w=Path(work)
    path=current(w)
    cfg=read(path.parent/'state.json')
    require(manifest(w/'accepted')==cfg['accepted'],'Changed checkpoint')
    return load(path),load(w/'accepted'),cfg


def relative(mesh, op):
    coords=np.array(op['relative_rc'],int)+align(mesh.xyz,mesh.seed)
    require(((coords>=0)&(coords<mesh.g.shape)).all(),'Operation outside grid')
    return tuple(coords.T)


def base_mask(w, mesh, cfg):
    m=load(Path(w)/'versions'/cfg['base']/'mesh')
    require(manifest(Path(w)/'versions'/cfg['base']/'mesh')==cfg['base_files'],'Base modified')
    return embed(m.marker,mesh.g.shape,m.offset(mesh,False))


def markers(w,mesh,cfg):
    mask=base_mask(w,mesh,cfg)
    for op in cfg['actions']:
        if op['active']:
            rc=relative(mesh,op)
            mask[rc]=np.maximum(mask[rc],255)
    return mask


def verify(mesh,parent,cfg):
    old=parent.place(mesh.g.shape,parent.offset(mesh,False))
    fixed=stored(old.x)
    for key in ('x','g','hidden'):
        require(np.array_equal(getattr(old,key)[fixed],getattr(mesh,key)[fixed]),'Checkpoint drift: '+key)
    require(not np.any((old.marker>0)&(mesh.marker!=old.marker)), 'Lost inherited exclusion')
    require(not np.any(mesh.visible & (mesh.marker>0)), 'Refilled exclusion')
    require(not np.any((stored(mesh.x)&~fixed)&~physical(mesh.x)), 'Invalid new XYZ')
    safe(mesh,old.visible,cfg['shape'])
    return old.visible


def commit(w,m,orig,cfg,kind,info,delta=(0,0)):
    w=Path(w)
    if kind!='init':
        require(np.array_equal(m.marker,markers(w,m,cfg)),'Exclusion drift')
    verify(m,orig,cfg)
    key=uuid.uuid4().hex
    d=w/'versions'/key
    d.mkdir(parents=True)
    refs=dict(accepted_uuid=orig.meta['uuid'], source_uuid=cfg['source'], revision=key,
              accepted_offset_rc=orig.offset(m,False).tolist())
    if kind=='resume':
        refs['native_uuid']=info['native_uuid']
    uid=m.write(d/'mesh',cfg['pitch'],kind,delta,refs)
    if kind=='init':
        cfg.update(base=key,base_files=manifest(d/'mesh'))
    else:
        cfg['previous']=head(w)['id']
    cfg.update(id=key,operation=kind,info=info)
    save(d/'state.json',cfg)
    save(w/'.HEAD.tmp',dict(id=key,files=manifest(d)))
    os.replace(w/'.HEAD.tmp',w/'HEAD')
    return dict(revision=key,uuid=uid,**info)


def reconcile(old,m,shape, *, native=True):
    """Restore every stored input coordinate, including non-displayable extrapolations."""
    lineage=m.meta.get('guardmesh',{})
    explicit=(not native and old.meta['uuid']!=m.meta['uuid'] and
              lineage.get('accepted_uuid')==old.meta['uuid'] and 'accepted_offset_rc' in lineage)
    delta=old.offset(m,check=native or (not explicit and old.meta['uuid']!=m.meta['uuid']))
    if explicit:
        require(lineage['accepted_offset_rc']==delta.tolist(),'Accepted offset disagrees with seed')
    a=old.place(m.g.shape,delta)
    locked=stored(a.x)
    blocking=(a.marker>0)|a.hidden
    if native:
        require((locked & stored(m.x)).sum() >= .75*locked.sum(),'Implausible loss of anchored support')
        require(m.meta.get('seed_surface_id')==old.meta['uuid'], 'Wrong native parent')
        require(np.array_equal(m.marker>0,blocking),'Native marker drift')
        require(not np.any(m.visible & blocking),'Native refill of excluded point')
        fresh=~(locked|blocking)
        require(not np.any(m.hidden & fresh),'Unexpected native hidden addition')
        require(not np.any(m.visible & fresh & (m.g<=old.g[old.visible].max())),
                'Invalid generation on a native addition')
    else:
        require(not np.any(m.visible & blocking),'Grown surface overwrote inherited exclusion')
        require(not np.any(m.hidden & a.visible),'Grown mask hides accepted point')
        require(not np.any((m.marker>0)&(a.marker>0)&(m.marker!=a.marker)),'Inconsistent inherited markers')
    present=locked & stored(m.x)
    diff=np.linalg.norm(m.x[present]-a.x[present],axis=-1)
    info=dict(offset_rc=delta.tolist(), protected=int(locked.sum()), moved=int((diff>0).sum()),
              missing=int((locked&~present).sum()), gen_changed=int((a.g[locked]!=m.g[locked]).sum()),
              max_shift=float(diff.max(initial=0)))
    if old.meta['uuid']!=m.meta['uuid']:
        require(present.sum()>=.75*locked.sum() and np.median(diff)<old.step*.5,
                'Insufficient geometric agreement at anchored offset')
    if native:
        m.marker=a.marker.copy()
        m.hidden=a.hidden.copy()
    else:
        require(not np.any((a.marker>0)&~locked&m.hidden),'Hidden point conflicts with empty inherited exclusion')
        both=m.hidden & a.hidden
        require(np.array_equal(m.x[both],a.x[both]) and np.array_equal(m.g[both],a.g[both]),
                'Conflicting hidden vertices')
        m.marker[a.marker>0]=a.marker[a.marker>0]
    for field in ('x','g','hidden'):
        getattr(m,field)[locked|blocking]=getattr(a,field)[locked|blocking]
    invalid=~physical(m.x)&~locked&stored(m.x)
    if native:
        m.x[invalid]=-1
        m.g[invalid]=0
    require(np.array_equal(m.x[locked],a.x[locked]) and np.array_equal(m.g[locked],a.g[locked]),
            'Unable to recover source vertices')
    info['clipped']=int(invalid.sum())+safe(m,a.visible,shape,prune=native)
    return delta,info


def destination(dest, forbidden):
    require(not dest.exists() and not any(dest.is_relative_to(p) for p in forbidden),
            'Use a new path outside all inputs and internal files')
    require(not any((p/'meta.json').is_file() or (p/'.zgroup').is_file() for p in dest.parents),
            'Do not nest inside a mesh or a volume')


def init(work,parent,grown,ct):
    w,parent,grown,ct=map(lambda p:Path(p).resolve(),(work,parent,grown,ct))
    destination(w,[parent,grown,ct])
    orig,m=load(parent),load(grown)
    meta=volume(ct)
    for item in (orig,m):
        pitch=item.meta.get('vc_gsfs_params',{}).get('voxelsize',meta['pitch'])
        require(np.isclose(pitch,meta['pitch']),'Voxel pitch differs from CT')
        require(inside(np.asarray(item.seed),meta['shape']),'Seed outside CT')
    if orig.meta['uuid']==m.meta['uuid']:
        require(manifest(parent)==manifest(grown),'Duplicate UUID with different contents')
    delta,info=reconcile(orig,m,meta['shape'],native=False)
    cfg=dict(**meta,ct=str(ct),inputs=[str(parent),str(grown),str(ct)],
             ct_files=manifest(ct),accepted=manifest(parent),
             source=m.meta['uuid'],input_files=manifest(grown),actions=[])
    volume(ct,True)
    w.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=w.parent) as tmp:
        root=Path(tmp)/'workspace'
        shutil.copytree(parent,root/'accepted')
        require(manifest(root/'accepted')==cfg['accepted'],'Changed during copy')
        result=commit(root,m,orig,cfg,'init',info)
        root.rename(w)
    return result


def preview(work,row,col,radius=5,*,pins=(),keep_faces=False,core_radius=None):
    m,orig,cfg=session(work)
    return remove(m,verify(m,orig,cfg),cfg['shape'],row,col,radius,
                  pins=pins,keep_faces=keep_faces,core_radius=core_radius)


def edit(work,row,col,radius=5,block=True,expected=None,*,pins=(),keep_faces=False,core_radius=None):
    with lock(work):
        m,orig,cfg=session(work)
        require(expected is None or expected==cfg['id'],'Stale preview. Reload first.')
        drop,info=remove(m,verify(m,orig,cfg),cfg['shape'],row,col,radius,
                         pins=pins,keep_faces=keep_faces,core_radius=core_radius)
        ref=align(m.xyz,m.seed)
        op=dict(id=len(cfg['actions'])+1, active=block, restored=False,
                relative_rc=(np.argwhere(drop)-ref).tolist(), xyz=m.x[drop].tolist(),
                gen=m.g[drop].tolist(), source=m.meta['uuid'], selection=info)
        cfg['actions'].append(op)
        m.x[drop]=-1
        m.g[drop]=0
        m.marker=markers(work,m,cfg)
        return commit(work,m,orig,cfg,'block' if block else 'remove',dict(action=op['id'],**info))


def change(work,action,mode,expected=None):
    """Only release one's own block. Restore never displaces later work."""
    with lock(work):
        m,orig,cfg=session(work)
        require(expected is None or expected==cfg['id'],'Stale state')
        require(1<=action<=len(cfg['actions']),'No such edit')
        op=cfg['actions'][action-1]
        rc=relative(m,op)
        if mode=='release':
            require(op['active'],'No active block')
            op['active']=False
        elif mode=='reblock':
            require(not op['restored'] and not stored(m.x)[rc].any(),'Slot reused or restored')
            cfg['actions'].append(dict(op,id=len(cfg['actions'])+1,active=True,copy_of=action))
            action=len(cfg['actions'])
        elif mode=='restore':
            require(not op['restored'] and not stored(m.x)[rc].any() and not m.marker[rc].any(),
                    'Release all overlapping blocks first. Occupied slots cannot be overwritten.')
            m.x[rc]=op['xyz']
            m.g[rc]=op['gen']
            op['restored']=True
        else:
            raise ValueError('Expected release, reblock or restore')
        m.marker=markers(work,m,cfg)
        return commit(work,m,orig,cfg,mode,dict(action=action))


def export(work,dest):
    dest=Path(dest).resolve()
    with lock(work):
        m,orig,cfg=session(work)
        verify(m,orig,cfg)
        w=Path(work).resolve()
        destination(dest,cfg['inputs']+[w/k for k in ['accepted','versions','attempts','.lock','HEAD','.HEAD.tmp']])
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            out=Path(tmp)/'mesh'
            shutil.copytree(current(work),out)
            require(manifest(out)==manifest(current(work)),'Export mismatch')
            out.rename(dest)
    return str(dest)


def resume(work,exe,normal,steps=1,soft=25,hard=28,rng=20261220,m7=None,expected=None):
    w=Path(work).resolve()
    with lock(w):
        old,orig,cfg=session(w)
        require(expected is None or expected==cfg['id'],'Stale state')
        dest=w/'attempts'/uuid.uuid4().hex
        dest.mkdir(parents=True)
        before=head(w)
        start=time.perf_counter()
        info=dict(attempt=dest.name,source_revision=cfg['id'],steps=steps,rng=rng)
        try:
            ct=Path(cfg['ct'])
            require(manifest(ct)==cfg['ct_files'],'CT changed or missing')
            require(steps>=1 and steps<65535-int(old.g.max()) and soft>0 and hard>0,'Invalid limits')
            require(old.step==int(old.step), 'Only integral native step sizes supported')
            exe=Path(exe).resolve()
            normal=Path(normal).resolve()
            require((normal/'metadata.json').is_file(), 'Normal grid directory missing')
            info.update(binary=sha(exe),normal_grid=str(normal),filter='r9' if m7 is not None else 'none')
            params=dict(mode='resume',resume_opt='skip',grow_steps=steps,seed_anchor_xyz=old.seed,
                        thread_limit=1,step_size=int(old.step),voxelsize=cfg['pitch'],min_area_cm=0.,
                        cache_size=134217728,time_limit_s=soft,normal_grid_path=str(normal))
            save(dest/'params.json',params)
            shutil.copytree(current(w),dest/'input')
            args=[str(exe),'--volume',str(ct),'--params',str(dest/'params.json'),
                  '--target-dir',str(dest/'mesh'),'--segment-name','mesh','--rng-seed',str(rng),
                  '--resume',str(dest/'input'),'--resume-opt','skip']
            tick=time.perf_counter()
            with (dest/'trace.log').open('w') as log:
                code=subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,cwd=dest,timeout=hard).returncode
            info.update(code=code,native_s=time.perf_counter()-tick)
            require(code==0,f'GrowPatch exited {code}. See {dest}/trace.log')
            m=load(dest/'mesh')
            info.update(native_uuid=m.meta['uuid'],stop=m.meta.get('stop_reason'))
            require(info['stop']=='generations' and int(m.g[m.visible].max())==
                    max(1,int(old.g[old.visible].max()))+steps, 'Incomplete solve: '+str(info['stop']))
            delta,report=reconcile(old,m,cfg['shape'])
            info.update(report)
            prior=old.place(m.g.shape,delta)
            info['candidates']=int((m.visible&~prior.visible).sum())
            if m7 is not None:
                from .r9 import split
                mask=volume(m7,True) if isinstance(m7,(str,Path)) and Path(m7).is_dir() else m7
                y,_=split(prior.xyz,m.xyz,m.seed,volume(ct,True),mask)
                drop=m.visible & ~stored(y)
                require(not np.any(drop&prior.visible),'R9 checkpoint loss')
                m.x[drop]=-1
                m.g[drop]=0
            info.update(added=int((m.visible&~prior.visible).sum()),seconds=time.perf_counter()-start)
            m.meta=dict(old.meta,vc_gsfs_params=params,vc_gsfs_mode='resume',
                        target_volume=m.meta.get('target_volume',ct.name))
            require(head(w)==before and current(w).is_dir(),'Concurrent change')
            if not info['added']:
                info['unchanged']=True
                save(dest/'result.json',info)
                return info
            save(dest/'result.json',info)
            return commit(w,m,orig,cfg,'resume',info,delta)
        except Exception as e:
            info.update(error=str(e),unchanged=head(w)==before,seconds=time.perf_counter()-start)
            save(dest/'result.json',info)
            raise
