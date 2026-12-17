"""Compare the 60 regenerated Main flights to the frozen measurement and reference tables."""

import csv
from pathlib import Path
import numpy as np
from grid import flight, noise, observe

P = Path(__file__).resolve().parent


def verify():
    with np.load(P / "dynamic.npz") as f:
        np.testing.assert_array_equal(f["idx"], np.arange(30))
        js = f["history"]
        # The first displayed reading is one second after JSBSim initialization.
        instants = np.arange(5, 606, 50)
        np.testing.assert_allclose(
            js[:, instants, 0], np.tile(np.arange(1, 122, 10), (30, 1))
        )
        x, y = map(np.stack, zip(*(flight(k) for k in range(30))))
        measured = np.vstack(
            (observe(x, noise(x.shape, 0)), observe(f["X"], noise(f["X"].shape, 2)))
        )[:, ::10]
        labels = np.vstack((y, js[:, instants, 4:8]))
    with (P.parent / "data/points.csv").open() as f:
        readings = list(csv.DictReader(f))
    with (P.parent / "data/reference.csv").open() as f:
        truth = {r["sample"]: r for r in csv.DictReader(f)}
    for r in readings:
        k, t = int(r["case"]), int(r["t"])
        key = f"flight-{k:02d}@{t}"
        actual = [float(r[n]) for n in ("east", "north", "up", "ve", "vn", "vu")]
        expected = [float(truth[key][n]) for n in ("mass", "lift", "thrust", "drag")]
        np.testing.assert_allclose(
            measured[k, t // 10], actual, atol=1e-8, rtol=0, err_msg=key
        )
        np.testing.assert_allclose(labels[k, t // 10], expected, rtol=1e-8, err_msg=key)
    print("Verified", len(readings), "observations and instantaneous references")


if __name__ == "__main__":
    verify()
