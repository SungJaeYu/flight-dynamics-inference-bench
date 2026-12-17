from fleet import *


# Re-simulate approx. 2 minutes for each aircraft. A 96 s trimmed lead-in precedes the maneuver.
def sim_one(r, j):
    s, n, v, l, h, m, u = runs()[j]
    x = flyone(r, s, v, l, h, m, u)
    chk = check(x)
    assert (
        max(abs(x[:, 15])) < 90
        and max(abs(x[:, 16])) < 22
        and min(x[:, 5]) > 0
        and min(x[:, 17]) > 25
    ), chk
    return x


def light(r, j):
    code = ["PN", "QN", "DS"][j]
    name, heavy, kt, wind, alt, delta, pressure = params(code)
    if j == 0:
        wind = -10
    if j == 2:
        alt, delta, pressure = 8000, 15, 985
    f = initialize(r, name, [0.08, 0.04, 0.07][j], kt, wind, alt, delta, pressure)
    n = f.get_propulsion().get_num_engines()
    initial = xyz(f)
    lat = math.radians(f["position/lat-geod-deg"])
    s, c = math.sin(lat), math.cos(lat)
    rot = np.array([[0, 1, 0], [-s, 0, c], [c, 0, s]])
    a = f["fcs/aileron-cmd-norm"]
    e = f["fcs/elevator-cmd-norm"]
    throttle = [f[f"fcs/throttle-cmd-norm[{k}]"] for k in range(n)]
    rows = []
    for i in range(127 * 120 + 1):
        t = i / 120 - 96
        if i % 24 == 0:
            p = rot @ (xyz(f) - initial)
            th = sum(f[f"propulsion/engine[{q}]/thrust-lbs"] for q in range(n))
            rows.append(
                [
                    t + 96,
                    *p,
                    f["inertia/weight-lbs"] * LB_KG,
                    f["forces/fwz-aero-lbs"] * FORCE,
                    th * FORCE,
                    f["forces/fwx-aero-lbs"] * FORCE,
                    f["position/h-sl-ft"],
                    *[0] * 6,
                    f["attitude/phi-deg"],
                    f["aero/alpha-deg"],
                    f["velocities/vtrue-kts"],
                ]
            )
        if t > 0 and j == 0:
            target = min(1, max(0, (t - 2) / 4), max(0, (26 - t) / 5)) * 24
            f["fcs/aileron-cmd-norm"] = a + np.clip(
                0.02 * (target - f["attitude/phi-deg"]), -0.45, 0.45
            )
            f["fcs/elevator-cmd-norm"] = e - 0.012 * target / 24
        if t > 0 and j == 1:
            f["atmosphere/gust-east-fps"] = (
                9 * math.sin(math.pi * (t - 2) / 24) ** 2 / 0.3048 if 2 < t < 26 else 0
            )
        if t > 0 and j == 2:
            f["fcs/elevator-cmd-norm"] = e - 0.012 * (3 < t < 10)
            for k, q in enumerate(throttle):
                f[f"fcs/throttle-cmd-norm[{k}]"] = min(1, q + 0.1 * (2 < t < 17))
        if i < 127 * 120:
            if not f.run():
                raise RuntimeError("Integration failed")
    x = np.array(rows)
    chk = check(x)
    assert (
        max(abs(x[:, 15])) < 90
        and max(abs(x[:, 16])) < 22
        and min(x[:, 5]) > 0
        and min(x[:, 17]) > 25
    ), chk
    return x


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        prep(d)
        for n in ["c172p", "c310", "737"]:
            file = d / "aircraft" / n / (n + ".xml")
            doc = ET.parse(file)
            for el in list(doc.getroot()):
                if el.tag in ("input", "output"):
                    doc.getroot().remove(el)
            doc.write(file, encoding="utf-8")
        accepted = []
        arr = []
        y = []
        fail = []
        states = []
        for k in range(30):
            try:
                x = light(d, k) if k < 3 else sim_one(d, k - 3)
                i = np.arange(5, 606, 5)
                assert (x[i, 0] == np.arange(1, 122)).all()
                arr.append(
                    np.column_stack((x[i, 1:4], (x[i, 1:4] - x[i - 1, 1:4]) * 5))
                )
                y.append(np.r_[x[630, 1:4], x[0, 4], x[580:605, 5:8].mean(0)])
                states.append(x[:631, :8])
                accepted.append(k)
                print("PASS", k, check(x), flush=True)
            except Exception as e:
                fail.append(k)
                print("FAIL", k, repr(e), flush=True)
        assert accepted == list(range(30))
        np.savez_compressed(
            Path(__file__).with_name("dynamic.npz"),
            idx=accepted,
            X=arr,
            Y=y,
            history=states,
        )
        print("PASS TOTAL", len(accepted), fail)
