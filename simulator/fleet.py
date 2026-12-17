from physics import *

P = Path(__file__).resolve().parent
airframes = {
    "787-8": 290,
    "A320": 255,
    "A4": 320,
    "B17": 165,
    "B747": 280,
    "Boeing314": 130,
    "C130": 205,
    "Camel": 80,
    "Concorde": 350,
    "DHC6": 125,
    "F4N": 370,
    "F80C": 330,
    "J3Cub": 65,
    "L17": 120,
    "L410": 155,
    "MD11": 270,
    "OV10": 150,
    "Short_S23": 125,
    "T37": 215,
    "T38": 305,
    "XB-70": 365,
    "c182": 118,
    "dr1": 74,
    "f104": 360,
    "f15": 370,
    "f16": 375,
    "f22": 360,
    "fokker100": 225,
    "fokker50": 175,
    "global5000": 270,
    "p51d": 225,
    "pa28": 110,
    "pc7": 160,
    "t6texan2": 210,
}
jets = {"A4", "F4N", "F80C", "T38", "f104", "f15", "f16", "f22"}


def prep(root):
    shutil.copytree(Path(jsbsim.__file__).parent / "aircraft", root / "aircraft")
    for name in airframes:
        fname = root / "aircraft" / name / (name + ".xml")
        if name == "dr1":
            import re

            fname.write_text(
                re.sub(
                    r"<!--\s*(<input>fcs/(pitch|roll|yaw)-trim-cmd-norm</input>)\s*-->",
                    r"\1",
                    fname.read_text(),
                )
            )
        doc = ET.parse(fname)
        for el in list(doc.getroot()):
            if (
                el.tag in ("input", "output")
                or (el.tag == "system" and el.get("file") == "pushback")
                or (name == "f104" and el.tag == "system" and el.get("file") == "radar")
            ):
                doc.getroot().remove(el)
        doc.write(fname, encoding="utf-8")


def init(root, name, kt, load, alt, delta=0, sl=1013.25):
    f = jsbsim.FGFDMExec(str(Path(jsbsim.__file__).parent))
    f.set_debug_level(0)
    f.set_aircraft_path(str(root / "aircraft"))
    if not f.load_model(name):
        raise RuntimeError(name)
    for key in [
        "/gear/gear/wow",
        "/sim/model/pushback/position-norm",
        "/sim/model/pushback/position",
        "/controls/engines/engine/throttle",
        "/controls/engines/engine[1]/throttle",
        "fcs/flaps-pos-deg",
        "/controls/gear/brake-parking",
        "/controls/flight/aileron",
        "/controls/flight/rudder",
        "/controls/flight/elevator",
    ]:
        if name in ("L17", "dr1", "fokker100", "fokker50"):
            f[key] = 0
    f.disable_output()
    f.set_dt(1 / 120)
    tanks = (
        ET.parse(root / "aircraft" / name / (name + ".xml"))
        .getroot()
        .findall("propulsion/tank")
    )
    for i, t in enumerate(tanks):
        if t.get("type", "FUEL").upper() != "FUEL":
            continue
        cap = float(t.findtext("capacity")) * (
            {"KG": 2.2046226, "KGS": 2.2046226}.get(t.find("capacity").get("unit"), 1)
        )
        if cap > 0:
            f[f"propulsion/tank[{i}]/contents-lbs"] = load * cap
    for key, val in [
        ("ic/lat-geod-deg", 36),
        ("ic/long-gc-deg", 0),
        ("ic/h-sl-ft", alt),
        ("atmosphere/delta-T", delta * 1.8),
        ("atmosphere/P-sl-psf", sl * 100 / 47.88025898),
        ("ic/psi-true-deg", 25),
        ("ic/vt-kts", kt),
        ("ic/gamma-deg", 0),
        ("gear/gear-cmd-norm", 0),
        ("gear/gear-pos-norm", 0),
        ("propulsion/set-running", -1),
    ]:
        f[key] = val
    if not f.run_ic():
        raise ValueError("ic")
    f.get_propulsion().init_running(-1)
    f.do_trim(1)
    return f


