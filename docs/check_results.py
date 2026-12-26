"""Check the archived default-workflow ledger without invoking either solver."""
import csv
from collections import Counter, defaultdict
from math import isfinite
from pathlib import Path


PRESERVATION = ("moved", "lost", "generation_changes")
EDIT = ("site", "row", "column", "required", "cut", "outside_r5",
        "disk_iou", "edit_loss_mm2", "retained_before_resume")
# Published strict-trial totals in docs/README.md and VALIDATION.md.
STRICT = {
    "GuardMesh": dict(required=635, retained_before_resume=75109, moved=0,
                      over_one_voxel=0, lost=0, new_in_face=3250),
    "VC3D": dict(required=635, retained_before_resume=75331, moved=13690,
                 over_one_voxel=181, lost=4, new_in_face=3353),
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def validate(rows):
    groups = defaultdict(dict)
    for r in rows:
        key = r["trial"], int(r["steps"]), r["method"]
        name = r["start"]
        require(name.startswith(r["site"] + "-") and r["site"].startswith(key[0]), (key, name))
        require(name not in groups[key], (key, name, "duplicate"))
        groups[key][name] = r
        require(0 < int(r["required"]) <= int(r["cut"]) and int(r["new_in_face"]) > 0,
                (key, name, "cut or growth"))
        require(0 < float(r["disk_iou"]) <= 1, (key, name, "disk IoU"))
        require(0 <= float(r["edit_loss_mm2"]) < float("inf"), (key, name, "edit loss"))
        for metric in ("missed", "parent_cut", "refilled", "marker_changes"):
            require(int(r[metric]) == 0, (key, name, metric))
        if key[0] == "D" or key[2] == "GuardMesh":
            require(int(r["outside_r5"]) == 0, (key, name, "radius"))
        if key[2] == "GuardMesh":
            for metric in PRESERVATION:
                require(int(r[metric]) == 0, (key, name, metric))
        moved, lost, changed = (int(r[k]) for k in PRESERVATION)
        retained = int(r["retained_before_resume"])
        require(0 <= lost < retained and 0 <= moved <= retained - lost and
                0 <= changed <= retained, (key, name, "retained counts"))
        require(0 <= int(r["over_one_voxel"]) <= moved and 0 <= int(r["parent_moved"]) <= moved,
                (key, name, "moved subsets"))
        shift = float(r["max_shift_voxels"])
        require(isfinite(shift) and shift >= 0 and (shift > 0) == (moved > 0)
                and (shift > 1) == (int(r["over_one_voxel"]) > 0), (key, name, "shift"))
    require(len(groups) == 6 and len(rows) == 148, "incorrect ledger size")
    for trial, steps, sites in (("C", 1, 12), ("C", 5, 12), ("D", 1, 13)):
        left = groups[trial, steps, "GuardMesh"]
        right = groups[trial, steps, "VC3D"]
        require(left.keys() == right.keys() and len(left) == 2 * sites, trial)
        site_counts = Counter(r["site"] for r in left.values())
        require(len(site_counts) == sites and set(site_counts.values()) == {2}, (trial, "sites"))
        for name in left:
            for column in ("row", "column", "site", "required"):
                require(left[name][column] == right[name][column], (name, column))
            before = {int(r["retained_before_resume"]) + int(r["cut"])
                      for r in (left[name], right[name])}
            require(len(before) == 1, (name, "different initial sizes"))
        for method, values in (("GuardMesh", left), ("VC3D", right)):
            if steps == 5:
                first = groups[trial, 1, method]
                require(values.keys() == first.keys(), (trial, method, "mismatched starts"))
                for name in values:
                    for column in EDIT:
                        require(values[name][column] == first[name][column], (name, method, column))
            exact = sum(all(int(r[k]) == 0 for k in PRESERVATION)
                        for r in values.values())
            counts = {k: sum(int(r[k]) for r in values.values()) for k in
                      ("required", "cut", "retained_before_resume", "moved",
                       "over_one_voxel", "lost", "new_in_face")}
            if trial == "D":
                for k, expected in STRICT[method].items():
                    require(counts[k] == expected, (trial, method, k, counts[k], expected))
                require(exact == (26 if method == "GuardMesh" else 0), (trial, method, "exact"))
            print(f"{trial} +{steps} {method}  exact {exact}/{len(values)}  {counts}")


if __name__ == "__main__":
    with Path(__file__).with_name("trials.csv").open(encoding="utf-8") as f:
        validate(list(csv.DictReader(f)))
