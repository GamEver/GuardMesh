# GuardMesh 0.3.0rc2

Review and correct a GrowPatch extension while keeping an accepted surface fixed. GuardMesh overlays a tifxyz mesh on CT slices, previews which vertices and faces a cut would remove, and lets you prevent regrowth at those grid positions.

Use it when you need to **preserve reviewed coordinates and generations** through another native growth step. For ordinary continuation, use GrowPatch directly. GuardMesh cannot decide which papyrus layer is correct.

**Second scroll** · [Inspect the PHerc. 139 comparison and run the first real example](docs/transfer.md). Use **CT depth** to inspect texture on either side of the surface before deciding where to cut. After saving an object in VC3D, [compare the re-export](USAGE.md#checking-a-vc3d-round-trip) with your original in a read-only check.

**Core cut** · Choose **Core cut** when the center must go but you want to keep as much of the surrounding growth as the support checks allow. The original disk brush remains the default. [See the matched comparison and its limits](docs/core.md).

![A core cut in the synthetic editor. Pink points are required removals and purple diamonds mark unsupported neighbors.](docs/core-editor.png)

*The synthetic example at row 6, column 10, inner radius 3.5 and outer radius 5. There are 22 required removals and five extra points that would lose support. The preview affects 27 complete faces, all centered inside the outer ring.*

## Quick start

Use a POSIX system with Python 3.11 or later. The commands below use Python 3.12. The editor and example run locally without a native solver, downloaded scans or model weights.

From the repository root, create a virtual environment and install the package.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt .
python -m pip check
```

Choose unused directory names for the example and workspace. Run the example outside the source tree if you plan to keep your edits.

```sh
python -m guardmesh.example example
guardmesh init work example/parent example/grown example/ct.zarr
guardmesh serve work --port 8765
```

Open the [local editor](http://127.0.0.1:8765/). Enter row **6**, column **10** and radius **5**. Choose **Preview cut** to see the original brush. Check **Keep faces centered outside the outer radius**, then enable **Core cut** with inner radius **3.5**. The preview updates without saving. Check the purple diamonds and the three adjacent CT slices before you commit.

| Action | Effect |
| --- | --- |
| Cancel preview | Leave the current revision unchanged. |
| Remove once | Remove selected additions and allow future growth. |
| Remove & exclude | Save the cut and block its grid positions. |
| Release | Lift one operation's exclusion. The positions stay empty. |
| Restore | Recover the saved vertices if their positions are free and unblocked. |

Keep the entire workspace for edit history. An exported mesh carries exclusions but does not contain per-operation undo history. Workspaces, exports and solver logs may contain local paths and scan data.

## What survived one more growth step?

On PHerc. 139 the protected workflow preserved all 22,282 retained visible vertices in 12 scripted starts. A single planned VC3D stroke hit every required position in 11 starts. Across those 11 pairs, Core cut removed 14 extra vertices and the planned stroke removed 80.

An exploratory native plan using **multiple clicks** hit all 12 targets with fewer extra removals than Core (10 versus 18). Core preserved more complete faces (372 lost versus 390) and removed fewer suspected wrong-sheet faces. No human time or sheet accuracy gain has been established. [Compare both protocols and the failure case](docs/transfer.md).

![PHerc. 139 surface texture, CT sections and one generation after the edit](docs/transfer.png)

## Real data and limitations

Continuation requires the separate [Volume Cartographer](https://github.com/ScrollPrize/villa) executable, a co-registered CT crop and a matching normal grid. GuardMesh runs the native solver on a copy and checks the result before saving a revision. The optional R9 filter is off by default.

In a small supplementary test on five new PHercParis4 regions, all four workflows met all ten selection targets. The default removed 204 extra points beyond the required core. Face protection reduced that count to 150. A target-informed VC3D click or straight stroke removed 68 extras, and Core cut with face protection removed 10. The native solver can legitimately adjust retained points. The protected workflow kept their coordinates and generations fixed in all ten continuations. [Read the methods and trade-offs](docs/core.md).

The original comparison below used the default brush. Native optimization moved some retained vertices and the planned stroke removed less reference-connected area than the default brush in the strict trial. The experiments did not measure human editing time.

![Real Paris 4 input and two native continuations with CT sections and a grid detail](docs/D01-crowded.png)

*First start of the strict trial. Both cuts reached all 28 required positions. After one generation, 594 retained coordinates moved in the direct workflow. GuardMesh kept every retained coordinate fixed. Shifts can be subvoxel.*

[Compare three real examples, including a case where the native brush preserved more coverage](docs/README.md) · [Download the paired measurements](docs/trials.csv)

- [User guide](USAGE.md) covers input formats, CLI commands, exclusions and protected growth.
- [Validation](VALIDATION.md) describes the matched comparison, collateral damage and limits.
- [Contributing and tests](CONTRIBUTING.md) explains how to run the synthetic suite.

## License and credits

The software is available under the [MIT License](LICENSE). The real CT figures and associated measurements are subject to [Paris 4 terms](docs/README.md#source-and-use) and [PHerc. 139 terms](docs/transfer.md#data-credit). The example uses generated data. The native comparison used [Vesuvius Challenge — CT Scans of Herculaneum Papyri](https://scrollprize.org/data) and the [PHercParis4 dataset](https://scrollprize.org/data_browser/PHercParis4). Third-party software and scan data have their own terms and are distributed separately.
