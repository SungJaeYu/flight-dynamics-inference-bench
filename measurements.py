from pathlib import Path
import numpy as np
from kinematics import out

base = Path(__file__).resolve().parent
fields = ["east", "north", "up", "ve", "vn", "vu"]
labels = ["east", "north", "up", "mass", "lift", "thrust", "drag"]


def export(path):
    with np.load(path) as data:
        obs, truth = data["observed"], data["truth"]
    rows = []
    for k in range(60):
        for t in range(0, 121, 10):
            rows.append(
                dict(
                    case=k,
                    t=t,
                    **dict(zip(fields, obs[k, t])),
                    **{"true_" + a: z for a, z in zip(labels, truth[k, t])}
                )
            )
    out("points.csv", rows)


if __name__ == "__main__":
    export(base / "traces.npz")
