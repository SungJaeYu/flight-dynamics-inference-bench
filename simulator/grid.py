"""Generate 120 seconds of coordinated motion with instantaneous force labels."""

import numpy as np


def flight(k):
    # Level coordinated-turn point mass. Positive track angles measured clockwise from north.
    s, r = divmod(k, 6)
    dt = 0.02
    grid = np.arange(6001) * dt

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
    tau = np.arange(0, 121, 10)
    a, w = motion(tau)
    speed = v[tau * 50]
    lift = m * np.hypot(9.80665, speed * w)
    qS = 0.5 * 1.12 * speed**2 * 30
    drag = 0.023 * qS + 0.055 * lift**2 / qS
    labels = np.column_stack((tau * 0 + m, lift, drag + m * a, drag))
    return np.hstack((pos, vel))[::50], labels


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
