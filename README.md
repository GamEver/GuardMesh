# GuardMesh

Review and correct a GrowPatch extension while keeping an accepted surface fixed. GuardMesh overlays a tifxyz mesh on CT slices, previews which vertices and faces a cut would remove, and lets you prevent regrowth at those grid positions.

Use it when you need to **preserve reviewed coordinates and generations** through another native growth step. For ordinary continuation, use GrowPatch directly. GuardMesh cannot decide which papyrus layer is correct.

> **[Second-scroll validation on PHerc. 139](https://github.com/GamEver/GuardMesh/blob/39da73a266dfb593c7c4bcee6c0b8b29f348c0c7/docs/transfer.md) · v0.3.0rc2 · 26 December 2026**
>
> Across 12 scripted starts in six regions, Core cut with face protection removed all 301 target vertices and 18 additional vertices. After one native GrowPatch generation, GuardMesh preserved the coordinates and generation numbers of all 22,282 visible vertices retained after editing. We chose the targets by geometry, without labeling them as sheet errors.

![GuardMesh showing a proposed cut on the synthetic surface, protected neighboring faces and three adjacent CT slices](docs/editor.png)

*The synthetic example at row 6, column 10, radius 3. Face protection retains 9 of the 22 new vertices inside the ring. The proposed cut affects 16 faces, all centered inside the ring.*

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

Open the [local editor](http://127.0.0.1:8765/). To reproduce the preview above, enter row **6**, column **10** and radius **3**. Choose **Preview cut**, then check **Keep faces centered outside the ring**. Review the highlighted vertices and adjacent slices before committing.

| Action | Effect |
| --- | --- |
| Cancel preview | Leave the current revision unchanged. |
| Remove once | Remove selected additions and allow future growth. |
| Remove & exclude | Save the cut and block its grid positions. |
| Release | Lift one operation's exclusion. The positions stay empty. |
| Restore | Recover the saved vertices if their positions are free and unblocked. |

Keep the entire workspace for edit history. An exported mesh carries exclusions but does not contain per-operation undo history. Workspaces, exports and solver logs may contain local paths and scan data.

## Real data and limitations

Continuation requires the separate [Volume Cartographer](https://github.com/ScrollPrize/villa) executable, a co-registered CT crop and a matching normal grid. GuardMesh runs the native solver on a copy and checks the result before saving a revision. The optional R9 filter is off by default.

In the stricter same-scroll comparison, both GuardMesh and a planned VC3D stroke met all 26 selection targets. Native optimization moved some retained vertices and removed less reference-connected area overall. GuardMesh preserved retained coordinates and generations through the next growth step. The experiments did not measure human editing time.

![Real Paris 4 input and two native continuations with CT sections and a grid detail](docs/D01-crowded.png)

*First start of the strict trial. Both cuts reached all 28 required positions. After one generation, 594 retained coordinates moved in the direct workflow. GuardMesh kept every retained coordinate fixed. Shifts can be subvoxel.*

[Compare three real examples, including a case where the native brush preserved more coverage](docs/README.md) · [Download the paired measurements](docs/trials.csv)

- [User guide](USAGE.md) covers input formats, CLI commands, exclusions and protected growth.
- [Validation](VALIDATION.md) describes the matched comparison, collateral damage and limits.
- [Contributing and tests](CONTRIBUTING.md) explains how to run the synthetic suite.

## License and credits

The software is available under the [MIT License](LICENSE). The real CT figures and associated measurements are subject to [separate data terms and attribution](docs/README.md#source-and-use). The example uses generated data. The native comparison used [Vesuvius Challenge — CT Scans of Herculaneum Papyri](https://scrollprize.org/data) and the [PHercParis4 dataset](https://scrollprize.org/data_browser/PHercParis4). Third-party software and scan data have their own terms and are distributed separately.
