# Local correction and continued growth

[PHerc. 139 follow-up](docs/transfer.md) covers six regions of a second scroll, the stronger multiple-click control and a real VC3D round trip. The [optional replay script](docs/reproduce.py) rebuilds the first GuardMesh example.

The results below apply to the original brush. See [Core cut evaluation](docs/core.md) for a separate post-submission comparison with new objectives, controls and five additional regions.

GuardMesh preserves a reviewed checkpoint across a native GrowPatch run. Its brush cannot determine which papyrus layer is correct. In the stricter trial, a planned VC3D stroke removed less reference-connected area than the default GuardMesh cut.

[Side-by-side surfaces and XY sections](docs/README.md) · [Per-start results](docs/trials.csv) · [Source and terms](docs/README.md#source-and-use)

## Test design

Two automated trials used separate regions of [PHercParis4](https://scrollprize.org/data_browser/PHercParis4), from Vesuvius Challenge — CT Scans of Herculaneum Papyri. Each used two starts per region. Starts can overlap within a region. Both trials used the same scroll, with disjoint CT byte ranges and M7 chunks between trials.

Each tool received the same mesh after five native generations. The target was a specified region of new geometry, independent of whether it followed the desired layer. Both tools had one committed edit. GuardMesh used its default radius of five grid intervals. The VC3D planner knew the target and could search for a circle or a straight stroke, varying radius and position. The selected stroke ran in the native Qt application. Saving, reopening and exporting were checked. One committed edit may require multiple user actions.

The first trial selected the complete new face nearest each M7 stopping point. The second used seeded sampling from all complete new faces. Both required the removal and exclusion of new vertices within 3.5 intervals of the chosen face center, preserving the parent and all retained points. The permitted outer radius was 6.5 in the first trial and 5 in the second. The stricter rule was fixed after the first trial and before evaluating the second. Two of 14 candidate regions in the first series and one of 14 in the second yielded no eligible pair. Refused edits and failed actions on eligible starts counted as failures.

| Outcome | GuardMesh | VC3D planned stroke |
|---|---:|---:|
| First trial, 12 regions | 24/24 | 24/24 |
| Strict trial, 13 regions | 26/26 | 26/26 |
| Strict trial plus one generation, exact retained coordinates and generations, no refill, growth elsewhere | 26/26 | 0/26 |

Both workflows kept excluded positions empty and grew elsewhere. Native optimization can move or drop retained vertices. Movement alone does not establish an anatomical error. Exact preservation is useful when an operator has explicitly accepted those vertices.

## Collateral damage

In the strict trial, both tools removed all 635 required vertices without affecting parent vertices or removing vertices beyond radius five. Mean intersection over union with the full intended disk was 0.966 for GuardMesh and 0.780 for the planned stroke. A smaller cut can be preferable when only the core needs removal.

At a tolerance of four level-2 voxels, default GuardMesh edits lost 0.81856 mm² of newly added reference-connected area in the strict trial. Planned strokes lost 0.71303 mm². A vertex inside the disk may support a face outside it. The optional `--keep-faces` mode was developed after the first trial. In a supplementary replay it lost 0.71563 mm² in the strict trial and eliminated all losses of complete new faces centered outside the disk in both series. Partial triangles and connectivity can still be lost. This supplementary result requires independent replication.

These are scripted geometry checks. They establish neither human time savings nor correct identification of the papyrus layer. The source package includes synthetic tests. Repeating the native comparison requires separate scan crops, reference surfaces, trial inputs and native software.
