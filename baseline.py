"""Causal physics controls for the 30 analytical Grid flights.

Run python -B math_control.py in the supplied dataset. Only points.csv and
reference.csv under data/ are read. At t = 10, 20, ..., 120 s each estimate
uses horizontal velocities measured at t - 10 and t. No command schedule,
label or future measurement enters the estimate. t = 0 is input only.
Switch flags are computed after estimation for interpretation. The 360 rows
include changes of acceleration and reversals in turn direction.

Assume level, coordinated flight in still air with thrust along the velocity.
From exact continuous kinematics, the normal force per unit mass is
L/m = hypot(g, V d(heading)/dt) and excess thrust per mass is (T-D)/m = dV/dt.
We estimate derivatives by backward differences. This assumes the heading
changes by less than pi in a sample interval. Noise and switches can make
an interval slope differ from the instantaneous derivative at its endpoint.
Scores use the instantaneous reference at t, including the new command at a
switch. Inertial vertical speed is ignored under the level-flight assumption.

The model-aided control uses the Grid simulator's mass m, density rho, wing
area S and drag polar constants CD0, k from simulator/grid.py. These
are external assumptions. With Q = rho*V**2*S/2, D = CD0*Q + k*L**2/Q
and T = D + m*dV/dt. No mass or aircraft identity is inferred.

Scale ambiguity when the polar and thrust are unknown:
Choose any c > 0 and set m' = c*m, CD0' = c*CD0, k' = k/c with Q fixed.
For L' = c*L the polar gives D' = c*CD0*Q + (k/c)*(c*L)**2/Q = c*D.
With T' = c*T both L'/m' and (T'-D')/m' stay fixed. The same bank history
and initial conditions therefore give identical accelerations, velocities
and positions. This is a family of indistinguishable idealized models.
We check c = 1.5 (3300 kg) numerically on every measured pair.

math_grid.csv contains one row per scored sample. Speeds use m/s, rates
rad/s, forces N and specific forces N/kg. The *_alt_N columns describe
the scaled model under the same measured kinematics. math_summary.csv
gives descriptive statistics over the 360 equally weighted samples, with
signed error defined as estimate minus reference. No percentage errors are
reported for excess thrust per mass because its reference can equal zero.
"""

import csv
import math
from pathlib import Path
from statistics import fmean, median

ROOT = Path(__file__).resolve().parent
G, RHO, AREA = 9.80665, 1.12, 30.0
MASS, CD0, K = 2200.0, 0.023, 0.055
SCALE = 1.5
CASES, TIMES = range(30), range(0, 121, 10)
SPECIFIC = ("lift_per_mass", "excess_thrust_per_mass")
FORCES = ("lift", "thrust", "drag")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def forces(speed, normal, excess, mass, cd0, k):
    lift = mass * normal
    q_area = 0.5 * RHO * speed**2 * AREA
    drag = cd0 * q_area + k * lift**2 / q_area
    return dict(lift=lift, thrust=drag + mass * excess, drag=drag)


def estimate(before, current, dt):
    e0, n0 = before
    e, n = current
    speed0, speed = math.hypot(e0, n0), math.hypot(e, n)
    require(dt > 0 and min(speed0, speed) > 0, "Undefined speed or time interval")
    # Signed shortest change in compass heading, positive clockwise from north.
    omega = math.atan2(n0 * e - e0 * n, e0 * e + n0 * n) / dt
    normal = math.hypot(G, speed * omega)
    excess = (speed - speed0) / dt
    primary = forces(speed, normal, excess, MASS, CD0, K)
    scaled = forces(speed, normal, excess, MASS * SCALE, CD0 * SCALE, K / SCALE)
    for k in FORCES:
        require(
            math.isclose(scaled[k], SCALE * primary[k], rel_tol=1e-12, abs_tol=1e-9),
            "Scaling identity failed: " + k,
        )
    estimates = dict(lift_per_mass=normal, excess_thrust_per_mass=excess, **primary)
    return speed0, speed, omega, estimates, scaled