def flyone(
    root, name, kt, load, alt, mode="level", mag=0.012, delta=0, sl=1013.25, gain=1
):
    f = init(root, name, kt, load, alt, delta, sl)
    if name == "B17":
        for _ in range(6 * 120):
            if not f.run():
                raise RuntimeError("Integration failed")
    lat = math.radians(f["position/lat-geod-deg"])
    s, c = math.sin(lat), math.cos(lat)
    rot = np.array([[0, 1, 0], [-s, 0, c], [c, 0, s]])
    start = xyz(f)
    n = f.get_propulsion().get_num_engines()
    a, e = f["fcs/aileron-cmd-norm"], f["fcs/elevator-cmd-norm"]
    th = [f[f"fcs/throttle-cmd-norm[{j}]"] for j in range(n)]
    rows = []
    for i in range(120 * 127 + 1):
        t = i / 120 - 96
        if name == "Concorde" and i % 60 == 0:
            for b in range(4):
                dest = f"propulsion/tank[{b+13}]/contents-lbs"
                orig = f"propulsion/tank[{b}]/contents-lbs"
                q = min(f[orig], max(0, 42 - f[dest]))
                f[dest] = f[dest] + q
                f[orig] = f[orig] - q
        if i % 24 == 0:
            pos = rot @ (xyz(f) - start)
            thrust = sum(f[f"propulsion/engine[{j}]/thrust-lbs"] for j in range(n))
            rows.append(
                [
                    t + 96,
                    *pos,
                    f["inertia/weight-lbs"] * LB_KG,
                    f["forces/fwz-aero-lbs"] * FORCE,
                    thrust * FORCE,
                    f["forces/fwx-aero-lbs"] * FORCE,
                    f["position/h-sl-ft"],
                    f["atmosphere/T-R"] / 1.8 - 273.15,
                    f["atmosphere/rho-slugs_ft3"] * 515.378818,
                    f["atmosphere/P-psf"] * 0.4788025898,
                    *(
                        f["atmosphere/total-wind-" + q + "-fps"] * 0.3048
                        for q in ("east", "north", "down")
                    ),
                    f["attitude/phi-deg"],
                    f["aero/alpha-deg"],
                    f["velocities/vtrue-kts"],
                    f["flight-path/gamma-deg"],
                    f["atmosphere/P-sl-psf"] * 0.4788025898,
                ]
            )
        if t < 0:
            if not f.run():
                raise RuntimeError("Integration failed")
            continue
        u = gain * mag
        if mode in ["rise", "dip", "double"]:
            val = 1 if mode != "dip" else -1
            z = 1 if 3 < t < 10 else (-0.7 if mode == "double" and 12 < t < 19 else 0)
            f["fcs/elevator-cmd-norm"] = e - u * z * val
            for j, base in enumerate(th):
                f[f"fcs/throttle-cmd-norm[{j}]"] = np.clip(
                    base + gain * val * 0.10 * (2 < t < 17), 0, 1
                )
        if mode == "gust":
            w = math.sin(math.pi * (t - 2) / 24) ** 2 if 2 < t < 26 else 0
            f["atmosphere/gust-east-fps"] = gain * 9 * w / 0.3048
            f["atmosphere/gust-down-fps"] = (
                -u * math.sin(math.pi * (t - 8) / 8) ** 2 / 0.3048 if 8 < t < 16 else 0
            )
        if mode in ["bank", "pull", "bankL", "reversal"]:
            m = min(1, max(0, (t - 2) / 5), max(0, (25 - t) / 5))
            sign = (
                -1
                if mode == "bankL"
                else (min(1, max(-1, (14 - t) / 4)) if mode == "reversal" else 1)
            )
            target = u * m * sign if mode != "pull" else 0.0
            bank = f["attitude/phi-deg"]
            f["fcs/aileron-cmd-norm"] = a + max(
                -0.35, min(0.35, 0.02 * (target - bank))
            )
            f["fcs/elevator-cmd-norm"] = e - (
                u * min(1, max(0, (t - 3) / 2), max(0, (9 - t) / 2))
                if mode == "pull"
                else gain * 0.22 * m
            )
            for j, base in enumerate(th):
                f[f"fcs/throttle-cmd-norm[{j}]"] = min(1, base + 0.15 * gain * m)
        if mode in ["left", "right", "reverse"]:
            target = (
                min(1, max(0, (t - 2) / 4), max(0, (26 - t) / 5))
                * u
                * (-1 if mode == "left" else 1)
            )
            if mode == "reverse":
                target *= min(1, max(-1, (14 - t) / 3))
            bank = f["attitude/phi-deg"]
            f["fcs/aileron-cmd-norm"] = a + max(
                -0.5, min(0.5, (0.009 if name in jets else 0.02) * (target - bank))
            )
            f["fcs/elevator-cmd-norm"] = e - 0.012 * (abs(target) / 24) ** 1.5
        if i < 120 * 127 and not f.run():
            raise ValueError("run")
    return np.array(rows)


