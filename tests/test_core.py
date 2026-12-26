"""Core cuts must be complete, bounded and reversible."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import guardmesh as gm
from guardmesh.example import example
from guardmesh.mesh import load, quad, safe
from guardmesh.web import Viewer


class CoreCut(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        src = root / "example"
        example(src)
        self.work = root / "work"
        gm.init(self.work, src / "parent", src / "grown", src / "ct.zarr")
        self.m, parent, self.cfg = gm.session(self.work)
        self.fixed = parent.visible

    def test_required_cleanup(self):
        cut, info = gm.preview(self.work, 6, 10, 5, core_radius=3.5, keep_faces=True)
        r, c = np.indices(cut.shape)
        distance = np.hypot(r - 6.5, c - 10.5)
        core = self.m.visible & ~self.fixed & (distance <= 3.5)
        self.assertTrue(cut[core].all())
        self.assertFalse((cut & (self.fixed | (distance > 5))).any())
        self.assertEqual(info["cleanup"], np.argwhere(cut & ~core).tolist())
        self.assertEqual((info["core_vertices"], info["cleanup_vertices"]), (22, 5))
        self.assertEqual(info["outer_faces"], 0)
        # A complete disk is a different request.
        self.assertEqual(gm.preview(self.work, 6, 10, 5)[1]["vertices"], 33)

    def test_pins_conflict_with_core_or_required_cleanup(self):
        head = gm.head(self.work)
        for pin in ((6, 10), (10, 9)):
            with self.assertRaisesRegex(ValueError, "keep pin"):
                gm.edit(self.work, 6, 10, core_radius=3.5, pins=[pin])
        self.assertEqual(head, gm.head(self.work))
        cut, _ = gm.preview(self.work, 6, 10, core_radius=3.5, pins=[(3, 9)])
        self.assertFalse(cut[3, 9])

    def test_refusals_do_not_fall_back_to_a_partial_edit(self):
        head = gm.head(self.work)
        with self.assertRaisesRegex(ValueError, "outer radius"):
            gm.edit(self.work, 6, 8, 3, core_radius=2)
        with self.assertRaisesRegex(ValueError, "protected outer face"):
            gm.edit(self.work, 6, 7, 2, core_radius=2, keep_faces=True)
        _, info = gm.preview(self.work, 6, 7, 2, core_radius=2)
        self.assertGreater(info["outer_faces"], 0)
        for radius in (True, False, "2", 0, -1, 0.5, float("nan"), float("inf"), 5.01):
            with self.subTest(radius=radius), self.assertRaises(ValueError):
                gm.edit(self.work, 6, 10, 5, core_radius=radius)
        self.assertEqual(head, gm.head(self.work))

    def test_two_branches(self):
        self.m.x[6, 8:] = -1
        self.m.g[6, 8:] = 0
        safe(self.m, self.fixed, self.cfg["shape"])
        with self.assertRaisesRegex(ValueError, "separate branch"):
            gm.remove(self.m, self.fixed, self.cfg["shape"], 4, 9, 8, core_radius=6)

    def test_wider_limit_is_a_separate_preview(self):
        head = gm.head(self.work)
        v = Viewer(self.work)
        opts = dict(row=6, col=8, core_radius=2, peek=True, keep_faces=True)
        refused = v.frame(**opts, radius=3)
        self.assertIsNone(refused["delta"])
        self.assertEqual(refused["deleted"], [])
        self.assertEqual(refused["radius"], 3)
        alt = refused["suggestion"]
        self.assertGreater(alt["radius"], 3)
        preview = v.frame(**opts, radius=alt["radius"])
        self.assertEqual(preview["delta"]["cleanup_vertices"], alt["cleanup"])
        self.assertEqual(len(preview["deleted"]), alt["vertices"])
        self.assertEqual(len(preview["gone"]), alt["faces"])
        self.assertIsNone(preview["suggestion"])
        self.assertIsNone(v.frame(**opts, radius=3, pins=[[6, 8]])["suggestion"])
        self.assertEqual(head, gm.head(self.work))

    def test_all_new_faces(self):
        shape = self.cfg["shape"]
        valid = self.m.visible
        added = quad(valid).all(2) & ~quad(self.fixed).all(2)
        y, x = np.indices(valid.shape)
        successes = 0
        for r, c in np.argwhere(added).tolist():
            d = np.hypot(y-r-0.5, x-c-0.5)
            for inner, outer in [(1, 2), (1.5, 3), (2.5, 4), (3.5, 5)]:
                try:
                    cut, info = gm.remove(self.m, self.fixed, shape, r, c, outer,
                                          keep_faces=True, core_radius=inner)
                except ValueError:
                    continue
                self.assertFalse((cut & (self.fixed | (d > outer) | ~valid)).any())
                self.assertTrue(cut[valid & ~self.fixed & (d <= inner)].all())
                self.assertEqual(info["outer_faces"], 0)
                m = load(gm.current(self.work))
                m.x[cut] = -1
                m.g[cut] = 0
                self.assertEqual(safe(m, self.fixed, shape), 0)
                successes += 1
        self.assertGreater(successes, 45)

    def test_browser_pin_and_restore(self):
        v = Viewer(self.work)
        opts = dict(row=6, col=10, radius=5, core_radius=3.5, keep_faces=True)
        frame = v.frame(**opts, peek=True)
        self.assertEqual(frame["core_radius"], 3.5)
        warning = v.frame(**opts, peek=True, pins=[[6, 10]])
        self.assertIsNone(warning["delta"])
        self.assertIn("keep pin", warning["warning"])
        msg = dict(cmd="block", view=opts, id=frame["id"])
        after = v.call(msg)["frame"]
        self.assertEqual(after["blocks"], frame["deleted"])
        self.assertIsNone(after["core_radius"])
        self.assertEqual(gm.session(self.work)[2]["actions"][0]["selection"], frame["delta"])
        with self.assertRaisesRegex(ValueError, "Stale"):
            v.call(msg)
        gm.change(self.work, 1, "release")
        gm.change(self.work, 1, "restore")
        restored = load(gm.current(self.work))
        for k in ("x", "g", "marker", "hidden"):
            np.testing.assert_array_equal(getattr(self.m, k), getattr(restored, k))

    def test_cli_honors_radius_and_no_block(self):
        def invoke(cmd):
            out = subprocess.check_output([sys.executable, "-m", "guardmesh", cmd, str(self.work),
                                           "6", "10", "--radius", "3", "--core-radius", "1.5",
                                           "--keep-faces"])
            return json.loads(out)
        preview = invoke("preview")
        self.assertEqual(preview["vertices"], 4)
        result = invoke("remove")
        self.assertEqual({k: result[k] for k in preview}, preview)
        self.assertFalse(load(gm.current(self.work)).marker.any())
