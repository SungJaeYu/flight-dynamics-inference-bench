"""Assemble a self-contained, offline figure from public measurements and summaries."""

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def read(name):
    with (ROOT / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


paths = [[] for _ in range(30)]
baseline = {r["sample"]: r for r in read("results/math_grid.csv")}
for row in read("data/points.csv"):
    case, t = int(row["case"]), int(row["t"])
    if case >= 30:
        continue
    series = [t, float(row["east"]), float(row["north"])]
    if t:
        v = baseline[f"flight-{case:02d}@{t}"]
        series.extend(
            round(float(v[f"{q}_{suffix}"]) / 1000, 5)
            for suffix in ("est", "alt_N")
            for q in ("lift", "thrust", "drag")
        )
    paths[case].append(series)
hits = {}
for r in read("results/convergence.csv"):
    if r["suite"] == "JSB" and r["tolerance_pct"] in ("20", ""):
        hits.setdefault(r["method"], {})[r["quantity"]] = [
            int(r[k]) for k in ("n", "first_n", "confirmed_n")
        ]
assert len(hits) == 5 and all(len(z) == 7 for z in hits.values())
assert all([v[0] for v in s] == list(range(0, 121, 10)) for s in paths)
d = json.dumps(dict(paths=paths, hits=hits), separators=(",", ":"))
page = (HERE / "template.html").read_text(encoding="utf8").replace("/*DATA*/", d)
(ROOT / "index.html").write_text(page, encoding="utf8")
