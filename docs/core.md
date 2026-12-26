# Core cut on PHercParis4

Use [Core cut](../USAGE.md#core-cut) when a reviewer has identified a small defect and wants a hard boundary on how far cleanup can spread. Keep the default brush for removing a full disk. Both modes protect the accepted parent.

In five additional regions of the same scroll, four methods reached every assigned target. **Core cut with face protection removed 10 extra vertices, versus 68 with a planned VC3D click or straight stroke.** It lost 0.21681 mm² of reference-connected additions, 23.1% less than the planned stroke. The absolute difference was 0.06503 mm². A smaller cut can also leave more suspected errors in place. No participant judged the cuts or timed manual work.

![D13-gap favors Core cut by vertex count. D07-crowded favors the planned stroke.](core-comparison.png)

*Retrospective examples selected to show both outcomes. At D13-gap, Core cut removed 16 vertices, the new native plan 20, and the original GuardMesh brush 36. At D07-crowded, Core cut removed one more vertex than VC3D and affected five fewer complete faces. Counts describe the edit before continuation.*

[Original trial and figures](README.md) · [New per-start ledger](core-starts.csv) · [New region-level areas](core-regions.csv) · [Scan attribution and terms](README.md#source-and-use)

The [PHerc. 139 follow-up](transfer.md) repeats the four methods on another scroll and adds a separate multiple-click control.

## What each workflow received

The same fixed-anchor mesh, five generations of common growth, and a single face center. Remove and exclude all new vertices within 3.5 grid intervals. Preserve the parent, all retained vertices and everything beyond five intervals. Extra removals are points outside 3.5. A loss of an incident face centered outside five is reported separately.

* **Default** aims to remove as much of the full radius-five disk as support allows.
* **Faces** adds protection for complete quads centered outside the disk.
* **VC3D** gets the required mask and the forbidden positions. A planner first maximizes required hits and then minimizes extras. It searches circles and bounded straight strokes, including both directions, integer endpoints whose end disks touch the core and drag radii 1–5. The chosen single gesture runs in VC3D 4aedfb2 through its offscreen Qt bridge. The result is saved, closed, reopened and exported. Preflight checks distinguish import normalization of invisible points from changes to visible geometry.
* **Core** uses `--radius 5 --core-radius 3.5 --keep-faces`. It requires every new point in the inner disk. Extra removals only clean up points that cannot retain the required face support. There were no pins, automatic retries, R9 or wider previews in the comparison.

C and D reuse all original target locations. Their new results are retrospective. The VC3D planner was changed for the new objective, so the original trial's stroke numbers belong in the [original report](../VALIDATION.md). The new procedure uses the same strict outer bound in all three groups.

E uses different sites in the same PHercParis4 scan and w110–112 reference segment. Six queues were locked locally before data acquisition. Eleven boxes were screened. Five queues provided a pair and one was exhausted. All ten selected starts were included. One parent reached the soft time limit but yielded a usable mesh. E shares no sampled M7 blocks or CT byte ranges with C or D. Region selection and upstream seed eligibility use reference geometry. The brush and stroke planner see no reference scores. An eligible new complete quad was sampled uniformly per start using NumPy default_rng with entropy [20261226, site number, gap indicator]. This test is small, with two potentially overlapping starts per region. It does not test another scroll.

## What disappeared at edit time

All four methods removed every required point and left the accepted parent intact. Each cell below gives **extra vertices / lost reference-connected area in mm²**. Area includes the required cut. Numbers use a four-voxel tolerance and union sampled footprints by region and reference arc.

| Group | Starts | Required | Default | Faces | VC3D | Core |
|---|---:|---:|---:|---:|---:|---:|
| C · replay | 24 | 381 | 451 / 0.63480 | 365 / 0.55825 | 95 / 0.43395 | 6 / 0.35997 |
| D · replay | 26 | 635 | 530 / 0.81856 | 374 / 0.71563 | 221 / 0.68025 | 38 / 0.53589 |
| E · additional sites | 10 | 238 | 204 / 0.39229 | 150 / 0.34383 | 68 / 0.28184 | 10 / 0.21681 |

Core lost less reference-connected area than the re-planned native stroke in 9 of 12 C regions, 10 of 13 D regions and all five E regions. Other regions tied at this tolerance. Group totals favored Core at tolerances three and five as well. No complete face centered beyond radius five was lost with Core. Partial triangles and loss of connectivity can still affect coverage beyond the ring.

**What a smaller old brush could do.** In a post hoc geometry check, trying every original integer radius from 1 through 5, with and without face protection, and choosing the fewest extras among complete hits gave the same mask as Core at 23/24 C, 23/26 D and 9/10 E starts. This target-informed search removed 10, 60 and 23 extras respectively. The practical change is that users can request a complete inner cut and a hard outer limit directly. Human time savings remain unknown.

**Limits of the native comparison.** An exploratory radius-one freehand simulation on D found paths with only 41 extras versus Core's 38. Those paths were modeled, not sent to Qt. The measured advantage over one circle or straight stroke does not establish an advantage over expert freehand editing.

## After one more native generation

Both workflows kept the exclusions empty and grew elsewhere in every case. GuardMesh restored the retained coordinates and generation values before accepting a revision. Direct continuation permits adjustment. The columns count moved still-visible vertices, lost visible vertices and new vertices participating in complete in-volume faces. A small movement need not indicate an anatomical error.

| Group | Core moved / lost | Native moved / lost | New in faces, Core / native |
|---|---:|---:|---:|
| C | 0 / 0 | 12,425 / 3 | 3,180 / 3,264 |
| D | 0 / 0 | 13,742 / 4 | 3,339 / 3,369 |
| E | 0 / 0 | 4,624 / 5 | 1,282 / 1,275 |

Core can retain incorrect surface. In D the cut removed 109 suspect faces versus 126 with the planned stroke. After continuation D had 1,784 versus 1,777 suspect additions. In E neither workflow removed any suspect faces. The target was an assigned position independent of anatomy. The results do not demonstrate better wrong-layer detection or an increase in readable text.

## Failure cases and recount

A separate stress test drew 12 other face centers on each historical mesh and tried radius pairs 1.5/3, 3.5/5 and 5.5/7. Core with face protection completed 600/600, 598/600 and 589/600 requests. In the 13 refusals the required cleanup would have crossed the outer limit. The original brushes missed some required vertices on those same requests. No refused case was replaced. These repeated geometry checks use the same inputs and are outside the main ledgers.

Run `python3 docs/check_core.py` to check the 240 start rows and 360 region rows and recount the comparison without installing dependencies. The per-start area column can contain overlapping samples. Sum only the region-level values within one tolerance and group. Blank continuation fields mean no new continuation was attempted for that arm. The script checks the tables. Reproducing the underlying experiments requires the original crops, reference surface, native tools and experiment harness, which are separate from this package.

The comparison figure and measurements follow the [same data terms](README.md#source-and-use) as the original figures. The editor screenshot uses synthetic data.
