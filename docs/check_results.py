"""Recount the two default workflows in trials.csv using the standard library."""
import csv
from collections import defaultdict
from pathlib import Path


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def main():
    with Path(__file__).with_name("trials.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    groups = defaultdict(dict)
    for r in rows:
        key = r["trial"], int(r["steps"]), r["method"]
        name = r["start"]
        require(name not in groups[key], (key, name, "duplicate"))
        groups[key][name] = r
        require(int(r["required"]) > 0 and int(r["new_in_face"]) > 0, name)
        for metric in ("missed", "parent_cut", "refilled", "marker_changes"):
            require(int(r[metric]) == 0, (name, metric))
        if key[0] == "D":
            require(int(r["outside_r5"]) == 0, (name, "strict radius"))
        require(int(r["over_one_voxel"]) <= int(r["moved"]), name)
    require(len(groups) == 6 and len(rows) == 148, "incorrect ledger size")
    for trial, steps, sites in (("C", 1, 12), ("C", 5, 12), ("D", 1, 13)):
        left = groups[trial, steps, "GuardMesh"]
        right = groups[trial, steps, "VC3D"]
        require(left.keys() == right.keys() and len(left) == 2 * sites, trial)
        require(len({r["site"] for r in left.values()}) == sites, trial)
        for name in left:
            for column in ("row", "column", "site", "required"):
                require(left[name][column] == right[name][column], (name, column))
        for method, values in (("GuardMesh", left), ("VC3D", right)):
            exact = sum(all(int(r[k]) == 0 for k in ("moved", "lost", "generation_changes"))
                        for r in values.values())
            counts = {k: sum(int(r[k]) for r in values.values()) for k in
                      ("required", "cut", "moved", "over_one_voxel", "lost", "new_in_face")}
            print(f"{trial} +{steps} {method}  exact {exact}/{len(values)}  {counts}")


if __name__ == "__main__":
    main()
