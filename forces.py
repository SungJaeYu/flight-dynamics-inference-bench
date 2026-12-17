"""Grid only. Estimate five-second mean forces under explicit model assumptions."""

import csv, math
from pathlib import Path
import numpy as np
from kinematics import out

ROOT = Path(__file__).resolve().parent


def estimate(prev, now, mass, polar):
    """Assume calm air, level coordinated flight and constant recent rates."""
    speeds = [math.hypot(*v) for v in (prev, now)]
    h0, h1 = [math.atan2(*v) for v in (prev, now)]
    omega = math.atan2(math.sin(h1 - h0), math.cos(h1 - h0)) / 10
    accel = (speeds[1] - speeds[0]) / 10
    v = speeds[1] - accel * (np.arange(250) + 0.5) * 0.02
    lift = mass * np.hypot(9.80665, v * omega)
    qS = 0.5 * 1.12 * v**2 * 30
    cd0, k = polar
    drag = cd0 * qS + k * lift**2 / qS
    thrust = drag + mass * accel
    return np.array([lift.mean(), thrust.mean(), drag.mean()])


def compute():
    # Motion alone permits another physically distinct mass and force scale.
    records = []
    with (ROOT / "points.csv").open() as f:
        for row in csv.DictReader(f):
            case, t = int(row["case"]), int(row["t"])
            if case >= 30:
                break
            now = [float(row["ve"]), float(row["vn"])]
            if t > 0:
                prediction = estimate(prev, now, 2200, (0.023, 0.055))
                alternative = estimate(prev, now, 3300, (0.023 * 1.5, 0.055 / 1.5))
                np.testing.assert_allclose(alternative, 1.5 * prediction, rtol=1e-12)
                actual = np.array(
                    [float(row["true_" + f]) for f in ("lift", "thrust", "drag")]
                )
                records.append(100 * np.abs(prediction / actual - 1))
            prev = now
    assert len(records) == 360
    return [
        dict(
            force=f,
            n=len(v),
            median_ape_pct=np.median(v),
            p90_ape_pct=np.percentile(v, 90),
        )
        for f, v in zip(("lift", "thrust", "drag"), np.array(records).T)
    ]


if __name__ == "__main__":
    out("forces.csv", compute())
