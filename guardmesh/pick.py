"""A vertex footprint on a rooted quad surface. No reference labels or CT scores."""
import numpy as np
from scipy.ndimage import label, binary_dilation


def select(mesh, fixed, shape, row, col, radius, *, pins=(), keep_faces=False, core_radius=None):
    from .mesh import align, inside, quad, vertices, require
    require(all(type(x) is int for x in (row,col,radius)) and 1<=radius<=100,
            'Use integer face coordinates and a radius of 1..100')
    if core_radius is not None:
        require(type(core_radius) in (int,float) and 0 < core_radius <= radius,
                'Core radius must be positive and no larger than the outer radius.')
    valid=inside(mesh.xyz,shape)
    full=quad(valid).all(2)
    parent=quad(fixed & valid).all(2)
    added=full & ~parent
    require(0<=row<added.shape[0] and 0<=col<added.shape[1] and added[row,col],
            'Select a complete orange (new) face')
    # Follow only the clicked branch, and never take shared corner vertices.
    components,_=label(added)
    branch=components==components[row,col]
    eligible=vertices(branch) & ~fixed & ~vertices(added & ~branch)
    pin=np.zeros_like(valid)
    for r,c in pins:
        require(type(r) is int and type(c) is int and 0<=r<pin.shape[0] and
                0<=c<pin.shape[1] and valid[r,c], 'Pin a visible vertex')
        pin[r,c]=True
    eligible &= ~pin
    y,x=np.ogrid[:valid.shape[0],:valid.shape[1]]
    d=np.hypot(y-row-.5,x-col-.5)
    disk=d<=radius
    requested=disk & valid & ~fixed
    touched,_=label(branch & quad(requested).any(2))
    local=(touched==touched[row,col])
    require(type(keep_faces) is bool,'Expected a boolean face protection setting')
    fy,fx=np.ogrid[:added.shape[0],:added.shape[1]]
    outside_faces=added & (np.hypot(fy-row,fx-col)>radius)
    if keep_faces:
        eligible &= ~vertices(outside_faces)
    aim=disk & eligible & vertices(local) & ~vertices(branch & ~local)
    if core_radius is None:
        require(aim.any(),'No editable vertex under this brush')
    # All retained additions must still lie on at least one full quad reached
    # by edge adjacency from a parent face touching the stored seed.
    ids,_=label(parent)
    i,j=align(mesh.xyz,mesh.seed)
    roots=np.unique(ids[max(0,i-1):i+1,max(0,j-1):j+1])
    anchored=np.isin(ids,roots[roots!=0])
    # Keep the previous two-contact rule on newly separated pieces. Preserve
    # existing one-contact branches unchanged unless removed in full.
    rim=binary_dilation(parent)
    contacts=np.bincount(components[rim], minlength=int(components.max())+1)
    needed=np.minimum(2,contacts[components])
    def closure(cut):
        remaining=full & ~quad(cut).any(2)
        q,_=label(remaining)
        linked=np.isin(q,np.unique(q[anchored])) & (q!=0)
        groups,n=label(linked & added)
        counts=np.bincount(groups[rim],minlength=n+1)
        supporting=(groups>0) & (counts[groups]>=needed)
        return valid & ~fixed & ~vertices(supporting)

    # A core cut starts with the mandatory points. Removing additional vertices
    # cannot recover a lost path or add rim contacts to a disconnected piece.
    # Keep every supported point, and never silently relax the requested core.
    details={}
    if core_radius is not None:
        core=requested & (d<=core_radius)
        require(core.any(),'No new vertices in the core. Increase the core radius.')
        drop=closure(core)
        for mask,why in (
                (pin, 'a keep pin'),
                (~disk, 'the outer radius'),
                (vertices(outside_faces) if keep_faces else False, 'a protected outer face'),
                (~aim, 'a separate branch or shared corner')):
            conflict=np.argwhere(drop & mask)
            if conflict.size:
                r,c=conflict[0]
                raise ValueError(f'Core cut conflicts with {why} at vertex ({r}, {c}). '
                                 'Review the selection or reduce the core radius.')
        cleanup=np.argwhere(drop & ~core)
        details=dict(core_radius=core_radius,core_vertices=int(core.sum()),
                     cleanup_vertices=len(cleanup),cleanup=cleanup.tolist())

    # The default brush fills as much of the outer disk as support permits.
    limit=aim
    def fit(cut):
        dropped=closure(cut)
        return None if (dropped & ~limit).any() else dropped
    if core_radius is None:
        drop=fit(aim)
    if drop is None:
        levels=np.unique(d[aim])
        lo,hi=0,len(levels)
        while lo+1<hi:
            k=(lo+hi)//2
            if fit(aim & (d<=levels[k-1])) is None:
                hi=k
            else:
                lo=k
        cut=aim & (d<levels[lo])
        drop=fit(cut)
        require(drop is not None,'No supported cut')
        def refine(base,points):
            if not len(points):
                return base
            probe=base.copy()
            probe[tuple(points.T)]=True
            trial=fit(probe)
            if trial is not None:
                return trial
            if len(points)==1:
                return base
            k=len(points)//2
            return refine(refine(base,points[:k]),points[k:])
        pending=np.argwhere(aim & ~drop)
        order=np.argsort(d[tuple(pending.T)],kind='stable')
        drop=refine(drop,pending[order])
    gone=quad(drop).any(2)&added
    require(gone[row,col],'The selected face supports a protected or distant part. Move the brush.')
    crossing=int((gone & outside_faces).sum())
    require(not keep_faces or crossing==0, 'Cannot retain the outer faces')
    return drop,dict(keep_faces=keep_faces,outer_faces=crossing,uv=[row,col],radius=radius,removed=int(gone.sum()),vertices=int(drop.sum()),
        branch=int(components[row,col]),before=int(added.sum()),after=int((added&~gone).sum()),
        requested=int(requested.sum()),kept=np.argwhere(requested&~drop).tolist(),
        outside=np.argwhere(drop&~disk).tolist(),protected=int((disk&fixed&valid).sum()),
        pins=np.argwhere(pin).tolist(),strict=True,**details)
