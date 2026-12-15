"""Check the released files and pair statistics without licensed inputs or third-party packages."""
import csv
import hashlib
import math
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULT = ROOT / "results/python"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def check():
    manifest = (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    require(len(manifest) >= 50 and len(manifest) == len(set(manifest)), "Incomplete manifest")
    for line in manifest:
        digest, path = line.split("  ", 1)
        require(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path)
    print(f"SHA-256 OK for {len(manifest)} files")
    design = list(read(ROOT / "prepared/design.csv"))
    summary = list(read(RESULT / "summary.csv"))
    ids = [str(i) for i in range(1, 860)]
    for records in (design, summary):
        require([r["run_id"] for r in records] == ids, "Unexpected run IDs")
    annual, groups = defaultdict(dict), defaultdict(dict)
    names = {}
    for row in read(RESULT / "annual.csv"):
        years = annual[row["run_id"]]
        year = int(row["year"])
        require(year not in years, "Duplicate year")
        years[year] = float(row["rho"])
    for row in read(RESULT / "membership.csv"):
        members = groups[row["run_id"]]
        i = int(row["city_id"])
        require(i not in members and names.setdefault(i, row["city_name"]) == row["city_name"], "City keys")
        members[i] = int(row["final_ew"]), int(row["final_en"])
    require(set(annual) == set(ids) == set(groups), "Incomplete results")
    pairs = set(combinations(range(1, 42), 2))
    path, counts = {}, Counter()
    for plan, stats in zip(design, summary):
        rid = plan["run_id"]
        years = annual[rid]
        require(set(years) == set(range(int(plan["start"]), int(plan["stop_year"]) + 1)), rid)
        require(math.isclose(sum(years.values()) / len(years), float(stats["spearman"]),
                             rel_tol=0, abs_tol=1e-12), rid)
        m = groups[rid]
        require(set(m) == set(range(1, 42)), rid)
        a, b = [{(i, j) for i, j in pairs if m[i][k] == m[j][k] and m[i][k] > 0} for k in (0, 1)]
        require([len(a), len(b), len(a & b), len(a | b), len(a ^ b)] ==
                [int(stats[key]) for key in ("same_ew", "same_en", "overlap", "union_n", "changed")], rid)
        if a | b:
            require(math.isclose(len(a & b) / len(a | b), float(stats["jaccard"]),
                                 rel_tol=0, abs_tol=1e-12), rid)
        if plan["family"] == "base":
            require(a == b and len(a) == 610, "Baseline")
            require(sorted(Counter(x[0] for x in m.values()).values()) == [6, 35], "Club sizes")
            baseline = a
        elif plan["family"] == "path":
            require(a == baseline, rid)
            path[int(plan["step"])] = len(a ^ b)
            counts.update(b)
    require(set(path) == set(range(101)), "Path grid")
    require(sum(x > 0 for x in path.values()) == 23 and max(path.values()) == 78, "Changes")
    require((sum(n == 101 for n in counts.values()), len(pairs - counts.keys()),
             sum(0 < n < 101 for n in counts.values())) == (567, 136, 117), "Path pair counts")
    print("859 comparisons OK. Baseline 6/35. Path 23/101 deviations, maximum 78/820 changed pairs.")
    print("Always together 567, always apart 136, varying 117. No models were re-estimated.")


if __name__ == "__main__":
    check()
