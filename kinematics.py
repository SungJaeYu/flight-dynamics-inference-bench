"""Causal numerical controls with matched, repeated noise and no look-ahead."""

from pathlib import Path
import csv, numpy as np

base = Path(__file__).resolve().parent
from generate import observe


def updated(p, prev, dt):
    pos = p[..., :3]
    vel = p[..., 3:]
    cv = pos + 5 * vel
    if prev is None:
        return cv, cv, cv
    az = np.arctan2(p[..., 3], p[..., 4])
    last = np.arctan2(prev[..., 3], prev[..., 4])
    omega = np.arctan2(np.sin(az - last), np.cos(az - last)) / dt
    ca = cv + 12.5 * (vel - prev[..., 3:]) / dt
    turn = 2.5 * omega
    length = np.hypot(vel[..., 0], vel[..., 1]) * 5 * np.sinc(turn / np.pi)
    ct = pos + np.stack(
        [length * np.sin(az + turn), length * np.cos(az + turn), 5 * vel[..., 2]],
        axis=-1,
    )
    return cv, ca, ct


def sweep():
    labels = ["CV", "CA", "CT"]
    rows = []
    d = np.load(base / "traces.npz")
    rng = np.random.default_rng(9981)
    for start, key in [(0, "Grid"), (30, "JSB")]:
        clean, truth = [d[k][start : start + 30] for k in ["clean", "truth"]]
        # Check all latency-free baselines at the terminal point with identical noise for the same timestamp.
        eps = rng.normal(size=(256, 1, 121, 6))
        for sp, sv in [
            (0.0, 0.0),
            (3.0, 0.3),
            (10.0, 0.0),
            (0.0, 1.0),
            (10.0, 1.0),
            (30.0, 3.0),
            (10.0, 3.0),
            (10.0, 6.0),
            (10.0, 10.0),
        ]:
            for dt in [2, 5, 10, 20]:
                # Each clock tick sees only the current row and the retained previous observation.
                prior = None
                errors = []
                for t in range(0, 121, dt):
                    p = observe(clean[:, t, :], eps[:, :, t, :], sp, sv)
                    forecasts = updated(p, prior, dt)
                    errors.append(
                        np.linalg.norm(
                            np.stack(forecasts) - truth[None, None, :, t, :3], axis=-1
                        )
                    )
                    prior = p
                for what, items in [
                    ("last", errors[-1]),
                    ("shared_times", np.stack(errors[:: 20 // dt], axis=-1)),
                ]:
                    for method, e in zip(labels, items):
                        rows.append(
                            dict(
                                suite=key,
                                position_sd=sp,
                                velocity_sd=sv,
                                cadence_s=dt,
                                scope=what,
                                method=method,
                                n=e.size,
                                median_m=np.median(e),
                                p90_m=np.percentile(e, 90),
                                hit_pct=np.mean(e <= 20) * 100,
                            )
                        )
    out("noise_sweep.csv", rows)


def out(file, rows):
    with (base / file).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def rows(file):
    with (base / file).open(newline="") as f:
        return list(csv.DictReader(f))


def table():
    state = {}
    records = []
    for row in rows("points.csv"):
        k, t = int(row["case"]), int(row["t"])
        z = np.array([float(row[u]) for u in ["east", "north", "up", "ve", "vn", "vu"]])
        if k not in state:
            assert t == 0
        else:
            assert t == state[k][0] + 10
        ref = np.array([float(row["true_" + u]) for u in ["east", "north", "up"]])
        estimates = updated(z, state[k][1] if k in state else None, 10)
        for name, q in zip(["CV", "CA", "CT"], estimates):
            records.append(
                dict(
                    suite="Grid" if k < 30 else "JSB",
                    case=k,
                    t=t,
                    method=name,
                    error_m=float(np.linalg.norm(q - ref)),
                    pred_e=q[0],
                    pred_n=q[1],
                    pred_u=q[2],
                )
            )
        state[k] = (t, z)
    assert (
        len(state) == 60
        and len(records) == 2340
        and all(x[0] == 120 for x in state.values())
    )
    out("baseline.csv", records)
    sums = []
    for suite in ["Grid", "JSB", "All"]:
        for method in ["CV", "CA", "CT"]:
            e = np.array(
                [
                    r["error_m"]
                    for r in records
                    if r["method"] == method and (suite == "All" or suite == r["suite"])
                ]
            )
            sums.append(
                dict(
                    suite=suite,
                    method=method,
                    n=len(e),
                    median_m=np.median(e),
                    p90_m=np.percentile(e, 90),
                    mean_m=np.mean(e),
                    hit20=int((e <= 20).sum()),
                    hit_pct=100 * np.mean(e <= 20),
                )
            )
    out("summary.csv", sums)
    for s in sums:
        print(
            s["suite"],
            s["method"],
            s["n"],
            round(s["median_m"], 2),
            round(s["hit_pct"], 2),
        )


if __name__ == "__main__":
    import sys

    table()
    if "--sweep" in sys.argv:
        sweep()
