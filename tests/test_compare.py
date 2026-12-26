"""A round-trip audit must not relax the editor's input checks."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image
import tifffile

from guardmesh.compare import compare
from guardmesh.mesh import Mesh, load, manifest, read, save


class Compare(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src, self.out = self.root / "original", self.root / "exported"
        r, c = np.indices((4, 5))
        self.x = np.dstack((4*c, 4*r, 10+r)).astype("f4")
        self.x[0, 0, 2] = -2
        self.x[0, 1:3] = -1
        self.g = (self.x[:, :, 2] != -1).astype("u2")
        self.markers = np.zeros_like(r, "u1")
        self.markers[0, 1] = 7
        meta = dict(format="tifxyz", uuid="seed", scale=[.25, .25],
                    seed_anchor=dict(mode="fixed-vertex", version=1, xyz=[4, 4, 11]))
        m = Mesh(self.x, self.g, r < 0, self.markers, meta)
        m.write(self.src, 9.6, "block", (0, 0), dict(revision="one"))
        shutil.copytree(self.src, self.out)

    def cli(self, code):
        before = manifest(self.root)
        p = subprocess.run([sys.executable, "-B", "-m", "guardmesh", "compare", self.src, self.out],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        self.assertEqual(before, manifest(self.root))
        return json.loads(p.stdout)

    def test_equal_lzw_and_incompatible_uuid(self):
        for p in self.out.glob("*.tif"):
            Image.fromarray(tifffile.imread(p)).save(p, compression="tiff_lzw")
        self.assertEqual(self.cli(0)["status"], "equal")
        meta = self.out / "meta.json"
        save(meta, dict(read(meta), uuid="different"))
        self.assertIn("uuid", self.cli(1)["error"])

    def test_empty_generations_still_refused_by_editor(self):
        self.x[0, 0] = -1
        for i, name in enumerate("xyz"):
            tifffile.imwrite(self.out / (name + ".tif"), self.x[:, :, i])
        r = self.cli(2)
        self.assertEqual(r["nonphysical_cleared"], 1)
        self.assertEqual(r["exported"]["orphan_generations"], 1)
        self.assertEqual(r["visible"]["lost"], 0)
        with self.assertRaisesRegex(ValueError, "Orphan"):
            load(self.out)
        self.assertEqual(compare(self.out, self.out)["status"], "equal")

    def test_visible_edits_exclusion_and_stale_max(self):
        self.x[2, 3, 0] += .25
        self.g[3, 3] += 1
        self.markers[0, 1] = 255
        self.markers[0, 2] = 7
        for key, a in (("x", self.x[:, :, 0]), ("generations", self.g), ("growth_exclusions", self.markers)):
            tifffile.imwrite(self.out / (key + ".tif"), a)
        r = compare(self.src, self.out)
        self.assertEqual(r["visible"], dict(added=0, lost=0, moved=1, generations_changed=1))
        self.assertEqual(r["exclusions"], dict(lost=0, added=1, refilled=0))
        self.assertEqual(r["differences"]["exclusions_changed"], 2)
        self.assertFalse(r["exported"]["max_gen_matches"])

    def test_metadata_only_change(self):
        meta = self.out / "meta.json"
        save(meta, dict(read(meta), max_gen=3))
        r = compare(self.src, self.out)
        self.assertEqual(r["status"], "different")
        self.assertTrue(r["differences"]["reported_max_gen_changed"])

    def test_expansion_ignores_stale_offset_but_refuses_cropping(self):
        for p in self.out.glob("*.tif"):
            fill = -1 if p.stem in ("x", "y", "z") else 0
            tifffile.imwrite(p, np.pad(tifffile.imread(p), ((2, 0), (1, 2)), constant_values=fill))
        r = compare(self.src, self.out)
        self.assertEqual(r["shift_rc"], [2, 1])
        self.assertEqual(r["differences"]["mask_changed"], 0)
        self.assertEqual(r["differences"]["exclusions_changed"], 0)
        with self.assertRaisesRegex(ValueError, "Cropped"):
            compare(self.out, self.src)

    def test_refuse_missing_or_duplicate_seed(self):
        for other, center in (([4, 4, 11], [4, 4, 11]), ([8, 8, 12], [4, 4, 12])):
            self.x[2, 2], self.x[1, 1] = other, center
            for i, name in enumerate("xyz"):
                tifffile.imwrite(self.out / (name + ".tif"), self.x[:, :, i])
            with self.assertRaisesRegex(ValueError, "exactly one"):
                compare(self.src, self.out)

    def test_refill_and_loss(self):
        self.x[0, 1] = [4, 0, 10]
        self.markers[0, 1] = 0
        self.g[0, 1] = 1
        mask = tifffile.imread(self.out / "mask.tif")
        mask[0, 1], mask[3, 3] = 255, 0
        for name, data in zip(("x", "y", "z", "generations", "growth_exclusions", "mask"),
                              (*self.x.transpose(2, 0, 1), self.g, self.markers, mask)):
            tifffile.imwrite(self.out / (name + ".tif"), data)
        r = compare(self.src, self.out)
        self.assertEqual(r["exclusions"], dict(lost=1, added=0, refilled=1))
        self.assertEqual(r["visible"], dict(added=1, lost=1, moved=0, generations_changed=0))

    def test_refuse_different_frame_or_revision(self):
        meta = self.out / "meta.json"
        orig = read(meta)
        for change in (dict(guardmesh=dict(revision="other")), dict(scale=[.5, .5]),
                       dict(coordinates={"scale_factor": 2})):
            save(meta, dict(orig, **change))
            with self.assertRaises(ValueError):
                compare(self.src, self.out)
