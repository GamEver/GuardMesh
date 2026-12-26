"""Replay one PHerc0139 correction. Install GuardMesh and numcodecs==0.15.1 first."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.request import Request, urlopen

import numpy as np
from numcodecs import Blosc
import guardmesh as gm
from guardmesh.mesh import load, manifest, require, save, sha, volume

ROOT = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0139/"
M7 = ROOT + "representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr/0/"
CT = ROOT + "volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr/0/"
BLOCKS = {
    "15/19/9": "44edf59c3a963c33a7054bc5233a2f6226ddc8866cfad5591d9d9f054ce40ff6",
    "15/19/10": "5a3c7506b2a1219b239ea92038594111d48db4ee7970303eda56aa4c6b70a234",
    "15/20/9": "6f2ef199ea3d202b460e3d2998937f0ebb816b8a827a446bc0f92040bd026271",
    "15/20/10": "cb74405ef6032cfee977aa5b332c43459e88923736306fb69e32baabdccd381b",
}
HASHES = {"m7": "8bc5006a8e3a30e7aae18367739d189f49c3982926557c8e2542f4aa1f5ae143",
          "ct": "200a09894c16efc04027fe1133cc003b02a4b7ca0f5af77b7a8b453f8dc1ff0d"}
PITCH, SEED = 9.362, [251, 240, 114]


def fetch(url, start=None):
    size = 128**3
    headers = {} if start is None else {"Range": f"bytes={start}-{size-1}"}
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=60) as response:
                if start is None:
                    require(response.status == 200, "Incomplete M7 block")
                    return response.read(8_000_001)
                require(response.status == 206 and response.headers.get("Content-Range") ==
                        f"bytes {start}-{size-1}/{size}", "Unexpected CT range")
                data = response.read(size-start+1)
                if len(data) != size-start:
                    raise IOError("Short CT range")
                return data
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2)


def slab(zyx):
    z, y, x = zyx
    data = fetch(CT + f"{22+z}/{28+y}/{13+x}", (1-z)*64*128**2)
    return zyx, np.frombuffer(data, "u1").reshape(-1, 128, 128)


def download():
    # L0 origin XYZ (1728, 3648, 2880). The first CT chunk contributes planes 64:128.
    raw = np.empty((192, 384, 384), "u1")
    slabs = np.empty((192, 512, 512), "u1")
    for i, (key, digest) in enumerate(BLOCKS.items()):
        data = fetch(M7 + key)
        require(hashlib.sha256(data).hexdigest() == digest, "Changed M7 block " + key)
        y, x = divmod(i, 2)
        raw[:, y*192:y*192+192, x*192:x*192+192] = np.frombuffer(Blosc().decode(data), "u1").reshape((192,)*3)
    with ThreadPoolExecutor(4) as pool:
        for (z, y, x), a in pool.map(slab, np.ndindex(2, 4, 4)):
            slabs[z*64:z*64+len(a), y*128:y*128+128, x*128:x*128+128] = a
    return dict(m7=raw, ct=slabs[:, 64:448, 64:448].copy())


def zarr(path, a):
    level = path / "0"
    level.mkdir(parents=True)
    save(path / ".zgroup", dict(zarr_format=2))
    axes = [dict(name=k, type="space", unit="micrometer") for k in "zyx"]
    ds = dict(path="0", coordinateTransformations=[dict(type="scale", scale=[PITCH]*3)])
    save(path / ".zattrs", dict(multiscales=[dict(version="0.4", axes=axes, datasets=[ds])]))
    save(level / ".zarray", dict(zarr_format=2, shape=list(a.shape), chunks=[64]*3, dtype="|u1",
                                 compressor=None, filters=None, order="C", fill_value=0, dimension_separator="."))
    for idx in np.ndindex(3, 6, 6):
        a[tuple(slice(k*64, k*64+64) for k in idx)].tofile(level / ".".join(map(str, idx)))


def replay(bins, out, result, reuse=None, seed_seconds=35):
    normal, exe = bins / "vc_gen_normalgrids", bins / "vc_grow_seg_from_seed"
    result["binaries"] = {p.name: sha(p) for p in (normal, exe)}
    if reuse is None:
        data = download()
    else:
        data = {}
        for k in HASHES:
            src = reuse / (k + ".zarr")
            require(volume(src) == dict(shape=[192, 384, 384], pitch=PITCH), "Unexpected crop")
            data[k] = volume(src, load=True)
    result["arrays"] = {k: hashlib.sha256(a.tobytes()).hexdigest() for k, a in data.items()}
    require(result["arrays"] == HASHES, "Decoded volume mismatch")
    m7, ct, grid, parent = [out / k for k in ("m7.zarr", "ct.zarr", "grid", "parent")]
    zarr(m7, data["m7"])
    zarr(ct, data["ct"])
    with (out / "normal.log").open("w") as f:
        subprocess.run([normal, "-i", m7, "-o", grid, "--spiral-step", "4", "--io-threads", "2",
                        "--preview-every", "0"], stdout=f, stderr=subprocess.STDOUT, cwd=out, check=True,
                       env=dict(os.environ, OMP_NUM_THREADS="2"), timeout=45)
    params = out / "seed.json"
    save(params, dict(mode="seed", thread_limit=1, voxelsize=PITCH, min_area_cm=0., step_size=4, generations=64,
                      time_limit_s=seed_seconds, cache_size=134217728, seed_anchor_xyz=SEED, normal_grid_path=str(grid)))
    with (out / "seed.log").open("w") as f:
        subprocess.run([exe, "--volume", m7, "--params", params, "--target-dir", parent, "--segment-name",
                        "mesh", "--rng-seed", "20261220", "--seed", *map(str, SEED)], check=True, timeout=seed_seconds+4,
                       stdout=f, stderr=subprocess.STDOUT, cwd=out)
    base, demo, work = [out / k for k in ("base", "demo", "work")]
    gm.init(base, parent, parent, ct)
    growth = gm.resume(base, exe, grid, 5)
    gm.init(demo, parent, gm.current(base), ct)
    saved = manifest(demo)
    gm.init(work, parent, gm.current(base), ct)
    opts = dict(core_radius=3.5, keep_faces=True)
    selection, info = gm.preview(work, 55, 14, 5, **opts)
    result["preview"] = info
    gm.edit(work, 55, 14, 5, expected=gm.head(work)["id"], **opts)
    gm.export(work, out / "edit")
    gm.resume(work, exe, grid, 1)
    gm.export(work, out / "final")
    a, b = load(out / "edit"), load(out / "final")
    prior = a.place(b.g.shape, a.offset(b))
    require(manifest(demo) == saved and np.array_equal(selection, a.marker > 0), "Demo or preview mismatch")
    result["observed"] = dict(seed_stop=load(parent).meta["stop_reason"], five_added=growth["added"],
        core=info["core_vertices"], cleanup=info["cleanup_vertices"], blocked=int((a.marker > 0).sum()),
        visible=int(a.visible.sum()), added=int((b.visible & ~prior.visible).sum()),
        lost=int((prior.visible & ~b.visible).sum()), moved=int((prior.visible & (prior.x != b.x).any(2)).sum()),
        generations_changed=int((prior.visible & (prior.g != b.g)).sum()),
        markers_changed=int((prior.marker != b.marker).sum()), refilled=int((b.visible & (prior.marker > 0)).sum()))
    result["expected"] = dict(seed_stop="fringe_empty", five_added=657, core=22, cleanup=7, blocked=29,
        visible=2920, added=114, lost=0, moved=0, generations_changed=0, markers_changed=0, refilled=0)
    result["differences"] = [k for k, v in result["expected"].items() if result["observed"][k] != v]
    return 2 if result["differences"] else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--download", action="store_true", help="fetch four M7 blocks and 48 MiB CT")
    inputs.add_argument("--reuse", type=Path, help="verify and reuse the two crops from a previous output offline")
    parser.add_argument("--bin-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="new output directory")
    parser.add_argument("--seed-seconds", type=int, default=35,
                        help="seed time limit, 35 to 180. Longer limits are for replay only")
    args = parser.parse_args()
    if not 35 <= args.seed_seconds <= 180:
        parser.error("--seed-seconds must be between 35 and 180")
    output = args.out.resolve()
    output.mkdir(parents=True)
    os.environ.update(HOME=str(output), CFFIXED_USER_HOME=str(output), XDG_CACHE_HOME=str(output), TMPDIR=str(output))
    report = dict(inputs="download" if args.download else "reuse", seed_seconds=args.seed_seconds,
                  seed_limit_adjusted_for_replay=args.seed_seconds != 35)
    try:
        code = replay(args.bin_dir.resolve(), output, report, args.reuse, args.seed_seconds)
    except Exception as exc:
        report["error"] = str(exc)
        code = 1
    report["exit"] = code
    save(output / "result.json", report)
    print(json.dumps(report, indent=2))
    raise SystemExit(code)
