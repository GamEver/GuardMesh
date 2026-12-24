"""Small standalone checks. Run python -m guardmesh.r9.selftest."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from . import split


class FilterTests(unittest.TestCase):
    def setUp(self):
        rows, cols = np.indices((36, 46))
        self.xyz = np.stack((cols * 4 + 5, rows * 4 + 5, rows * 0 + 20), 2).astype('f')
        self.old = self.xyz.copy()
        self.old[22:] = -1
        self.ct = np.zeros((43, 156, 193), dtype='u1')
        self.ct[18:23] = 200
        self.m7 = np.zeros_like(self.ct)
        self.m7[19:22] = 255
        self.seed = self.old[5, 23].copy()

    def test_supported_plane_and_missing_ridge(self):
        # This also crosses a 512-cell processing boundary.
        self.xyz.setflags(write=False)
        self.old.setflags(write=False)
        y, counts = split(self.old, self.xyz, self.seed, self.ct, self.m7)
        self.assertFalse(np.shares_memory(self.xyz, y))
        np.testing.assert_array_equal(y, self.xyz)
        self.assertEqual(counts['candidates'][0]['kept'], 630)
        y, counts = split(self.old, self.xyz, self.seed, self.ct, np.zeros_like(self.m7))
        np.testing.assert_array_equal(y, self.old)
        self.assertEqual(counts['accepted'], [])

    def test_shift_and_preserved_exterior(self):
        self.old[1, 2] = self.xyz[1, 2] = [-3, 8, 16]
        padded = np.pad(self.xyz, [(2, 0), (1, 3), (0, 0)], constant_values=-1)
        y, _ = split(self.old, padded, self.seed, self.ct, np.zeros_like(self.m7))
        np.testing.assert_array_equal(y[2:, 1:-3], self.old)

    def test_files_and_replay_no_change(self):
        with TemporaryDirectory() as temp:
            ct = Path(temp) / 'ct.npy'
            m7 = Path(temp) / 'predictions.npz'
            np.save(ct, self.ct)
            np.savez(m7, m7=self.m7)
            y, _ = split(self.old, self.old, self.seed, ct, m7)
            np.testing.assert_array_equal(y, self.old)

    def test_refuse_invalid(self):
        for replacement, pos in [(self.seed, (0, 0)), ([-1] * 3, (5, 23)),
                                 ([6, 7, 8], (3, 1)), ([9, 9, 43], (33, 0)),
                                 ([np.nan] * 3, (3, 7))]:
            damaged = self.xyz.copy()
            damaged[pos] = replacement
            with self.assertRaises(ValueError):
                split(self.old, damaged, self.seed, self.ct, self.m7)
        for m7 in (self.m7[:-1], self.m7.astype('f'), self.ct[0]):
            with self.assertRaises(ValueError):
                split(self.old, self.xyz, self.seed, self.ct, m7)


if __name__ == "__main__":
    unittest.main()
