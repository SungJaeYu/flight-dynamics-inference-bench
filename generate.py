"""Rebuild the positions, forces and measurements used by the clocked trial."""

import numpy as np
from pathlib import Path

base = Path(__file__).resolve().parent
speeds = ["Steady", "Accelerate", "Decelerate", "Accel then decel", "Decel then accel"]
turns = ["Straight", "R 15", "R 30", "R 60", "R 90", "R 45 / L 45"]


def flight(k, alternate=False):
    # Level coordinated-turn point mass. Positive track angles measured clockwise from north.
    s, r = divmod(k, 6)
    dt = 0.02
    grid = np.arange(6251) * dt

    def motion(t):
        a = (
            0.4
            * np.array(
                [
                    t * 0 + 0,
                    t * 0 + 1,
                    t * 0 - 1,
                    np.where(t < 60, 1.0, -1.0),
                    np.where(t < 60, -1.0, 1.0),
                ]
            )[s]
        )
        w = np.deg2rad([0, 15, 30, 60, 90, 90][r] / 24) * np.ones_like(t)
        if r == 5:
            w[(t % 24 >= 12) | (t >= 120)] *= -1
        # Same state up to t=120. Counterfactual future holds speed & track fixed.
        if alternate:
            w[t >= 120] = 0.0
            a[t >= 120] = 0.0
        return a, w

    a, w = motion(grid[:-1] + dt / 2)
    v = 93 + np.r_[0, np.cumsum(a) * dt]
    h = np.deg2rad(25) + np.r_[0, np.cumsum(w) * dt]
    vm = (v[:-1] + v[1:]) / 2
    hm = (h[:-1] + h[1:]) / 2
    vec = lambda v, h: np.stack(
        (v * np.sin(h), v * np.cos(h), np.zeros_like(v)), axis=1
    )
    pos = np.vstack((np.zeros(3), np.cumsum(vec(vm, hm) * dt, axis=0)))
    vel = vec(v, h)
    m = 2200.0
    L = m * np.hypot(9.80665, vm * w)
    qS = 0.5 * 1.12 * vm**2 * 30
    D = 0.023 * qS + 0.055 * L**2 / qS
    T = D + m * a
    assert min(T) > 0 and min(v) > 40
    # Preserve values for all 5-s forecasts and the preceding windows.
    tau = np.arange(121)
    forces = np.column_stack((L, T, D))
    mean = np.stack(
        [
            (
                forces[(i - 5) * 50 : i * 50].mean(axis=0)
                if i >= 5
                else forces[: max(1, i * 50)].mean(axis=0)
            )
            for i in tau
        ]
    )
    labels = np.column_stack((pos[(tau + 5) * 50], np.full(len(tau), m), mean))
    return np.hstack((pos, vel))[0:6001:50], labels, pos[::50]


def noise(sh, b):
    eps = np.random.default_rng(243 if not b else 324).normal(size=sh)
    if b == 2:
        eps = np.random.default_rng(5441).normal(size=sh)
        eps[:, -25:] = noise((30, 25, 6), 1)
    elif b == 1:
        eps[:, ::6] = np.random.default_rng(1217).normal(size=(30, 5, 8))[:, :, :6]
    return eps


def observe(x, eps, sp=10, sv=1):
    return np.concatenate(
        (
            np.round(x[..., :3] + sp * eps[..., :3], 1),
            np.round(x[..., 3:] + sv * eps[..., 3:], 2),
        ),
        axis=-1,
    )


def reference():
    dyn = np.load(base / "simulator/dynamic.npz")
    assert list(dyn["idx"]) == list(range(30))
    x, y, tracks = map(np.stack, zip(*(flight(k) for k in range(30))))
    js = dyn["history"]
    # JSBSim samples start at flight time 1 s, including a backward velocity estimate.
    times = np.arange(5, 606, 5)
    avg = np.stack([js[:, max(0, t - 25) : t, 5:8].mean(1) for t in times], axis=1)
    jf = np.concatenate(
        (js[:, times + 25, 1:4], np.broadcast_to(js[:, 0:1, 4:5], (30, 121, 1)), avg),
        axis=-1,
    )
    complete = np.vstack((tracks, js[:, 5:631:5, 1:4]))
    y = np.vstack((y, jf))
    clean = np.vstack((x, dyn["X"]))
    measured = np.vstack(
        (observe(x, noise(x.shape, 0)), observe(dyn["X"], noise(dyn["X"].shape, 2)))
    )
    assert np.array_equal(complete[:, 5:], y[:, :, :3])
    return dict(clean=clean, observed=measured, truth=y, track=complete)


if __name__ == "__main__":
    data = reference()
    if (base / "traces.npz").exists():
        prior = np.load(base / "traces.npz")
        for k in prior.files:
            np.testing.assert_array_equal(data[k], prior[k])
    np.savez_compressed(base / "traces.npz", **data)