def score(points, references):
    velocities = {}
    for p in points:
        case, t = int(p["case"]), int(p["t"])
        if case in CASES:
            require((case, t) not in velocities, "Repeated Grid velocity")
            v = float(p["ve"]), float(p["vn"])
            require(all(math.isfinite(x) for x in v), "Nonfinite velocity")
            velocities[case, t] = v
    require(
        velocities.keys() == {(c, t) for c in CASES for t in TIMES}, "Grid coverage"
    )
    labels = {r["sample"]: r for r in references}
    require(len(labels) == len(references), "Duplicate reference sample")
    rows = []
    for case in CASES:
        for t0, t in zip(TIMES, TIMES[1:]):
            speed0, speed, omega, est, alt = estimate(
                velocities[case, t0], velocities[case, t], t - t0
            )
            sample = f"flight-{case:02d}@{t}"
            label = labels[sample]
            mass = float(label["mass"])
            truth = {k: float(label[k]) for k in FORCES}
            require(
                mass == MASS
                and all(math.isfinite(v) and v > 0 for v in truth.values()),
                "Invalid Grid reference: " + sample,
            )
            truth.update(
                lift_per_mass=truth["lift"] / mass,
                excess_thrust_per_mass=(truth["thrust"] - truth["drag"]) / mass,
            )
            # Post hoc diagnostics only. In alternating-turn cases the command
            # stays negative at 120 s, so the last sign change occurs at 108 s.
            acc_switch = case // 6 in (3, 4) and t0 < 60 <= t
            turn_switch = case % 6 == 5 and any(t0 < u <= t for u in range(12, 120, 12))
            row = dict(
                sample=sample,
                case=case,
                t=t,
                t_prev=t0,
                acceleration_switch=int(acc_switch),
                turn_switch=int(turn_switch),
                speed_prev_m_s=speed0,
                speed_m_s=speed,
                omega_rad_s=omega,
                mass_assumed_kg=MASS,
                mass_alt_kg=MASS * SCALE,
            )
            for k in (*SPECIFIC, *FORCES):
                row[k + "_est"] = est[k]
                row[k + "_ref"] = truth[k]
                row[k + "_abs_error"] = abs(est[k] - truth[k])
                if k != "excess_thrust_per_mass":
                    row[k + "_ape_pct"] = 100 * row[k + "_abs_error"] / abs(truth[k])
                if k in FORCES:
                    row[k + "_alt_N"] = alt[k]
            rows.append(row)
    require(len(rows) == 360, "Expected 30 flights x 12 samples")
    return rows


def summarize(rows):
    summary = []
    for k in (*SPECIFIC, *FORCES):
        errors = [r[k + "_est"] - r[k + "_ref"] for r in rows]
        absolute = [abs(x) for x in errors]
        ape = [r[k + "_ape_pct"] for r in rows if k + "_ape_pct" in r]
        summary.append(
            dict(
                metric=k,
                method="kinematics" if k in SPECIFIC else "known_mass_polar",
                unit="N/kg" if k in SPECIFIC else "N",
                n=len(rows),
                mean_est=fmean(r[k + "_est"] for r in rows),
                mean_ref=fmean(r[k + "_ref"] for r in rows),
                bias=fmean(errors),
                mae=fmean(absolute),
                median_ae=median(absolute),
                rmse=math.sqrt(fmean(x * x for x in errors)),
                max_ae=max(absolute),
                mape_pct=fmean(ape) if ape else "",
                median_ape_pct=median(ape) if ape else "",
            )
        )
    return summary


if __name__ == "__main__":
    (ROOT / "results").mkdir(exist_ok=True)
    grid = score(
        read_csv(ROOT / "data/points.csv"), read_csv(ROOT / "data/reference.csv")
    )
    summary = summarize(grid)
    save_csv(ROOT / "results/math_grid.csv", grid)
    save_csv(ROOT / "results/math_summary.csv", summary)
    for r in summary:
        print(r["metric"], r["n"], "MAE", r["mae"], r["unit"], "MAPE %", r["mape_pct"])
