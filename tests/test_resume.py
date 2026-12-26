"""Exercise the protected continuation wrapper with synthetic solver outputs.

Only the external solver is replaced. Its stand-in copies a prepared tifxyz
result into the requested target. No native optimization or scan is required.
"""
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

import guardmesh as gg
from guardmesh.example import example
from guardmesh.mesh import load, manifest, read, save


REPLAY = """#!/bin/sh
set -eu
while [ "$#" -gt 0 ]; do
    case "$1" in
        --target-dir) target=$2 ;;
        --resume) input=$2 ;;
        --resume-opt) opt=$2 ;;
        --params) params=$2 ;;
    esac
    shift 2
done
test "$opt" = skip
test -f "$params"
test -f "$input/meta.json"
cp -R "$(dirname "$0")/output" "$target"
"""


class Resume(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        data = root / "example"
        example(data)
        self.work = root / "work"
        self.normal = root / "grid"
        self.normal.mkdir()
        save(self.normal / "metadata.json", {})
        self.exe = root / "replay"
        self.exe.write_text(REPLAY)
        self.exe.chmod(0o700)
        gg.init(self.work, data / "parent", data / "grown", data / "ct.zarr")
        gg.edit(self.work, 6, 10, 2, block=True)
        self.before = gg.head(self.work)
        self.old = load(gg.current(self.work))
        self.output = root / "output"

        # Expand the original 13 x 13 grid in both directions. A different
        # offset on each axis makes a row/column transposition detectable.
        self.offset = (2, 3)
        self.mesh = self.old.place((17, 19), self.offset)
        # Row one of the old grid was empty. Extend the top edge by one row.
        self.mesh.x[3, 5:11] = self.old.x[2, 2:8] - [0, 4, 0]
        self.mesh.g[3, 5:11] = int(self.old.g.max()) + 1

    def prepare(self, **metadata):
        self.mesh.write(self.output, 9.6, "synthetic", self.offset, {})
        path = self.output / "meta.json"
        meta = read(path)
        meta["stop_reason"] = "generations"
        meta.update(metadata)
        save(path, meta)

    def run_solver(self, **kwargs):
        return gg.resume(self.work, self.exe, self.normal,
                         expected=self.before["id"], **kwargs)

    def assert_unchanged(self):
        self.assertEqual(gg.head(self.work), self.before)
        gg.session(self.work)  # verify the checkpoint and revision manifests
        attempts = list((self.work / "attempts").iterdir())
        self.assertEqual(len(attempts), 1)
        result = read(attempts[0] / "result.json")
        self.assertEqual(result["source_revision"], self.before["id"])
        self.assertTrue(result["unchanged"])
        return result

    def reject(self, message, **metadata):
        self.prepare(**metadata)
        with self.assertRaisesRegex(ValueError, message):
            self.run_solver()
        self.assertRegex(self.assert_unchanged()["error"], message)

    def test_expansion_restores_checkpoint_and_keeps_valid_growth(self):
        original = manifest(gg.current(self.work))
        # Move a parent point, drop an earlier addition, and change the
        # generation of a second addition. Leave the seed alone.
        self.mesh.x[5, 6, 0] += 0.25
        self.mesh.x[6, 11] = -1
        self.mesh.g[6, 11] = 0
        self.mesh.g[5, 12] = 1
        self.prepare()
        result = self.run_solver()
        mesh, parent, cfg = gg.session(self.work)
        gg.verify(mesh, parent, cfg)
        self.assertEqual(cfg["previous"], self.before["id"])
        self.assertEqual(cfg["id"], result["revision"])
        self.assertEqual(result["offset_rc"], [2, 3])
        self.assertEqual(mesh.meta["grid_offset"], [3, 2])
        self.assertEqual((result["moved"], result["missing"], result["gen_changed"]), (1, 1, 2))
        self.assertEqual(result["added"], 6)
        self.assertEqual(mesh.visible.sum(), self.old.visible.sum() + 6)
        np.testing.assert_array_equal(mesh.x[3, 5:11], self.mesh.x[3, 5:11])
        np.testing.assert_array_equal(mesh.g[3, 5:11], self.mesh.g[3, 5:11])
        for key in ("x", "g", "hidden", "marker"):
            actual = getattr(mesh, key)[2:15, 3:16]
            np.testing.assert_array_equal(actual[self.old.visible],
                                          getattr(self.old, key)[self.old.visible])
        np.testing.assert_array_equal(mesh.marker, self.mesh.marker)
        self.assertFalse(mesh.visible[mesh.marker > 0].any())
        attempt = self.work / "attempts" / result["attempt"]
        self.assertEqual(manifest(attempt / "input"), original)
        self.assertEqual(read(attempt / "params.json")["seed_anchor_xyz"], self.old.seed)
        self.assertEqual(read(attempt / "result.json")["added"], 6)

        # The saved edit's coordinates must also follow the expanded grid.
        gg.change(self.work, 1, "release")
        gg.change(self.work, 1, "restore")
        restored = load(gg.current(self.work))
        source = load(self.work.parent / "example" / "grown")
        blocked = self.old.marker > 0
        self.assertTrue(blocked.any())
        for key in ("x", "g"):
            np.testing.assert_array_equal(getattr(restored, key)[2:15, 3:16][blocked],
                                          getattr(source, key)[blocked])

    def test_pruned_only_addition_does_not_advance_head(self):
        self.mesh.x[3, 6:11] = -1
        self.mesh.g[3, 6:11] = 0
        self.prepare()
        result = self.run_solver()
        self.assertEqual(result["clipped"], 1)
        self.assertEqual(result["added"], 0)
        self.assertNotIn("error", self.assert_unchanged())

    def test_marker_drift(self):
        self.mesh.marker.fill(0)
        self.reject("marker drift")

    def test_incorrect_offset(self):
        self.reject("offset disagrees", grid_offset=[2, 3])

    def test_wrong_anchor(self):
        # A different valid vertex can be unique and still be the wrong seed.
        anchor = dict(self.old.meta["seed_anchor"], xyz=self.old.x[6, 5].tolist())
        self.reject("Seed or scale mismatch", seed_anchor=anchor)

    def test_wrong_parent(self):
        self.reject("Wrong native parent", seed_surface_id="other")

    def test_incomplete_stop(self):
        self.reject("Incomplete solve", stop_reason="time_limit")

    def test_incomplete_generation_count(self):
        self.mesh.g[3, 5:11] -= 1
        self.reject("Incomplete solve")

    def test_hidden_addition(self):
        self.mesh.hidden[3, 5] = True
        self.reject("hidden addition")

    def test_old_generation_on_one_new_point(self):
        # The maximum generation elsewhere still looks correct.
        self.mesh.g[3, 5] = self.old.g.max()
        self.reject("generation")

    def test_process_error(self):
        self.exe.write_text("#!/bin/sh\nexit 17\n")
        with self.assertRaisesRegex(ValueError, "exited 17"):
            self.run_solver()
        self.assertEqual(self.assert_unchanged()["code"], 17)

    def test_timeout(self):
        self.exe.write_text("#!/bin/sh\nexec sleep 5\n")
        with self.assertRaises(subprocess.TimeoutExpired):
            self.run_solver(hard=0.1)
        self.assertIn("error", self.assert_unchanged())
