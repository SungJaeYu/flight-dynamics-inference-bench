"""Fast release checks with no account, simulator or network."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import unittest
import baseline

ROOT = Path(__file__).resolve().parents[1]


def rows(name):
    with (ROOT / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


class Benchmark(unittest.TestCase):
    def test_plan(self):
        jobs = rows("data/plan.csv")
        samples = rows("data/stimuli.csv")
        truth = rows("data/reference.csv")
        self.assertEqual(len(jobs), 621)
        self.assertEqual(len({j["job"] for j in jobs}), 621)
        keys = {x["sample"] for x in truth}
        self.assertEqual(len(keys), 1875)
        self.assertEqual(len(keys), len(truth))
        self.assertEqual(len(keys), len(samples))
        self.assertEqual(keys, {x["sample"] for x in samples})
        seen = set()
        counts = Counter()
        prompts = json.loads((ROOT / "data/prompts.json").read_text())
        for j in jobs:
            self.assertEqual(
                hashlib.sha256(prompts[j["prompt"]].encode()).hexdigest()[:12],
                j["prompt"],
            )
            for i in range(int(j["count"])):
                t = int(j["start"]) + i * int(j["step"])
                seen.add(j["stream"] + "@" + str(t))
                counts[j["group"]] += 5
        self.assertEqual(seen, keys)
        self.assertEqual(
            counts, dict(Main=15600, Reset=2640, Sensor=2400, Weather=1275, Prompt=2250)
        )

    def test_grid(self):
        data = baseline.score(rows("data/points.csv"), rows("data/reference.csv"))
        self.assertEqual(len(data), 360)
        for row in data:
            self.assertEqual(row["t"] - row["t_prev"], 10)
            for q in ["lift", "thrust", "drag"]:
                self.assertAlmostEqual(row[q + "_est"] * 1.5, row[q + "_alt_N"])
        for a, b in zip(
            baseline.summarize(data), rows("results/math_summary.csv"), strict=True
        ):
            for k, v in a.items():
                if isinstance(v, str):
                    self.assertEqual(v, b[k])
                else:
                    self.assertAlmostEqual(v, float(b[k]), places=7)

    def test_report(self):
        data = rows("results/convergence.csv")
        for x in data:
            self.assertTrue(
                0 <= int(x["confirmed_n"]) <= int(x["first_n"]) <= int(x["n"])
            )
        main = {
            x["quantity"]: x
            for x in data
            if x["suite"] == "JSB"
            and x["method"] == "pooled"
            and x["tolerance_pct"] == "20"
        }
        for metric, expected in {
            "mass": (108, 70, 101),
            "joint": (55, 43, 21),
            "identified": (8, 6, 2),
        }.items():
            r = main[metric]
            self.assertEqual(int(r["n"]), 600)
            self.assertEqual((int(r["first_n"]), int(r["confirmed_n"])), expected[:2])
            self.assertAlmostEqual(float(r["last_pct"]) * 6, expected[2])
        history = [
            x
            for x in rows("results/history_120.csv")
            if x["suite"] == "JSB"
            and x["metric"] == "mass_ape_pct"
            and x["effort"] == "pooled"
        ]
        self.assertEqual(
            [round(float(x["median"]), 1) for x in history], [49.5, 38.8, 38.9, 38.8]
        )
        self.assertTrue(all(int(x["n"]) == 120 for x in history))

    def test_input_comparisons(self):
        arms = {
            x["arm"]: x for x in rows("results/input_distribution.csv")
            if x["panel"] == "Prompt_6" and x["metric"] == "mass_ape_pct"
        }
        self.assertEqual(set(arms), set("ABCDEF"))
        for arm, mean, median in zip(
            "ABCDEF", [1429.1, 901.2, 66.0, 85.8, 22.1, 21.2],
            [51.5, 37.1, 26.6, 38.9, 19.9, 16.8], strict=True
        ):
            r = arms[arm]
            self.assertEqual((int(r["paths"]), int(r["n"])), (6, 150))
            self.assertEqual(round(float(r["mean"]), 1), mean)
            self.assertEqual(round(float(r["median"]), 1), median)
        force = {r["method"]: r for r in rows("results/specific_force.csv")}
        for method, n, lift, excess in [
            ("kinematics", 360, 0.186, 0.137), ("pooled", 7200, 0.145, 0.106)
        ]:
            r = force[method]
            self.assertEqual(int(r["unique_observations"]), 360)
            self.assertEqual(int(r["n"]), n)
            self.assertEqual(round(float(r["lift_over_mass_mae_N_kg"]), 3), lift)
            self.assertEqual(round(float(r["excess_over_mass_mae_N_kg"]), 3), excess)

    def test_reset_inputs(self):
        main = {
            (j["case"], j["effort"]): j
            for j in rows("data/plan.csv")
            if j["group"] == "Main"
        }
        reset = [j for j in rows("data/plan.csv") if j["group"] == "Reset"]
        self.assertEqual(len(reset), 144)
        for j in reset:
            original = main[j["case"], j["effort"]]
            self.assertEqual(j["stream"], original["stream"])
            self.assertEqual(j["prompt"], original["prompt"])
            self.assertEqual(
                int(j["start"]) + (int(j["count"]) - 1) * int(j["step"]), 120
            )

    def test_replay(self):
        page = (ROOT / "index.html").read_text()
        self.assertNotIn("/*DATA*/", page)
        self.assertNotIn("<script src", page)
        self.assertIn("One trajectory, two possible masses", page)


if __name__ == "__main__":
    unittest.main()
