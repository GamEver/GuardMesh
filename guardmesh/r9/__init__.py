"""Optional R9 local filter for a protected continuation. See README.md."""

from os import PathLike
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation, label

from ._trace import quads, votes

__all__ = ["split"]


def _volume(source, name):
    if isinstance(source, (str, PathLike)):
        path = Path(source)
        if path.suffix == '.npy':
            source = np.load(path, mmap_mode='r', allow_pickle=False)
        elif path.suffix == '.npz':
            with np.load(path, allow_pickle=False) as f:
                key = 'raw' if name == 'm7' and name not in f else name
                if key not in f:
                    raise ValueError(f'Missing {name} array in {path}')
                source = f[key]
        else:
            raise ValueError('R9 expects local .npy or .npz files or NumPy arrays')
    a = np.asarray(source)
    if a.ndim != 3 or min(a.shape) < 2 or a.dtype != np.uint8:
        raise ValueError(f'{name} must be an unsigned 8-bit ZYX volume')
    return a


def _locate(x, seed):
    if (x.ndim != 3 or x.shape[2] != 3 or min(x.shape[:2]) < 2
            or x.dtype.kind != 'f' or x.dtype.itemsize not in (4, 8)
            or not np.isfinite(x).all()):
        raise ValueError('Expected finite H x W x 3 floating-point XYZ coordinates')
    indices = np.argwhere((x == seed).all(2))
    if len(indices) != 1:
        raise ValueError('R9 requires a unique fixed seed in both surfaces')
    return indices[0]


def _fixed(parent, x, seed, pivot):
    lo = pivot - _locate(parent, seed)
    hi = lo + parent.shape[:2]
    if np.any(lo < 0) or np.any(hi > x.shape[:2]):
        raise ValueError('R9 requires the entire parent grid to fit in the continuation')
    occupied = np.any(parent != -1, axis=2)
    fixed = np.zeros(x.shape[:2], bool)
    fixed[lo[0]:hi[0], lo[1]:hi[1]] = occupied
    if not np.array_equal(x[fixed], parent[occupied]):
        raise ValueError('Restore all protected parent vertices before applying R9')
    return fixed


def _vertices(mask):
    used = np.zeros(np.add(mask.shape, 1), bool)
    for i, j in np.ndindex(2, 2):
        used[i:i + mask.shape[0], j:j + mask.shape[1]] |= mask
    return used


def _rebuild(x, fixed, pivot, old, inside, requested):
    """Reject corner-only attachments and cells reconstructed across a cut."""
    rim = binary_dilation(old)
    keep = requested.copy()
    while True:
        ids, _ = label(keep)
        sizes = np.bincount(ids.ravel())
        roots = np.bincount(ids[rim], minlength=len(sizes))
        keep &= (sizes[ids] >= 24) & (roots[ids] >= 2)
        ids, _ = label(fixed | _vertices(keep))
        used = fixed | (ids == ids[tuple(pivot)])
        used = fixed | _vertices(quads(used).all(2))
        actual = quads(used & inside).all(2) & ~old
        if np.array_equal(keep, actual):
            y = x.copy()
            y[~used] = -1
            return y, keep
        # Shared vertices can re-create a rejected quad. Withdraw the
        # contributing new vertices, then check connectivity once more.
        veto = quads(_vertices(actual & ~keep) & ~fixed).any(2)
        reduced = keep & actual & ~veto
        if np.array_equal(keep, reduced):
            raise ValueError('R9 cannot protect an omitted cell')
        keep = reduced


def split(parent, xyz, seed, ct, m7):
    """Return a filtered XYZ copy and branch counts. Never edit the parent.

    Coordinates are XYZ in local voxel units. Input surfaces must already agree
    at every parent vertex, including points outside the CT field of view.
    CT and M7 are registered uint8 ZYX arrays or local .npy/.npz paths.
    """
    ct = _volume(ct, 'ct')
    m7 = _volume(m7, 'm7')
    if ct.shape != m7.shape:
        raise ValueError('R9 requires matching CT and M7 grids')
    maximum = np.array(ct.shape[::-1]) - 1
    seed = np.asarray(seed, dtype=float)
    if seed.shape != (3,) or not ((seed >= 0) & (seed <= maximum)).all():
        raise ValueError('Expected a fixed XYZ seed inside the CT')
    x = np.asarray(xyz)
    pivot = _locate(x, seed)
    fixed = _fixed(np.asarray(parent), x, seed, pivot)
    inside = (x >= 0).all(2) & (x <= maximum).all(2)
    if np.any(~fixed & ~inside & np.any(x != -1, axis=2)):
        raise ValueError('New vertices outside CT extent. Check the continuation first.')
    old = quads(fixed & inside).all(2)
    parts, n = label(quads(inside).all(2) & ~old)
    mask = np.zeros_like(parts, bool)
    if n:
        mask[parts > 0] = votes(x, old, parts, pivot - .5, ct, m7)
    y, kept = _rebuild(x, fixed, pivot, old, inside, mask)
    records = []
    for j in range(1, n + 1):
        cells = parts == j
        records.append(dict(id=j, size=int(cells.sum()), voted=int(mask[cells].sum()),
                            kept=int(kept[cells].sum())))
    return y, dict(accepted=[r['id'] for r in records if r['kept']], candidates=records,
                   local_count=sum(0 < r['kept'] < r['size'] for r in records))
