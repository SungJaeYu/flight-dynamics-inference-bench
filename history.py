"""Compare velocity trends on nested 10 s samples ending at t=120, scored at 125 s."""

import csv
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
WINDOWS = (0, 10, 20, 40, 60, 90, 120)
AXES = ("east", "north", "up")


class VelocityTrend:
    """Online equal-weight OLS of the three velocity components on time."""

    def __init__(self):
        self.n = 0
        self.mean_t = self.s_tt = 0.0
        self.mean_v = np.zeros(3)
        self.s_tv = np.zeros(3)

    def update(self, t, velocity):
        self.n += 1
        dt = t - self.mean_t
        self.mean_t += dt / self.n
        self.mean_v += (velocity - self.mean_v) / self.n
        self.s_tt += dt * (t - self.mean_t)
        self.s_tv += dt * (velocity - self.mean_v)

    def forecast(self, t, position):
        acceleration = self.s_tv / self.s_tt if self.n > 1 else np.zeros(3)
        velocity = self.mean_v + (t - self.mean_t) * acceleration
        return position + 5 * velocity + 12.5 * acceleration


def evaluate():
    predictions = np.empty((60, len(WINDOWS), 3))
    targets = np.empty((60, 3))
    with (ROOT / "points.csv").open(newline="") as f:
        rows = csv.DictReader(f)
        for case in range(60):
            fits = [VelocityTrend() for _ in WINDOWS]
            for t in range(0, 121, 10):
                row = next(rows)
                assert (int(row["case"]), int(row["t"])) == (case, t)
                v = np.array([float(row[k]) for k in ("ve", "vn", "vu")])
                for width, fit in zip(WINDOWS, fits):
                    if t >= 120 - width:
                        fit.update(t, v)
            position = np.array([float(row[k]) for k in AXES])
            for idx, (width, fit) in enumerate(zip(WINDOWS, fits)):
                assert fit.n == width // 10 + 1
                predictions[case, idx] = fit.forecast(120, position)
            # Read the common five-second target only after every forecast is fixed.
            targets[case] = [float(row["true_" + k]) for k in AXES]
        assert next(rows, None) is None

    # Existing controls use the same measured state and the same terminal cutoff.
    with (ROOT / "baseline.csv").open(newline="") as f:
        controls = {
            (int(r["case"]), r["method"]): [
                float(r[k]) for k in ("pred_e", "pred_n", "pred_u")
            ]
            for r in csv.DictReader(f)
            if int(r["t"]) == 120 and r["method"] in ("CV", "CA")
        }
    for idx, method in enumerate(("CV", "CA")):
        expected = [controls[case, method] for case in range(60)]
        np.testing.assert_allclose(predictions[:, idx], expected, rtol=0, atol=1e-9)

    errors = np.linalg.norm(predictions - targets[:, None, :], axis=2)
    for suite, subset in (("Grid", errors[:30]), ("JSB", errors[30:]), ("All", errors)):
        for width, e in zip(WINDOWS, subset.T):
            yield dict(
                suite=suite,
                lookback_s=width,
                points=width // 10 + 1,
                n=len(e),
                median_m=np.median(e),
                p90_m=np.percentile(e, 90),
                hit20=int((e <= 20).sum()),
                hit_pct=100 * np.mean(e <= 20),
            )


if __name__ == "__main__":
    results = list(evaluate())
    with (ROOT / "history.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
