"""Simulate three pairs of blind flights. Requires jsbsim==1.3.3 and numpy."""

from pathlib import Path
import csv, math, os, shutil, tempfile, xml.etree.ElementTree as ET

os.environ["JSBSIM_DEBUG"] = "0"
import jsbsim
import numpy as np

CASES = [
    ("Q7", "c172p", 0, 115),
    ("N4", "c310", 1, 115),
    ("K2", "737", 0, 230),
    ("R8", "c172p", 1, 115),
    ("V3", "737", 1, 230),
    ("H5", "c310", 0, 115),
]
HERTZ = 120
FORCE = 4.4482216152605
LB_KG = 0.45359237
POS = ["t_s", "east_m", "north_m", "up_m"]
OUT = Path(__file__).resolve().parent.parent


def prepare(root):
    # Work only on temporary copies. Remove optional network and disk I/O.
    shutil.copytree(Path(jsbsim.__file__).parent / "aircraft", root / "aircraft")
    for name in {tc[1] for tc in CASES}:
        path = root / "aircraft" / name / (name + ".xml")
        doc = ET.parse(path)
        for elt in list(doc.getroot()):
            if elt.tag in ("input", "output"):
                doc.getroot().remove(elt)
        doc.write(path, encoding="utf-8")


def initialize(root, name, heavy, kt, wind, alt, delta, pressure):
    f = jsbsim.FGFDMExec(str(Path(jsbsim.__file__).parent))
    f.set_debug_level(0)
    f.set_aircraft_path(str(root / "aircraft"))
    if not f.load_model(name):
        raise RuntimeError(name)
    f.disable_output()
    f.set_dt(1 / HERTZ)
    if name == "737":
        fuel = [5000 + 5000 * heavy, 5000 + 5000 * heavy, 13000 * heavy]
        for i, weight in enumerate(fuel):
            f[f"propulsion/tank[{i}]/contents-lbs"] = weight
    else:
        payload = {"c172p": [180, 160, 145, 145, 0], "c310": [180, 170, 115, 115, 0]}
        for i, weight in enumerate([180] + [p * heavy for p in payload[name][1:]]):
            f[f"inertia/pointmass-weight-lbs[{i}]"] = weight
    f["ic/lat-geod-deg"] = 36
    f["ic/long-gc-deg"] = 0
    f["ic/h-sl-ft"] = alt
    f["atmosphere/delta-T"] = delta * 1.8
    f["atmosphere/P-sl-psf"] = pressure * 100 / 47.88025898
    f["ic/psi-true-deg"] = 25
    if wind:
        f["ic/vw-mag-fps"] = abs(wind) / 0.3048
        f["ic/vw-dir-deg"] = 25 if wind > 0 else 205
    # Keep the post-trim airspeed equal across along-track wind conditions.
    f["ic/vt-kts"] = kt
    f["ic/gamma-deg"] = 0
    if wind:
        f["ic/vg-fps"] = (kt * 1852 / 3600 + wind) / 0.3048
    f["gear/gear-cmd-norm"] = 0
    f["gear/gear-pos-norm"] = 0
    f["propulsion/set-running"] = -1
    if not f.run_ic():
        raise RuntimeError("Initial conditions failed")
    f.get_propulsion().init_running(-1)
    f.do_trim(1)
    return f


def xyz(f):
    return np.array([f["position/ecef-" + c + "-ft"] for c in "xyz"]) * 0.3048


IDS = "UZ CR YJ LW TR BE HF XO DS IV ZQ GH PN MA FB KX JV EH WS OA SC GU QN VW LT NQ RK DO ML AV BS ZG RX".split()
SUITE = [
    "기준 수평비행",
    "추가 적재",
    "상승",
    "강하",
    "우선회",
    "맞바람",
    "뒷바람",
    "돌풍",
    "고고도",
    "고온·저기압",
    "저온·고기압",
]
FLEET = ["c172p", "c310", "737"]
NAMES = ["Cessna 172P", "Cessna 310", "Boeing 737"]


def params(code):
    g, k = divmod(IDS.index(code), 3)
    alt = [8000, 8000, 18000][k] if g == 8 else 4000
    kt = [115, 115, 230][k]
    wind = {5: -12, 6: 12}.get(g, 0)
    delta = {9: 15, 10: -15}.get(g, 0)
    pressure = {9: 985, 10: 1030}.get(g, 1013.25)
    return (FLEET[k], int(g == 1), kt, wind, alt, delta, pressure)
