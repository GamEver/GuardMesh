# Optional round-nine continuation filter

Leave this filter off for the ordinary GrowPatch workflow. Enable it only on a copy when thin layers make the new front hard to review. It can discard useful surface, including **all** of a continuation. The filter never marks a rejected vertex as permanently excluded. An operator must make that separate choice in the editor.

## Interface

The standalone Python filter uses NumPy and SciPy. The archived replay used Python 3.12.12, NumPy 2.2.6 and SciPy 1.15.3. After installation, run the synthetic checks with `python -m guardmesh.r9.selftest -v`.

```python
import numpy as np
from guardmesh.r9 import split

# An example of the array interface for a caller that has already checked
# the continuation and restored every protected vertex and generation.
filtered, counts = split(parent_xyz, continued_xyz, seed_xyz, ct, m7)
generations = continued_generations.copy()
generations[np.all(filtered == -1, axis=2)] = 0
```

- Supply finite floating-point arrays of shape `(rows, columns, 3)`, with each vertex in local voxel XYZ and all three components equal to -1 for an unused slot. The historical meshes used float32. The seed must be an exact, unique protected XYZ vertex in both grids. An offset is allowed if the entire parent grid fits. An already padded parent works too.
- The parent should contain **everything to preserve**, including any prior extensions the operator wants to keep. The caller must first restore and check these vertices and generations. An existing vertex outside the measured volume is preserved. An out-of-volume new vertex causes an error. New isolated vertices with no retained quad are dropped.
- Supply co-registered unsigned 8-bit CT and M7 prediction arrays in ZYX order, sampled in the same voxel frame as the mesh. Array shapes must agree. M7 values cover 0–255. Local `.npy` paths work, as does a `.npz` archive with keys `ct` and `m7` (or `raw` for M7). Pass the same archive path twice to read both. A matching shape cannot establish registration. The caller must check the crop, origin, scale and intensity preprocessing.
- The result has the same shape as the continuation. Coordinates are retained or cleared. Inputs remain unchanged. The second result contains branch IDs, counts of candidate, voted and kept quads for each branch, and the number of partially kept branches. A vote may be overturned during connectivity checks. The function handles XYZ only. Use the surrounding workflow for generation and channel updates, geometric checks and safe export.

## Decision and limits

For each new quad, sample 27 stations from the seed through its branch's nearest shared edge to the quad. Trace ridges in both directions within ±17 voxels of the local normal and compare competing tracks. Smooth votes within edge-connected branches. The short-history threshold is 18 cells. Retain components with at least 24 quads and at least two contacts along the old rim. Recheck the surviving quads after reconstruction, since shared vertices can fill holes.

The thresholds came from Paris4 patches with a four-voxel grid step. There is no adaptation to a new resolution. Use a bounded local crop. Sampling near a volume boundary repeats the nearest voxel. A large surface or very fragmented front can take substantial memory and time. This method uses the existing surface as a starting assumption. It can follow an already incorrect sheet. It does not infer text, establish sheet identity, repair existing mistakes, or estimate human time.

## Archived compatibility check

On 20 archived Paris4 seed meshes from rounds 9 and 10, recomputing this filter on the stored, protected inputs reproduced all XYZ and generation arrays. All 17 cases with a checked continuation matched their historical branch counts. Three cases were unchanged historical fallbacks after the original native runs disagreed. Across all 20 meshes, 56,706 parent vertices were preserved. Only 1,823 of 5,417 candidate new vertices remained. These are raw mesh counts with possible spatial overlap. This replay checks implementation consistency. It provides no independent estimate of accuracy.
