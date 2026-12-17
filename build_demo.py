"""Build the offline replay from published measurements and kinematic forecasts."""

import csv
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
METHODS = ("CV", "CA", "CT")


def rows(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def vector(row, keys):
    return [float(row[k]) for k in keys.split()]


def main():
    observations = rows("points.csv")
    predictions = rows("baseline.csv")
    points = {(int(r["case"]), int(r["t"])): r for r in observations}
    forecasts = {(int(r["case"]), int(r["t"]), r["method"]): r for r in predictions}
    assert len(points) == len(observations) == 780
    assert len(forecasts) == len(predictions) == 2340
    logs = []
    errors = {method: [] for method in METHODS}
    for case in range(60):
        steps = []
        for t in range(0, 121, 10):
            row = points[case, t]
            x = vector(row, "east north up ve vn vu")
            y = vector(row, "true_east true_north true_up")
            a = []
            for method in METHODS:
                pred = forecasts[case, t, method]
                xyz = vector(pred, "pred_e pred_n pred_u")
                err = math.dist(xyz, y)
                assert math.isclose(err, float(pred["error_m"]), abs_tol=1e-8)
                errors[method].append(err)
                a.append(xyz)
            steps.append(dict(t=t, x=x, y=y, a=a))
        logs.append(dict(k=case, steps=steps))

    summary = {r["method"]: r for r in rows("summary.csv") if r["suite"] == "All"}
    stats = []
    for method in METHODS:
        row = summary[method]
        values = vector(row, "median_m hit_pct p90_m")
        sample = errors[method]
        expected = (
            statistics.median(sample),
            100 * sum(e <= 20 for e in sample) / len(sample),
            statistics.quantiles(sample, n=10, method="inclusive")[8],
        )
        assert int(row["n"]) == 780
        assert all(
            math.isclose(v, actual, abs_tol=1e-8) for v, actual in zip(values, expected)
        )
        stats.append(values)

    html = (ROOT / "template.html").read_text(encoding="utf-8")
    for marker, value in (("/*LOGS*/", logs), ("/*STATS*/", stats)):
        assert html.count(marker) == 1
        html = html.replace(
            marker, json.dumps(value, allow_nan=False, separators=(",", ":"))
        )
    (ROOT / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