def check(x):
    assert np.isfinite(x).all()
    n = x[:, 5] / (x[:, 4] * 9.80665)
    assert min(x[:, 8]) > 0
    assert min(x[:, 6]) > 0 and min(x[:, 7]) > 0
    return np.round(
        [
            x[0, 4],
            x[-1, 3],
            min(x[:, 17]),
            max(abs(x[:, 15])),
            min(n),
            max(n),
            max(abs(x[:, 16])),
        ],
        3,
    ).tolist()


def runs():
    return [
        ("f16", "F-16A", 340, 0.46, 10000, "bank", 65),
        ("f15", "F-15", 340, 0.68, 10000, "pull", 0.30),
        ("F4N", "F-4N", 340, 0.39, 10000, "bankL", 65),
        ("T38", "T-38", 340, 0.68, 10000, "reversal", 54),
        ("A4", "A-4", 340, 0.56, 10000, "pull", 0.30),
        ("F80C", "F-80C", 340, 0.37, 10000, "bank", 65),
        ("f104", "F-104C", 340, 0.58, 10000, "bankL", 65),
        ("T37", "T-37", 215, 0.71, 4000, "right", 36),
        ("787-8", "Boeing 787-8", 290, 0.42, 10000, "rise", 0.015),
        ("A320", "Airbus A320", 255, 0.63, 10000, "left", 24),
        ("B747", "Boeing 747-400", 280, 0.47, 10000, "gust", 2.8),
        ("Boeing314", "Boeing 314", 130, 0.69, 4000, "double", 0.012),
        ("Camel", "Sopwith Camel", 80, 0.45, 4000, "rise", 0.015),
        ("DHC6", "DHC-6", 125, 0.58, 4000, "gust", 1.4),
        ("J3Cub", "Piper J-3 Cub", 65, 0.54, 4000, "gust", 1.8),
        ("MD11", "MD-11", 270, 0.73, 10000, "right", 22),
        ("OV10", "OV-10", 150, 0.53, 4000, "dip", 0.015),
        ("Short_S23", "Short S.23", 125, 0.57, 4000, "gust", 1.9),
        ("c182", "Cessna 182", 118, 0.61, 4000, "left", 23),
        ("global5000", "Global 5000", 270, 0.34, 10000, "dip", 0.012),
        ("pa28", "Piper PA-28", 110, 0.56, 4000, "double", 0.017),
        ("t6texan2", "T-6 Texan II", 210, 0.62, 4000, "right", 32),
        ("L17", "L-17 Navion", 110, 0.41, 5000, "gust", 1.6),
        ("dr1", "Fokker Dr.I", 60, 0.47, 4000, "gust", 1.4),
        ("fokker100", "Fokker 100", 220, 0.56, 5000, "rise", 0.016),
        ("B17", "Boeing B-17G", 140, 0.47, 4000, "rise", 0.015),
        ("Concorde", "Concorde", 350, 0.53, 5000, "gust", 2.0),
    ]
