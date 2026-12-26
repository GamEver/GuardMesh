"""Read-only comparison of a six-channel tifxyz export and its VC3D round trip."""
from pathlib import Path

import numpy as np
from PIL import Image
import tifffile

from .mesh import Mesh, align, embed, physical, read, require, stored


def _channel(path, dtype):
    with tifffile.TiffFile(path) as f:
        p = f.pages[0]
        require(len(f.pages) == 1 and p.photometric == 1 and p.ndim == 2 and p.dtype == dtype
                and p.tags.valueof("Orientation", 1) == 1, f"Unsupported TIFF: {path.name}")
        if p.compression == 5:
            with Image.open(path) as im:
                a = np.array(im)
        else:
            a = p.asarray()
        require(a.shape == p.shape and a.dtype == p.dtype, "Lossy TIFF conversion")
        return a


def _read(folder):
    # Keep the strict workspace loader unchanged. Empty cells with nonzero
    # generations are evidence here, never valid input to a correction.
    folder = Path(folder)
    keys = ("x", "y", "z", "generations", "mask", "growth_exclusions")
    names = {p.name for p in folder.iterdir()} - {".DS_Store", "meta.json"}
    require(names == {k + ".tif" for k in keys}, "Expected exactly six tifxyz channels")
    meta = read(folder / "meta.json")
    anchor = meta["seed_anchor"]
    scale = meta["scale"]
    require(meta["format"] == "tifxyz" and isinstance(meta["uuid"], str) and meta["uuid"].strip()
            and anchor["mode"] == "fixed-vertex" and anchor["version"] == 1
            and np.shape(anchor["xyz"]) == (3,) and np.isfinite(anchor["xyz"]).all(),
            "Expected tifxyz UUID and a fixed-vertex seed")
    require(meta.get("coordinates", {}).get("scale_factor", 1) == 1
            and len(scale) == 2 and scale[0] == scale[1] and scale[0] > 0 and np.isfinite(scale[0]),
            "Unsupported coordinate scale")
    if "max_gen" in meta:
        require(type(meta["max_gen"]) is int and 0 <= meta["max_gen"] <= 65535, "Invalid max_gen")
    channels = [_channel(folder / (k + ".tif"), np.dtype(t))
                for k, t in zip(keys, ("f4", "f4", "f4", "u2", "u1", "u1"))]
    require(len({c.shape for c in channels}) == 1, "Channel shape mismatch")
    xyz = np.dstack(channels[:3])
    g, mask, marker = channels[3:]
    require(np.isfinite(xyz).all() and not (stored(xyz) & (xyz == -1).any(-1)).any(),
            "Nonfinite or ambiguous XYZ")
    require(np.isin(mask, [0, 255]).all() and not ((mask > 0) & (marker > 0)).any(),
            "Invalid mask or conflicting exclusion")
    mesh = Mesh(xyz, g, mask == 0, marker, meta)
    return mesh, align(mesh.xyz, mesh.seed)


def _stats(m):
    empty = (m.g != 0) & ~stored(m.x)
    actual = int(m.g[m.visible].max())
    reported = m.meta.get("max_gen")
    warnings = []
    if empty.any():
        warnings.append("Empty XYZ cells retain generations")
    if actual != reported:
        warnings.append("Missing or stale max_gen")
    return dict(shape_rc=list(m.g.shape), visible=int(m.visible.sum()), stored=int(stored(m.x).sum()),
                excluded=int((m.marker > 0).sum()), empty_with_generation=int(empty.sum()),
                orphan_generations=int((empty & (m.marker == 0)).sum()),
                visible_max_gen=actual, reported_max_gen=reported, max_gen_matches=actual == reported,
                warnings=warnings)


def compare(original, exported):
    """Compare values only. No repair, CT, area estimate or workspace import."""
    a, src = _read(original)
    b, dst = _read(exported)
    for key in ("uuid", "scale", "seed_anchor", "guardmesh", "parent_uuid"):
        require(a.meta.get(key) == b.meta.get(key), f"Different {key}")
    for field, key in (("coordinates", "volume_uuid"), ("vc_gsfs_params", "voxelsize")):
        first, second = (m.meta.get(field, {}).get(key) for m in (a, b))
        if first is not None and second is not None:
            require(first == second, f"Different {key}")
    # grid_offset may be stale after native growth. Require exact, unique
    # seed matches and full containment, without searching for a best fit.
    delta = dst - src
    old = a.place(b.g.shape, delta)
    both = old.visible & b.visible
    moved = (old.x != b.x).any(-1)
    if a.g.shape != b.g.shape:
        require((both & ~moved).sum() >= 2, "No independent support for seed translation")
    diff = dict(xyz_changed=int(moved.sum()), generations_changed=int((old.g != b.g).sum()),
                mask_changed=int((embed(~a.hidden, b.g.shape, delta) != ~b.hidden).sum()),
                exclusions_changed=int((old.marker != b.marker).sum()),
                shape_changed=a.g.shape != b.g.shape,
                reported_max_gen_changed=a.meta.get("max_gen") != b.meta.get("max_gen"))
    return dict(status="different" if any(diff.values()) else "equal", uuid=a.meta["uuid"],
                shift_rc=delta.tolist(), original=_stats(a), exported=_stats(b), differences=diff,
                visible=dict(added=int((b.visible & ~old.visible).sum()),
                             lost=int((old.visible & ~b.visible).sum()), moved=int((both & moved).sum()),
                             generations_changed=int((both & (old.g != b.g)).sum())),
                nonphysical_cleared=int((stored(old.x) & ~physical(old.x) & ~stored(b.x)).sum()),
                exclusions=dict(added=int(((old.marker == 0) & (b.marker > 0)).sum()),
                                lost=int(((old.marker > 0) & (b.marker == 0)).sum()),
                                refilled=int(((old.marker > 0) & b.visible).sum())))
