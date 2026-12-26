# GuardMesh on PHerc. 139

This follow-up to [the Paris 4 experiments](core.md) tests a specific task on a second scroll. A reviewer has selected a patch to remove. Can the tool remove those vertices, retain nearby supported faces and keep the rest of the mesh fixed when growth resumes? **The strongest result is checkpoint preservation.** A more flexible native brush can erase fewer vertices.

[Start measurements and gestures](transfer-starts.csv) · [Region measurements](transfer-regions.csv) · [Run the first example](#reproduce-the-first-example) · [Source and terms](#data-credit)

![Four recorded edits of F01-crowded with papyrus texture, adjacent sections and two growth outcomes](transfer.png)

The figure uses the first scheduled start. Inspect the rightmost cut and the lower-right map together. Seven extra vertices lose support and are removed. All 2,920 visible vertices left after the cut stay fixed through one protected generation. The planned native stroke removes 16 extras. Direct growth moves 443 surviving vertices and one becomes invisible. The colors indicate geometry changes. They cannot establish which sheet is correct.

## What was tested

* Six regions, each with two potentially overlapping starts, in reconstruction 20250728140407 of PHerc0139. Each local crop has 384 × 384 × 192 voxels (XYZ) at 9.362 µm. Six queues were fixed locally before collecting results, ranked by available reference geometry on alternating sides at different heights. The first crop in every queue qualified. The 24 M7 blocks are disjoint from the original 66 crops considered for site selection. Their bytes also match cached data from other earlier work. This is transfer to a second scroll with prior exposure.
* Reference surfaces helped choose a unique seed near an observed M7 interruption. They were unavailable to the brush, stroke planner and solver. Both starts share the same procedure. Run native GrowPatch from the fixed seed, then run five common protected generations. Sample a complete in-volume quad touching new growth using NumPy default_rng with entropy [20261226, site number, gap indicator]. These are geometric targets. Nobody labeled them as genuine mistakes.
* Apply the [four existing procedures](core.md#what-each-workflow-received) unchanged. Require every new vertex within 3.5 UV steps, forbid removal beyond 5 and preserve the parent. Track separately any lost complete faces centered beyond 5. The native planner has the target mask and searches one circle or a bounded straight drag. The chosen gesture runs in actual VC3D 4aedfb2 through the offscreen Qt interface, with save, restart and re-export. A first automation run stopped before any brush stroke because of a missing Python import. We retained that run locally, added the import and restarted the entire comparison without replacing inputs.
* Continue the native and Core outputs for one generation using the same normal grid, CT and RNG seed 20261220. Direct optimization is allowed to move old points. GuardMesh restores them and checks support before committing. The editor depth control and the read-only compare command play no role in choosing a cut.

## Primary comparison

All 12 starts produced exports. Default, face protection and Core reached 301 of 301 required positions. The native stroke reached 300, missing one of 23 on F04-gap. No solver failure or refusal was dropped. Compare collateral edits on the **11 starts where all four methods hit every target**, with 278 required removals per method. The old brushes try to remove more of the outer disk by design.

| Method | Extra vertices | Whole faces lost | Faces lost outside 5 | Reference coverage lost, mm² | Suspect faces removed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original disk | 223 | 555 | 60 | 0.22692 | 128 |
| Disk with face protection | 157 | 483 | 0 | 0.20072 | 114 |
| Planned VC3D stroke | 80 | 429 | 14 | 0.18284 | 100 |
| Core with face protection | 14 | 337 | 0 | 0.14623 | 83 |

At the four-voxel tolerance Core lost about 20% less reference-connected added coverage than the planned stroke. Four regions had lower loss and two tied. The direction held at three and five voxels. Core also left more suspected wrong-sheet faces in place. This is a trade-off for review, especially near ambiguous boundaries.

| After one generation | Moved / still visible | Moved >1 voxel | Became invisible | New in complete faces / new visible | Total connected reference coverage, mm² | Suspect faces |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct after VC3D stroke | 4,515 / 21,045 | 8 | 2 | 1,274 / 1,579 | 13.22652 | 2,611 |
| Protected after Core | 0 / 21,113 | 0 | 0 | 1,281 / 1,281 | 13.27743 | 2,636 |

Both preserved the exclusion markers and generation values on surviving vertices. Neither refilled a blocked slot. Small coordinate adjustments can be useful and are counted even when far below one voxel.

## A stronger native control

After the primary comparison we gave VC3D a separate target-informed planner and allowed multiple radius-one clicks. For each start we enumerated disks that touch the target without touching a forbidden vertex. An integer program covered all reachable required points, minimizing distinct extras first and then the number of clicks. All 108 clicks (8–10 per start) ran in VC3D. The reopened masks matched the plans. This comparison uses **all 12 starts**, including F04-gap. The denominator differs from the primary table.

| Method | Required hit | Extra vertices | Whole faces lost | Retained new points without connected quad support | Reference coverage lost, mm² |
| --- | ---: | ---: | ---: | ---: | ---: |
| VC3D multiple clicks | 301 | 10 | 390 | 18 | 0.20414 |
| Core with face protection | 301 | 18 | 372 | 0 | 0.19359 |

Native multiple clicks removed eight fewer vertices. Five of those edits left new points outside complete in-volume quads connected by shared edges to the seed. This support check is a GuardMesh criterion. It does not establish a native software defect. After one generation direct growth moved 4,938 surviving points and lost two visible points. Protected growth kept all 22,282 visible points fixed. Total connected coverage came to 14.93965 and 14.95306 mm² respectively. Suspect face counts were 2,626 and 2,636. There is no evidence here of improved sheet identification or faster human work.

As another retrospective check, trying the original disk at radii 1–5 with and without face protection and picking the fewest extras among complete hits matched the Core mask on 11 of 12 starts. This search removed 28 extra vertices in total. Core lets the operator specify the required center and hard outer limit directly.

## Measurement details

We associated each seed to an unambiguous nearby reference arc in w023–w059. Coordinates use the original L0 voxel frame. The source lattice has roughly 20-voxel spacing. Complete reference cells were bilinearly subdivided fourfold along each axis for the existing evaluator. Missing interiors stay empty. Interpolation supplies no independent observations. Distances to competing arcs beyond the active threshold plus three voxels can be ignored in the face test. Seed and target distances are evaluated directly.

Connected reference coverage counts sampled positions reached from the seed through qualifying faces. Loss measures coverage gained over the starting parent and subsequently lost at edit time, including the required cut. Union the footprints within each region and reference arc before adding regions. A suspected wrong-sheet face has a center beyond tolerance from its assigned reference, within tolerance of a competitor, and more than two voxels closer to that competitor. Reference coverage is incomplete. Face counts can include overlapping starts. Counts and areas are descriptive and measure different things.

The start table lists zero-based UV coordinates. For native gestures, a pair is row/column and four numbers give start and end. Spaces separate clicks. A blank continuation field means that arm was only used for the edit. The unsupported count concerns retained new vertices after editing. The regions table separates the main and multiple-click groups at three tolerances. Never sum across tolerances or groups. Run `python docs/check_transfer.py` for arithmetic checks.

## VC3D round trip

We imported the F01-crowded cut and its protected continuation as two separate objects. After restarting VC3D both retained all visible points and 29 exclusions, but each re-export lost eight stored extrapolations at nonpositive Z and retained their generation values. A subsequent native GUI growth step on each object preserved the exclusions and changed retained coordinates. Both exported maximum-generation fields were one below the observed maximum. Six-channel values survived a second restart. This is one example and two related objects. The GUI run used its own growth settings.

Keep your original workspace. Use [the read-only comparison](../USAGE.md#checking-a-vc3d-round-trip) on a GuardMesh export and the re-export of that same object. A stored anomaly can persist unchanged between two exports.

## Reproduce the first example

Install GuardMesh as in the [quick start](../README.md#quick-start). Use a trusted local build of [Volume Cartographer](https://github.com/ScrollPrize/villa) with vc_gen_normalgrids and vc_grow_seg_from_seed in the same directory. Set VC_BIN to that directory. The reference run used build 4aedfb2 on macOS. The optional script downloads four M7 blocks and 48 MiB of CT ranges from the public dataset. Use an unused output directory outside the repository.

```sh
python -m pip install numcodecs==0.15.1
python docs/reproduce.py --download --bin-dir "$VC_BIN" --out ../guardmesh-f01
guardmesh serve ../guardmesh-f01/demo --port 8765
```

In the editor, set row 55, column 14 and radius 5. Enable face protection and Core cut with inner radius 3.5. Inspect the surface, its two sides and the three CT sections. The script leaves the unedited demo workspace separate from the corrected work directory and two exports. Compare the recorded metrics in result.json. Native versions, scheduling and time limits can change growth. This script reproduces the first GuardMesh workflow only. It contains no private data, reference geometry, Qt controller or complete evaluation harness.

The script records decoded array hashes, binary hashes and observed counts. Exit 0 means the listed metrics match, 2 flags a measured difference and 1 flags a run error. A fresh network replay reached the 35-second seed time limit under concurrent load. It added 119 vertices instead of 114. An offline replay of the same verified downloads with the original limit reproduced the expected metrics. Do not treat the fixed RNG seed as a guarantee of identical output.

To retry without downloading again, point `--reuse` at the previous output and choose a fresh destination. For a slower machine, `--seed-seconds 90` explicitly adjusts the seed wall time and is recorded in the result. The experiment used 35 seconds.

```sh
python docs/reproduce.py --reuse ../guardmesh-f01 --bin-dir "$VC_BIN" --out ../guardmesh-retry
```

## Data credit

G. Angelotti, S. Parsons, S. Johnson, E. R. Dal Prà, J. Rudolph, P. Tafforeau, A. Mirone, P. Henderson, H. Schilling, F. McDonald, D. Josey, Y. Nader, C. S. Parker and W. B. Seales. [Vesuvius Challenge — CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite). Vesuvius Challenge.

[PHerc. 139](https://scrollprize.org/data_browser/PHerc0139), reconstruction 20250728140407, M7 prediction 20260413222639, scale 0, threshold 0.2. The processed figure and measurements use local crops, interpolation, contrast adjustment, geometric overlays and computed comparisons. They are subject to [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) separately from the MIT software. No textual or scholarly interpretation is offered.
