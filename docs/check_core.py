"""Check the Core cut tables using the Python standard library. No scan required."""
from collections import defaultdict
import csv
from math import isfinite
from pathlib import Path

DOCS = Path(__file__).parent
METHODS = ("default", "faces", "vc3d", "core")
EXPECTED = {
    "C": (12, 381, (451, 365, 95, 6)),
    "D": (13, 635, (530, 374, 221, 38)),
    "E": (5, 238, (204, 150, 68, 10)),
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def rows(name):
    with (DOCS / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check():
    starts = defaultdict(dict)
    sites = defaultdict(dict)
    for r in rows("core-starts.csv"):
        trial, site, method, key = (r[k] for k in ("trial", "site", "method", "start"))
        require(trial in EXPECTED and method in METHODS and site.startswith(trial)
                and key.startswith(site + "-"), key)
        group = starts[trial, method]
        require(key not in group, ("duplicate", method, key))
        group[key] = r
        required, done, cut, extra = (int(r[k]) for k in ("required", "done", "cut", "extra"))
        require(required > 0 and required == done and cut == done + extra and extra >= 0, key)
        require(int(r["parent_damage"]) == int(r["outside"]) == 0, key)
        require(0 <= int(r["outer_faces"]) <= int(r["faces_lost"]), key)
        if method in ("core", "faces"):
            require(int(r["outer_faces"]) == 0, key)
        if method in ("core", "vc3d"):
            fields = ("moved", "lost", "generation_changes", "marker_changes", "refilled")
            require(all(int(r[k]) >= 0 for k in fields), key)
            exact = all(int(r[k]) == 0 for k in fields) and int(r["new_in_face"]) > 0
            require(int(r["exact"]) == int(exact), key)
            require(method != "core" or exact, key)
        else:
            require(r["exact"] == "" and r["new_in_face"] == "", key)

    for r in rows("core-regions.csv"):
        trial, site, method, tol = r["trial"], r["site"], r["method"], int(r["tolerance"])
        require(trial in EXPECTED and method in METHODS and tol in (3, 4, 5), site)
        loss, outer = float(r["edit_loss_mm2"]), float(r["outer_loss_mm2"])
        require(isfinite(loss) and 0 <= outer <= loss and int(r["starts"]) == 2, site)
        group = sites[trial, method, tol]
        require(site not in group, ("duplicate region", site, method, tol))
        group[site] = loss

    for trial, (count, total, extras) in EXPECTED.items():
        base = starts[trial, "core"]
        expected = {r["site"] for r in base.values()}
        require(len(expected) == count and set(base) ==
                {s + "-" + kind for s in expected for kind in ("crowded", "gap")}, trial)
        for method, extra in zip(METHODS, extras):
            group = starts[trial, method]
            require(group.keys() == base.keys(), (trial, method))
            for key, r in group.items():
                for k in ("required", "site", "row", "column"):
                    require(r[k] == base[key][k], (method, key, k))
            require(sum(int(r["required"]) for r in group.values()) == total, trial)
            require(sum(int(r["extra"]) for r in group.values()) == extra, (trial, method, extra))
            losses = []
            for tol in (3, 4, 5):
                area = sites[trial, method, tol]
                require(area.keys() == expected, (trial, method, tol))
                losses.append(round(sum(area.values()), 6))
            print(trial, method, "required", total, "extra", extra, "loss mm² at 3/4/5", losses)


if __name__ == "__main__":
    check()
