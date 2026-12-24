# What changes after the next growth step?

Take a reviewer who has approved a patch, removed a piece of its new rim and marked those slots as off limits. Can the reviewer run GrowPatch again and keep the rest exactly where it was?

The native workflow already honors the blocked positions. GuardMesh adds a second guarantee for accepted revisions. It aligns the result to the saved seed, restores retained XYZ coordinates and generation values, checks the exclusions and prunes unsupported additions. This trades some freedom to optimize the surface for an exact checkpoint.

[Trial design and limits](../VALIDATION.md) · [All paired measurements](trials.csv) · [Data credit and terms](#source-and-use)

## Read the figures

Each row uses the same field of view across columns. The left column is the common starting mesh. The other two show the actual saved outputs after one committed correction and one native generation. The VC3D planner knew the target, searched circles and straight strokes and applied the chosen gesture in the native Qt editor. GuardMesh used its radius-5 default with no pins or extra face protection.

- **Top** — CT sampled over complete quads on the UV grid. The pink ring has a radius of five grid intervals. The contrast range is shared across the three surfaces in each example.
- **Middle** — one XY plane through the original face center, rounded to the nearest slice. The cyan trace is the intersection with complete mesh faces split into triangles. The small pink ring locates the target. A single slice cannot establish sheet identity.
- **Bottom** — grid slots near the target. The white circle marks the same UV radius. A colored dot reports the state at a grid address, without magnifying or drawing a displacement vector. The counts cover the entire mesh. “New in faces” counts new vertices participating in complete faces.

## First trial, C01-crowded

This is the first eligible start in the primary series. Both workflows removed the 16 required vertices and both added 155 new vertices in faces. The native continuation changed 709 retained coordinates. GuardMesh changed none. Different valid cuts were allowed in the outer band.

![C01, input and two continued meshes, with corresponding XY intersections and vertex states](C01-crowded.png)

## Stricter trial, D01-crowded

This is the first eligible start in the second series. The native stroke removed 38 vertices and GuardMesh removed 48. Both covered all 28 mandatory positions and stayed inside radius five. Native growth moved 594 retained vertices. The protected output preserved them and still grew elsewhere.

![D01, comparison on identical CT showing the radius-five cut and retained point changes](D01-crowded.png)

## Where a smaller cut helped, D13-gap

This example was chosen **after scoring**. Of all 26 strict starts it had the largest excess loss of reference-connected new area for GuardMesh relative to VC3D. Both removed the required 16 points. GuardMesh cut 36 and lost 0.07092 mm² of reference-connected area at edit time. VC3D cut 26 and lost 0.05604 mm². Exact preservation after the cut cannot undo a poor selection. Inspect the faces, place keep pins, reduce the radius or cancel before committing.

![D13, a narrower native stroke preserves more reference-connected coverage than the default disk](D13-gap.png)

## How large were the movements?

Across the 26 strict starts, 13,690 of 75,327 still-visible native points changed coordinates. Among those that moved, the median displacement was 0.045 level-2 voxels and the 95th percentile was 0.406. A total of 181 moved more than one voxel across 10 starts. Four additional points disappeared. All 75,109 points retained by GuardMesh after editing survived the next generation at exactly the saved coordinates. The two workflows have different denominators because the cuts differed.

These displacement summaries are a post hoc check on the saved meshes. A solver may legitimately adjust points by fractions of a voxel. Use the protected workflow when the reviewed positions themselves matter. In this trial it produced 3,250 new vertices in complete faces, compared with 3,353 for native continuation.

## Reading the table

Run `python3 docs/check_results.py` from the repository root to recompute paired counts with the Python standard library. This checks tabulated measurements, without running VC3D.

[trials.csv](trials.csv) contains 148 rows for the two main workflows. C has 24 starts × two methods × independent one- and five-generation runs. D has 26 starts × two methods × one generation. Filter by `steps` before counting edits. Starts in the same region can overlap. The original comparison used the default 0.2 brush. The 0.2.1 default reproduced those masks. The optional face-protection replay is separate.

- `row` and `column` are zero-based face indices. `required` counts new vertices within the mandatory radius of 3.5. `cut` includes optional removals. `missed` and `parent_cut` measure missed mandatory vertices and damage to the accepted parent. `outside_r5` counts vertices cut beyond radius five, allowed up to 6.5 only in C. `disk_iou` compares the cut with the full radius-five disk of new vertices.
- `retained_before_resume` counts visible points immediately after the edit. `moved` counts any XYZ change among surviving points after alignment by the fixed seed. `lost` counts formerly visible points that disappeared. `parent_moved` is a subset of `moved`. `generation_changes` is measured separately. `over_one_voxel` and `max_shift_voxels` use Euclidean distance in the 9.6 µm voxel frame.
- `refilled` and `marker_changes` count reopened slots and changed exclusion markers. `new_in_face` excludes isolated new points. `edit_loss_mm2` is a per-start change in reference-connected coverage at the edit, evaluated with a tolerance of four level-2 voxels. **Do not sum this column** to reproduce the area totals. The [aggregate analysis](../VALIDATION.md#collateral-damage) takes the union within each reference arc and region.
- The first series recorded a missing stop reason on processed GuardMesh exports. The archived native attempt records and final generations were checked instead. The original solver attempts were retained. The second series used the corrected check. The table allows arithmetic checks on reported outcomes. It does not contain the original volumes or the full trial harness.

## Source and use

G. Angelotti, S. Parsons, S. Johnson, E. R. Dal Prà, J. Rudolph, P. Tafforeau, A. Mirone, P. Henderson, H. Schilling, F. McDonald, D. Josey, Y. Nader, C. S. Parker and W. B. Seales. [Vesuvius Challenge — CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite). Vesuvius Challenge.

[PHerc. Paris. 4, Scroll 1](https://scrollprize.org/data_browser/PHercParis4), Institut de France, Paris. ESRF scan reconstruction `20260411134726`, level 2, M7 surface prediction `20260413222639` and reference segment `20260701183143-w110-112`. The examples show local sampling, contrast scaling, mesh overlays and geometry measurements for technical verification. They make no textual or scholarly claim.

The three scan-derived figures and associated measurements are **separate from the MIT software license**. Observe [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) and the [additional conditions for this scroll](https://scrollprize.org/data_browser/PHercParis4), including its scholarly publication reservation through 25 June 2027. The synthetic example does not use these scans.
