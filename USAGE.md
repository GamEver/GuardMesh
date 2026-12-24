# GuardMesh user guide

## Synthetic example

Complete the [installation](README.md#quick-start) and activate the virtual environment. Run these commands in a directory where `work` and `example` do not exist.

```sh
python -m guardmesh.example example
guardmesh init work example/parent example/grown example/ct.zarr
guardmesh preview work 6 10 --radius 2
guardmesh serve work --port 8765
```

Open [the local editor](http://127.0.0.1:8765/). Click an orange cell or enter row 6, column 10, radius 2 and choose **Locate**. Check XY, XZ or YZ, use the two adjacent slices and hide the overlay to see the unmarked CT. **Preview cut** marks the actual faces to remove. Check both the radius and count. **Cancel preview** changes nothing. Every confirmation saves a revision. Quit the server with Ctrl+C. Run the same serve command to reopen. **Export copy** writes a fresh directory under work/exports and shows its path.

The green area belongs to the accepted parent. Orange means added since acceptance. Neither color certifies anatomy. White is the selected face, red is the proposed cut and violet crosses show exclusions. UV is the surface grid, with zero-based row first. Texture is trilinear CT sampled on bilinearly interpolated complete faces. Section lines are intersections with the two triangles of each complete face. Cropped or partial faces may be absent from the display.

## Selecting faces and vertices

Clicking a new face previews immediately. Numeric input followed by **Preview cut** works too. The detail lens shows a white ring, red vertex dots for actual deletions, red shading for affected complete faces, and yellow points for new geometry retained inside the disk. Protect individual vertices with a click in the lens. Blue indicates a keep pin, including a pinned point outside this particular disk. Pins last until you clear them, reload, or commit a change. They are not growth exclusions. Placing a pin on an accepted or empty vertex in the browser will stop the preview. If you see a warning, adjust the selection and preview again. The base still protects all accepted points.

The CLI takes a repeatable `--keep ROW COL` option on preview, remove and block. This refers to a vertex, while the positional arguments identify a face. Pass the same pins at commit. For example, from a fresh synthetic workspace use

```sh
guardmesh preview work 6 10 --radius 3 --keep 5 10
guardmesh block work 6 10 --radius 3 --keep 5 10
```

A visible point can represent useful surface even when it is inside the red region. The brush knows which geometry you accepted. It cannot decide which sheet the additions follow. Inspect the adjacent slices and keep the workspace for undo.

### Keep faces centered outside the ring

One deleted vertex can remove several incident faces, even when that vertex lies inside the ring. Check **Keep faces centered outside the ring** to protect complete quads whose center lies outside your chosen radius. This adds a further restriction to the default brush. It can retain extra vertices or refuse a cut. The preview gives both the affected face count and the count outside. This setting applies to this cut and resets after committing. It does not promise that every point on a retained sheet is anatomically correct. It does not protect partial triangles or every subpixel beyond the ring.

Use `--keep-faces` on both the preview and commit commands. It can be combined with explicit vertex pins. The following commands assume a fresh synthetic workspace.

```sh
guardmesh preview work 6 10 --radius 3 --keep-faces
guardmesh block work 6 10 --radius 3 --keep-faces
```

Face protection is optional and defaults to off. See the [supplementary analysis](VALIDATION.md#collateral-damage) for its effect on neighboring faces.

## Record and reverse decisions

The following commands start from an untouched synthetic workspace. Use different work names for independent trials.

```sh
guardmesh remove work 6 10 --radius 2
guardmesh restore work 1
guardmesh block work 6 10 --radius 2
guardmesh check work
guardmesh export work result.tifxyz
guardmesh release work 2
guardmesh restore work 2
```

* **Remove once** clears the selected new XYZ and generations. The solver may refill those positions.
* **Remove & exclude** also writes growth_exclusions and clears visibility at the slots. Durable means the same grid positions remain excluded on supported resumes. Nearby coordinates may still drift onto another layer.
* **Release** clears only the selected operation's ownership. It never recreates a point. **Reblock** creates another independent owner for the same still-empty slots. Use check to see IDs. Imported exclusions and hidden points remain protected.
* **Restore** replays the stored XYZ and generations. Release all overlapping exclusions first. If a later edit has occupied any slot, restoration fails. No later geometry is overwritten.
* The new brush uses a disk of **vertices**, centered at row + 0.5, column + 0.5. The radius is in grid intervals. The default is 5. The solver follows the clicked new branch inside the disk, excludes shared corners, and never deletes a vertex beyond the disk. Losing a vertex can still remove adjacent faces beyond the ring. If unrelated geometry would become detached, it first preserves an outer band and then tests which support vertices can safely be removed, nearest first. This can leave holes in the proposed cut. Check the yellow retained points before confirming. The tool refuses to cut existing faces and will decline some requests. Try a different target after looking at the CT. With a larger accepted region, set the approved export as both parent and grown in a new workspace.

Save the **entire workspace** for history. A standalone export carries ordinary channels and provenance, so exclusions become inherited on a new import. Edit ownership and undo history stay in the original workspace. Immutable revisions live under versions, indexed by HEAD. Do not open those folders for editing in VC3D. Keep the source CT at its original path.

## Resume on real data

Install the official [Volume Cartographer](https://github.com/ScrollPrize/villa/tree/4aedfb25892acd8f2b662b6e6d50cc845df5335c/volume-cartographer) build separately. We tested VC3D **4aedfb2-2026-12-17**, vc_grow_seg_from_seed SHA-256 **3990e82a466d990a77e75fe281e8a1256cd2a664ac8173d5507316dfdb9fc1f5** on macOS arm64. Other versions and platforms require retesting. Use a matching CT volume and normal grid produced in the same local voxel frame. Neither grid dimensions nor an identical seed alone establish registration. Only use trusted inputs.

Set `EXE` to the absolute path of the native executable and `D` to a crop directory containing `parent`, `grown`, `ct.zarr` and `grid`. Pass the same mesh twice to start from an accepted surface without an extension. The following commands start the editor with native continuation enabled.

```sh
guardmesh init sample "$D/parent" "$D/grown" "$D/ct.zarr"
guardmesh serve sample --exe "$EXE" --normal "$D/grid"
```

Inspect the new geometry, preview the cut and confirm only if all highlighted faces should be removed. To continue from the edited checkpoint on the command line, stop the editor and run

```sh
guardmesh resume sample --exe "$EXE" --normal "$D/grid" --steps 1
guardmesh check sample
guardmesh export sample sample-reviewed.tifxyz
```

The optional [R9 filter](guardmesh/r9/README.md) requires a co-registered M7 volume. Passing `--r9-m7 "$D/m7.zarr"` to `serve` enables the checkbox. Passing it to `resume` activates the filter for that run. Calling the native solver directly on an exported mesh bypasses GuardMesh coordinate protection.

## Contract and failure handling

* Use separate tifxyz directories with meta.json, float32 x/y/z and uint16 generations, one grayscale page each. Require a unique version 1 fixed-vertex seed_anchor, UUID, positive isotropic scale, full parent grid containment and a matching column/row grid_offset on distinct inputs. No resampling. Ordinary growth uses an integral grid step. Masks must be 0/255, exclusions uint8, both the same resolution as XYZ. A valid hidden vertex keeps its original XYZ and generation. Conflicting visible masks and markers, unsupported channels, incompatible coordinate transforms, cropped inputs and orphan generations are rejected. LZW TIFF decoding uses Pillow with dtype and size checks.
* CT must be a complete local, uncompressed single-channel uint8, C-order, ZYX OME-Zarr v2 crop with level 0, dot-separated chunks and isotropic micrometre scale. Up to 128 Mi voxels. No extra transforms. The viewer reads the crop into memory. M7 for optional filtering may also be a matching uint8 NPY or NPZ with raw or m7. No full scroll streaming.
* Resume uses one thread, --resume-opt skip, RNG 20261220, 25 s soft and 28 s process limits by default. Each attempt is saved separately with the input copy, parameters, native output if produced, log and result. A nonzero exit, timeout, incomplete generation count, incorrect anchor or marker drift leaves the previous revision current. A valid run with zero additions is reported as unchanged. Inspect attempts before retrying.
* The solver can optimize or drop old points. The wrapper uses the unique seed plus the reported offset and parent identity, checks overlap and restores every stored input point, including earlier additions. Additions outside the scan, detached from the seed component or failing local seam, triangle orientation or edge checks are pruned. Invalid initial additions are rejected. Local geometry checks cannot detect every possible self-intersection or anatomical sheet jump.
* Area counts each valid triangle independently. max_gen uses visible generations. Bounding boxes exclude hidden coordinates but include retained extrapolations. The store can normalize non-displayable points such as Z ≤ 0 to missing. Preserve the source files for exact storage continuity. A GUI export with orphan generations is rejected because missing original positions cannot be reconstructed safely. Resume from the intact workspace instead. Neither edits nor exports modify the supplied meshes.
* The HTTP server only accepts its loopback URL and same-origin changes. No remote service, accounts or externally loaded scripts. Treat workspace files, absolute provenance paths and CT as private. Do not redistribute third-party data without checking applicable permissions.

## Relationship to VC3D and evidence

[VC3D's brush](https://github.com/ScrollPrize/villa/blob/4aedfb25892acd8f2b662b6e6d50cc845df5335c/volume-cartographer/apps/VC3D/segmentation/tools/SurfaceMaskBrushTool.cpp) already masks and undoes edits. [GrowPatch](https://github.com/ScrollPrize/villa/blob/4aedfb25892acd8f2b662b6e6d50cc845df5335c/volume-cartographer/core/src/GrowPatch.cpp#L336-L434) already understands exclusions. GuardMesh combines a declared checkpoint, connected local removal, per-operation release and verification after each native continuation.

See [validation and limitations](VALIDATION.md) for matched experiments on local selection, collateral damage and growth after editing. The synthetic example exercises editing without third-party data.
